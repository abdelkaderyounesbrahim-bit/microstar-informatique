from __future__ import annotations

import json
import uuid
from sqlalchemy.orm import Session
from decimal import Decimal
from database.models import Order, OrderItem
from .catalog import build_cart, build_bundle_cart


def create_order(
    db: Session,
    cart_data: dict[str, int],
    customer: dict[str, str],
    bundle_cart_data: dict[str, int] | None = None,
    checkout_nonce_hash: str | None = None,
) -> Order:
    lines, product_total, _ = build_cart(db, dict(cart_data))
    bundle_lines, bundle_total, _ = build_bundle_cart(db, dict(bundle_cart_data or {}))
    total = (product_total + bundle_total).quantize(Decimal("0.01"))
    if not lines and not bundle_lines:
        raise ValueError("cart_empty")

    order = Order(
        # A unique temporary reference avoids concurrent checkout requests racing on a shared sentinel.
        reference=f"TMP-{uuid.uuid4().hex}",
        checkout_nonce_hash=checkout_nonce_hash,
        first_name=customer["first_name"],
        last_name=customer["last_name"],
        phone=customer["phone"],
        wilaya=customer["wilaya"],
        municipality=customer["municipality"],
        address=customer.get("address", ""),
        customer_note=customer.get("customer_note", ""),
        subtotal=total,
        total=total,
        status="new",
    )
    db.add(order)
    db.flush()
    order.reference = f"MS-{order.created_at.year}-{order.id:06d}"
    for line in lines:
        product = line["product"]
        db.add(OrderItem(
            order=order,
            product=product,
            product_name=product.name,
            sku=product.sku or "",
            quantity=line["quantity"],
            unit_price=line["unit_price"],
            line_total=line["line_total"],
        ))
    for line in bundle_lines:
        bundle = line["bundle"]
        snapshot = [
            {"id": product.id, "name": product.name, "sku": product.sku or "", "image_url": product.image_path or "/product-placeholder.svg"}
            for product in line["products"]
        ]
        db.add(OrderItem(
            order=order,
            bundle_id=bundle.id,
            bundle_snapshot=json.dumps(snapshot, ensure_ascii=False),
            product_name=f"PACK: {bundle.title}",
            sku="BUNDLE",
            quantity=line["quantity"],
            unit_price=line["unit_price"],
            line_total=line["line_total"],
        ))
    db.commit()
    db.refresh(order)
    return order
