from __future__ import annotations

from decimal import Decimal
import json
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from database.models import BlogPost, Brand, Bundle, Campaign, Category, Offer, Order, Product


def money(value: Any) -> str:
    return str(Decimal(value or 0).quantize(Decimal("0.01")))


def category_out(category: Category | None, lang: str = "en") -> dict[str, Any] | None:
    if category is None:
        return None

    localized_name = (category.name_ar or category.name) if lang == "ar" else ((category.name_fr or category.name_latin or category.name) if lang == "fr" else (category.name_en or category.name_latin or category.name))

    return {
        "id": category.id,
        "name": localized_name,
        "name_ar": category.name_ar,
        "name_latin": category.name_latin or category.name_fr or category.name,
        # Read-only legacy aliases are retained for compatibility with older clients.
        "name_fr": category.name_fr or category.name_latin or category.name,
        "name_en": category.name_en or category.name_latin or category.name,
        "slug": category.slug,
        "description": category.description,
        "image_path": category.image_path or "",
        "sort_order": category.sort_order,
        "is_active": category.is_active,
    }


def product_out(
    product: Product,
    *,
    current_price: Decimal | None = None,
    popular_quantity: int = 0,
    lang: str = "en",
    applied_offer: Offer | None = None,
) -> dict[str, Any]:
    base_price = Decimal(product.price)
    shown_price = Decimal(current_price if current_price is not None else base_price)
    compare_price = (
        Decimal(product.compare_at_price)
        if product.compare_at_price is not None
        else None
    )
    previous_price = max(
        [
            value
            for value in (
                base_price if shown_price < base_price else None,
                compare_price,
            )
            if value is not None
        ],
        default=None,
    )
    discount_percent = (
        int(((previous_price - shown_price) / previous_price * 100).quantize(Decimal("1")))
        if previous_price and previous_price > shown_price
        else 0
    )

    return {
        "id": product.id,
        "name": (product.name_ar or product.name) if lang == "ar" else ((product.name_fr or product.name_latin or product.name) if lang == "fr" else (product.name_en or product.name_latin or product.name)),
        "name_ar": product.name_ar or product.name,
        "name_latin": product.name_latin or product.name,
        # Backward-compatible aliases; the admin now edits only Arabic + Latin.
        "name_fr": product.name_fr or product.name_latin or product.name,
        "name_en": product.name_en or product.name_latin or product.name,
        "slug": product.slug,
        "sku": product.sku or "",
        "brand": product.brand or "",
        "short_description": product.short_description or "",
        "description": product.description or "",
        "price": money(shown_price),
        "base_price": money(base_price),
        "compare_at_price": (
            money(previous_price)
            if previous_price is not None and previous_price > shown_price
            else None
        ),
        "discount_percent": discount_percent,
        "applied_offer_type": applied_offer.discount_type if applied_offer else None,
        "applied_offer_value": money(applied_offer.discount_value) if applied_offer else None,
        "is_discounted": previous_price is not None and previous_price > shown_price,
        "image_url": product.image_path or "/product-placeholder.svg",
        "category": category_out(product.category, lang),
        "category_id": product.category_id,
        "is_featured": product.is_featured,
        "is_active": product.is_active,
        "popular_quantity": int(popular_quantity or 0),
        "view_count": int(product.view_count or 0),
        "seo_title": product.name_latin or product.name,
        "seo_description": product.short_description or product.description[:300],
    }


def brand_out(brand: Brand) -> dict[str, Any]:
    return {
        "id": brand.id,
        "name": brand.name,
        "is_active": brand.is_active,
        "created_at": brand.created_at.isoformat(),
    }


def offer_out(offer: Offer, db: Session | None = None, lang: str = "en") -> dict[str, Any]:
    selected_products = list(offer.products)
    selected_ids = {product.id for product in selected_products}
    preview_products = list(selected_products)
    product_count = len(selected_products)

    if db is not None and offer.category_id is not None:
        scope = [Product.category_id == offer.category_id]
        if selected_ids:
            scope.append(Product.id.in_(selected_ids))
        eligible = select(Product.id).where(Product.is_active.is_(True), or_(*scope))
        product_count = int(db.scalar(select(func.count()).select_from(eligible.subquery())) or 0)
        category_preview = db.scalars(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.is_active.is_(True), or_(*scope))
            .order_by(Product.is_featured.desc(), Product.created_at.desc())
            .limit(4)
        ).all()
        preview_by_id = {product.id: product for product in [*category_preview, *selected_products]}
        preview_products = list(preview_by_id.values())[:4]

    def compact_product(product: Product) -> dict[str, Any]:
        name = (product.name_ar or product.name) if lang == "ar" else (product.name_latin or product.name)
        return {"id": product.id, "name": name, "brand": product.brand, "sku": product.sku or ""}

    category_ids = {int(product.category_id) for product in selected_products if product.category_id is not None}
    if offer.category_id is not None:
        category_ids.add(int(offer.category_id))

    return {
        "id": offer.id,
        "title": offer.title,
        "description": offer.description,
        "discount_type": offer.discount_type,
        "discount_value": money(offer.discount_value),
        "category_id": offer.category_id,
        "category_ids": sorted(category_ids),
        "category_name": ((offer.category.name_ar or offer.category.name) if lang == "ar" else (offer.category.name_latin or offer.category.name)) if offer.category else "",
        "is_flash_deal": bool(offer.is_flash_deal),
        "starts_at": offer.starts_at.isoformat() if offer.starts_at else None,
        "ends_at": offer.ends_at.isoformat() if offer.ends_at else None,
        "is_active": offer.is_active,
        "is_current": offer.is_current,
        "product_ids": [product.id for product in selected_products],
        "products": [compact_product(product) for product in selected_products],
        "preview_products": [compact_product(product) for product in preview_products],
        "product_count": product_count,
    }


def campaign_out(campaign: Campaign, lang: str = "en") -> dict[str, Any]:
    products = list(campaign.products or [])
    # Campaign titles/descriptions are editorial content authored in Arabic;
    # keep them unchanged regardless of the visitor's interface language.
    return {
        "id": campaign.id,
        "title": campaign.title,
        "description": campaign.description,
        "banner_path": campaign.banner_path,
        "product_ids": [product.id for product in products],
        "products": [
            {"id": product.id, "name": (product.name_ar or product.name) if lang == "ar" else (product.name_latin or product.name), "brand": product.brand or "", "price": money(product.price), "image": product.image_path or "/product-placeholder.svg", "slug": product.slug}
            for product in products if product.is_active
        ],
        "campaign_type": campaign.campaign_type or "custom",
        "starts_at": campaign.starts_at.isoformat() if campaign.starts_at else None,
        "ends_at": campaign.ends_at.isoformat() if campaign.ends_at else None,
        "is_active": campaign.is_active,
    }


def bundle_out(
    bundle: Bundle,
    *,
    active_products_only: bool = False,
    lang: str = "en",
) -> dict[str, Any]:
    # Bundle titles/descriptions are editorial content authored in Arabic;
    # keep them unchanged regardless of the visitor's interface language.
    products = [
        product
        for product in bundle.products
        if not active_products_only or product.is_active
    ]
    return {
        "id": bundle.id,
        "title": bundle.title,
        "description": bundle.description,
        "bundle_price": money(bundle.bundle_price),
        "image_path": bundle.image_path or "",
        "is_active": bundle.is_active,
        "products": [
            {
                "id": product.id,
                "name": (product.name_ar or product.name) if lang == "ar" else (product.name_latin or product.name),
                "brand": product.brand,
                "price": money(product.price),
                "image": product.image_path or "/product-placeholder.svg",
            }
            for product in products
        ],
    }


def order_out(order: Order, *, include_items: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": order.id,
        "reference": order.reference,
        "first_name": order.first_name,
        "last_name": order.last_name,
        "phone": order.phone,
        "wilaya": order.wilaya,
        "municipality": order.municipality,
        "address": order.address,
        "customer_note": order.customer_note,
        "subtotal": money(order.subtotal),
        "total": money(order.total),
        "status": order.status,
        "created_at": order.created_at.isoformat(),
    }
    if include_items:
        data["internal_note"] = order.internal_note or ""
        serialized_items = []
        for item in order.items:
            image_url = item.product.image_path if item.product else ""
            try:
                bundle_parts = json.loads(item.bundle_snapshot or "[]")
            except (TypeError, ValueError):
                bundle_parts = []
            if not image_url and bundle_parts:
                image_url = next((part.get("image_url") for part in bundle_parts if isinstance(part, dict) and part.get("image_url")), "")
            serialized_items.append({
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "sku": item.sku,
                "quantity": item.quantity,
                "unit_price": money(item.unit_price),
                "line_total": money(item.line_total),
                "bundle_id": item.bundle_id,
                "bundle_snapshot": item.bundle_snapshot or "[]",
                "image_url": image_url or "/product-placeholder.svg",
            })
        data["items"] = serialized_items
    return data


def blog_post_out(post: BlogPost) -> dict[str, Any]:
    return {
        "id": post.id,
        "title": post.title,
        "slug": post.slug,
        "excerpt": post.excerpt,
        "content": post.content,
        "cover_image": post.cover_image,
        "meta_title": post.meta_title or post.title,
        "meta_description": post.meta_description or post.excerpt,
        "is_published": post.is_published,
        "published_at": post.published_at.isoformat() if post.published_at else None,
        "created_at": post.created_at.isoformat(),
        "updated_at": post.updated_at.isoformat(),
    }
