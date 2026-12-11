from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, selectinload
from database.models import Brand, Bundle, Category, Offer, Order, OrderItem, Product, offer_products, utcnow_naive


def contains_pattern(value: str, *, max_length: int = 100) -> str:
    """Build a literal substring pattern for SQL LIKE/ILIKE queries."""
    escaped = value.strip()[:max_length]
    escaped = escaped.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def current_offer_price(product: Product, now: datetime | None = None, db: Session | None = None) -> tuple[Decimal, Offer | None]:
    now = now or utcnow_naive()
    offers = list(product.offers)
    if db is not None and product.category_id:
        category_offers = db.scalars(
            select(Offer).where(
                Offer.category_id == product.category_id,
                Offer.is_active.is_(True),
                or_(Offer.starts_at.is_(None), Offer.starts_at <= now),
                or_(Offer.ends_at.is_(None), Offer.ends_at >= now),
            )
        ).all()
        known = {offer.id for offer in offers}
        offers.extend(offer for offer in category_offers if offer.id not in known)
    prices: list[tuple[Decimal, Offer]] = []
    for offer in offers:
        is_started = offer.starts_at is None or offer.starts_at <= now
        is_not_expired = offer.ends_at is None or offer.ends_at >= now
        if offer.is_active and is_started and is_not_expired:
            prices.append((offer.apply(Decimal(product.price)), offer))
    if not prices:
        return Decimal(product.price), None
    return min(prices, key=lambda item: item[0])



def map_best_offers(products: list[Product], offers: list[Offer]) -> dict[int, Offer]:
    """Return the lowest-priced live offer for each product in one in-memory pass.

    `get_live_offers` preloads product relations, so this avoids one query per
    product while allowing cards to display the real discount unit (percent/DZD).
    """
    result: dict[int, Offer] = {}
    unique_products = {product.id: product for product in products if product.is_active}
    if not unique_products or not offers:
        return result

    explicit_by_product: dict[int, list[Offer]] = {product_id: [] for product_id in unique_products}
    for offer in offers:
        for linked_product in offer.products:
            if linked_product.id in explicit_by_product:
                explicit_by_product[linked_product.id].append(offer)

    for product_id, product in unique_products.items():
        candidates = list(explicit_by_product[product_id])
        candidates.extend(
            offer for offer in offers
            if offer.category_id is not None and offer.category_id == product.category_id
            and offer not in candidates
        )
        if not candidates:
            continue
        best = min(candidates, key=lambda offer: offer.apply(Decimal(product.price)))
        if best.apply(Decimal(product.price)) < Decimal(product.price):
            result[product_id] = best
    return result

def effective_price_expression(now: datetime | None = None):
    now = now or utcnow_naive()
    raw_discount_price = case(
        (Offer.discount_type == "percent", Product.price * (Decimal("100") - Offer.discount_value) / Decimal("100")),
        else_=Product.price - Offer.discount_value,
    )
    discount_price = func.round(case((raw_discount_price < 0, Decimal("0.00")), else_=raw_discount_price), 2)
    active_offer_price = (
        select(func.min(discount_price))
        .select_from(Offer).outerjoin(offer_products, Offer.id == offer_products.c.offer_id)
        .where(
            or_(offer_products.c.product_id == Product.id, Offer.category_id == Product.category_id),
            Offer.is_active.is_(True),
            or_(Offer.starts_at.is_(None), Offer.starts_at <= now),
            or_(Offer.ends_at.is_(None), Offer.ends_at >= now),
        )
        .correlate(Product)
        .scalar_subquery()
    )
    return func.coalesce(active_offer_price, Product.price)


def popular_quantity_expression():
    return (
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .where(OrderItem.product_id == Product.id, Order.status == "confirmed")
        .correlate(Product)
        .scalar_subquery()
    )


def get_store_categories(db: Session) -> list[Category]:
    statement = (
        select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.sort_order, Category.name)
    )
    return db.scalars(statement).all()


def get_active_brands(db: Session) -> list[str]:
    """Return active managed brands plus legacy values that have not been registered yet.

    Once a value is managed, its active flag is authoritative. This allows an admin
    to hide a brand from filters/suggestions without deleting historical products.
    """
    managed_rows = db.execute(
        select(Brand.name, Brand.is_active).order_by(Brand.name)
    ).all()
    managed_keys = {
        name.strip().casefold()
        for name, _active in managed_rows
        if name and name.strip()
    }
    visible = [
        name.strip()
        for name, active in managed_rows
        if active and name and name.strip()
    ]
    used = db.scalars(
        select(Product.brand)
        .where(Product.is_active.is_(True), Product.brand != "")
        .distinct()
        .order_by(Product.brand)
    ).all()
    # Preserve old product brand strings that predate the managed registry.
    visible.extend(
        name.strip()
        for name in used
        if name and name.strip() and name.strip().casefold() not in managed_keys
    )
    unique = {name.casefold(): name for name in visible}
    return sorted(unique.values(), key=str.casefold)


def query_products(
    db: Session,
    *,
    search: str = "",
    category_id: int | None = None,
    brand: str = "",
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    sort: str = "newest",
    featured_only: bool = False,
    discounted_only: bool = False,
    product_ids: list[int] | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[tuple[Product, Decimal, int]]:
    effective_price = effective_price_expression()
    popular = popular_quantity_expression()
    stmt = (
        select(
            Product,
            effective_price.label("effective_price"),
            popular.label("popular_quantity"),
        )
        .options(selectinload(Product.category), selectinload(Product.offers))
        .where(Product.is_active.is_(True))
    )
    if search.strip():
        pattern = contains_pattern(search)
        stmt = stmt.where(
            or_(
                Product.name.ilike(pattern, escape="\\"),
                Product.name_ar.ilike(pattern, escape="\\"),
                Product.name_latin.ilike(pattern, escape="\\"),
                Product.name_fr.ilike(pattern, escape="\\"),
                Product.name_en.ilike(pattern, escape="\\"),
                Product.brand.ilike(pattern, escape="\\"),
                Product.sku.ilike(pattern, escape="\\"),
                Product.description.ilike(pattern, escape="\\"),
            )
        )
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if brand:
        stmt = stmt.where(Product.brand == brand)
    if min_price is not None:
        stmt = stmt.where(effective_price >= min_price)
    if max_price is not None:
        stmt = stmt.where(effective_price <= max_price)
    if featured_only:
        stmt = stmt.where(Product.is_featured.is_(True))
    if product_ids is not None:
        normalized_ids = list(dict.fromkeys(int(value) for value in product_ids if int(value) > 0))
        if not normalized_ids:
            return []
        stmt = stmt.where(Product.id.in_(normalized_ids))
    if discounted_only:
        stmt = stmt.where(effective_price < Product.price)

    if sort == "price_asc":
        stmt = stmt.order_by(effective_price.asc(), Product.name.asc())
    elif sort == "price_desc":
        stmt = stmt.order_by(effective_price.desc(), Product.name.asc())
    elif sort == "popular":
        stmt = stmt.order_by(popular.desc(), Product.created_at.desc())
    elif sort == "viewed":
        stmt = stmt.order_by(Product.view_count.desc(), Product.created_at.desc())
    elif sort == "name":
        stmt = stmt.order_by(Product.name.asc())
    else:
        stmt = stmt.order_by(Product.created_at.desc())
    if limit:
        stmt = stmt.limit(limit)
    if offset:
        stmt = stmt.offset(max(0, offset))
    rows = db.execute(stmt).all()
    return [(row[0], Decimal(row[1]), int(row[2] or 0)) for row in rows]


def get_product_by_slug(db: Session, slug: str) -> Product | None:
    statement = (
        select(Product)
        .options(selectinload(Product.category), selectinload(Product.offers))
        .where(Product.slug == slug, Product.is_active.is_(True))
    )
    return db.scalar(statement)


def get_categories_with_counts(db: Session):
    stmt = (
        select(Category, func.count(Product.id).label("product_count"))
        .outerjoin(
            Product,
            and_(
                Product.category_id == Category.id,
                Product.is_active.is_(True),
            ),
        )
        .where(Category.is_active.is_(True))
        .group_by(Category.id)
        .order_by(Category.sort_order, Category.name)
    )
    return db.execute(stmt).all()


def get_live_offers(db: Session) -> list[Offer]:
    now = utcnow_naive()
    statement = (
        select(Offer)
        .options(selectinload(Offer.products))
        .where(
            Offer.is_active.is_(True),
            or_(Offer.starts_at.is_(None), Offer.starts_at <= now),
            or_(Offer.ends_at.is_(None), Offer.ends_at >= now),
        )
        .order_by(Offer.created_at.desc())
    )
    return db.scalars(statement).all()


def build_cart(db: Session, cart_data: dict[str, int]):
    """Normalize the signed-session cart and calculate current server prices."""
    normalized: dict[str, int] = {}
    for raw_id, raw_quantity in list(cart_data.items()):
        try:
            product_id = int(raw_id)
            quantity = int(raw_quantity)
        except (ValueError, TypeError, OverflowError):
            continue

        if product_id > 0 and not isinstance(raw_quantity, bool) and quantity > 0:
            normalized[str(product_id)] = min(99, quantity)

    cart_data.clear()
    cart_data.update(normalized)
    if not normalized:
        return [], Decimal("0.00"), 0

    product_ids = [int(product_id) for product_id in normalized]
    products = db.scalars(
        select(Product)
        .options(selectinload(Product.offers))
        .where(Product.id.in_(product_ids), Product.is_active.is_(True))
    ).all()
    products_by_id = {str(product.id): product for product in products}

    # Remove products that were deleted or hidden after being added to the cart.
    for product_id in list(normalized):
        if product_id not in products_by_id:
            cart_data.pop(product_id, None)

    lines = []
    total = Decimal("0.00")
    item_count = 0
    for product_id, quantity in cart_data.items():
        product = products_by_id[product_id]
        price, offer = current_offer_price(product, db=db)
        line_total = (price * quantity).quantize(Decimal("0.01"))
        lines.append({
            "product": product,
            "quantity": quantity,
            "unit_price": price,
            "line_total": line_total,
            "offer": offer,
        })
        total += line_total
        item_count += quantity

    return lines, total.quantize(Decimal("0.01")), item_count


def build_bundle_cart(db: Session, cart_data: dict[str, int]):
    """Normalize a session bundle cart and calculate live prices safely."""
    normalized: dict[str, int] = {}
    for raw_id, raw_quantity in list(cart_data.items()):
        try:
            bundle_id, quantity = int(raw_id), int(raw_quantity)
        except (TypeError, ValueError, OverflowError):
            continue
        if bundle_id > 0 and not isinstance(raw_quantity, bool) and quantity > 0:
            normalized[str(bundle_id)] = min(99, quantity)
    cart_data.clear()
    cart_data.update(normalized)
    if not normalized:
        return [], Decimal("0.00"), 0

    rows = db.scalars(
        select(Bundle).options(selectinload(Bundle.products))
        .where(Bundle.id.in_([int(value) for value in normalized]), Bundle.is_active.is_(True))
    ).all()
    by_id = {str(bundle.id): bundle for bundle in rows}
    lines = []
    total = Decimal("0.00")
    count = 0
    for bundle_id in list(normalized):
        bundle = by_id.get(bundle_id)
        if bundle is None:
            cart_data.pop(bundle_id, None)
            continue
        products = [product for product in bundle.products if product.is_active]
        if len(products) < 2:
            cart_data.pop(bundle_id, None)
            continue
        quantity = normalized[bundle_id]
        price = Decimal(bundle.bundle_price)
        line_total = (price * quantity).quantize(Decimal("0.01"))
        lines.append({"bundle": bundle, "products": products, "quantity": quantity, "unit_price": price, "line_total": line_total})
        total += line_total
        count += quantity
    return lines, total.quantize(Decimal("0.01")), count
