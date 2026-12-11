from __future__ import annotations

import secrets
import hashlib
from difflib import SequenceMatcher
from decimal import Decimal, InvalidOperation
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from database.session import get_db
from database.models import BlogPost, Bundle, Campaign, Category, HomePageSettings, Offer, Order, Product, utcnow_naive
from backend.app.core.config import settings
from backend.app.core.cache import cache_get, cache_set
from backend.app.core.security import get_csrf_token, clean_phone, rate_limit, verify_csrf
from backend.app.schemas.requests import CartItemInput, BundleCartInput, CheckoutInput, QuantityInput
from backend.app.services.catalog import (
    build_cart,
    build_bundle_cart,
    contains_pattern,
    current_offer_price,
    effective_price_expression,
    get_active_brands,
    get_categories_with_counts,
    get_live_offers,
    map_best_offers,
    get_product_by_slug,
    get_store_categories,
    query_products,
)
from backend.app.services.orders import create_order
from backend.app.api.serializers import (
    bundle_out, campaign_out, category_out, money, offer_out, order_out, product_out,
)

router = APIRouter(tags=["Storefront"])


def _parse_money(value: str | None) -> Decimal | None:
    if not value:
        return None
    try:
        number = Decimal(value.replace(",", ".").strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise HTTPException(status_code=422, detail="invalid_price_filter") from None

    if not number.is_finite() or number < 0:
        raise HTTPException(status_code=422, detail="invalid_price_filter")
    return number


def _session_cart(request: Request) -> dict[str, int]:
    cart = request.session.get("cart", {})
    if not isinstance(cart, dict):
        cart = {}
    request.session["cart"] = cart
    return cart


def _session_bundle_cart(request: Request) -> dict[str, int]:
    cart = request.session.get("bundle_cart", {})
    if not isinstance(cart, dict):
        cart = {}
    request.session["bundle_cart"] = cart
    return cart


def _cart_response(db: Session, request: Request):
    cart = _session_cart(request)
    bundle_cart = _session_bundle_cart(request)
    lines, product_total, product_count = build_cart(db, cart)
    bundle_lines, bundle_total, bundle_count = build_bundle_cart(db, bundle_cart)
    items = []
    for line in lines:
        product = line["product"]
        items.append({
            "product": product_out(product, current_price=line["unit_price"]),
            "quantity": line["quantity"],
            "unit_price": money(line["unit_price"]),
            "line_total": money(line["line_total"]),
        })
    bundles = []
    for line in bundle_lines:
        bundle = line["bundle"]
        bundles.append({
            "bundle": bundle_out(bundle, active_products_only=True),
            "quantity": line["quantity"],
            "unit_price": money(line["unit_price"]),
            "line_total": money(line["line_total"]),
        })
    total = product_total + bundle_total
    return {
        "items": items,
        "bundles": bundles,
        "count": product_count + bundle_count,
        "total": money(total),
        "currency": "DZD",
        "delivery_fee_included": False,
    }


@router.get("/api/v1/session")
def session_info(request: Request):
    return {"csrf_token": get_csrf_token(request), "authenticated": bool(request.session.get("admin_user_id"))}


@router.get("/api/v1/public/home")
def home(request: Request, db: Session = Depends(get_db)):
    lang = request.query_params.get("lang", "en")
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    cached = cache_get(f"home:{lang}")
    if cached is not None:
        return cached
    home_settings = db.get(HomePageSettings, 1)
    featured_ids = list(home_settings.featured_product_ids or []) if home_settings else []
    featured_mode = home_settings.featured_mode if home_settings else "auto"
    if featured_mode == "manual":
        selected_rows = query_products(db, product_ids=featured_ids, limit=len(featured_ids)) if featured_ids else []
        by_id = {row[0].id: row for row in selected_rows}
        featured = [by_id[product_id] for product_id in featured_ids if product_id in by_id]
    else:
        featured = query_products(db, featured_only=True, limit=8)
        if not featured:
            featured = query_products(db, sort="newest", limit=8)
    categories = get_categories_with_counts(db)
    offers = get_live_offers(db)
    popular = [row for row in query_products(db, sort="popular", limit=8) if row[2] > 0]
    new_arrivals = query_products(db, sort="newest", limit=8)
    most_viewed = [row for row in query_products(db, sort="viewed", limit=8) if int(row[0].view_count or 0) > 0]
    if home_settings and home_settings.recommended_mode == "manual":
        recommended_ids = list(home_settings.recommended_product_ids or [])
        recommended_rows = query_products(db, product_ids=recommended_ids, limit=len(recommended_ids))
        recommended_by_id = {row[0].id: row for row in recommended_rows}
        recommended = [recommended_by_id[product_id] for product_id in recommended_ids if product_id in recommended_by_id]
    else:
        recommended_source = query_products(db, sort="popular", limit=18)
        already_shown = {row[0].id for row in featured + new_arrivals + most_viewed}
        recommended = [row for row in recommended_source if row[0].id not in already_shown][:6]
        if not recommended:
            recommended = [row for row in featured if row[0].id not in {r[0].id for r in new_arrivals}][:6]
    home_products = [row[0] for group in (featured, popular, new_arrivals, most_viewed, recommended) for row in group]
    home_offer_map = map_best_offers(home_products, offers)
    response = {
        "store": {
            "name": settings.store_name,
            "phone": settings.store_phone,
            "email": settings.store_email,
            "address": settings.store_address,
            "map_url": settings.store_map_url,
            "facebook_url": settings.store_facebook_url,
            "whatsapp_url": settings.store_whatsapp_url,
        },
        "categories": [{**category_out(category, lang), "product_count": int(count)} for category, count in categories],
        "home_sections": {"featured_mode": featured_mode, "recommended_mode": home_settings.recommended_mode if home_settings else "auto"},
        "featured": [
            product_out(
                product,
                current_price=price,
                popular_quantity=popular_count,
                lang=lang,
                applied_offer=home_offer_map.get(product.id),
            )
            for product, price, popular_count in featured
        ],
        "popular": [
            product_out(product, current_price=price, popular_quantity=popular_count, lang=lang, applied_offer=home_offer_map.get(product.id))
            for product, price, popular_count in popular
        ],
        "new_arrivals": [product_out(product, current_price=price, popular_quantity=popular_count, lang=lang, applied_offer=home_offer_map.get(product.id)) for product, price, popular_count in new_arrivals],
        "most_viewed": [product_out(product, current_price=price, popular_quantity=popular_count, lang=lang, applied_offer=home_offer_map.get(product.id)) for product, price, popular_count in most_viewed],
        "recommended": [product_out(product, current_price=price, popular_quantity=popular_count, lang=lang, applied_offer=home_offer_map.get(product.id)) for product, price, popular_count in recommended],
        "offers": [offer_out(offer, db=db, lang=lang) for offer in offers],
        "flash_deals": [offer_out(offer, db=db, lang=lang) for offer in offers if offer.is_flash_deal],
        "campaigns": [
            campaign_out(campaign, lang=lang)
            for campaign in db.scalars(
                select(Campaign)
                .options(selectinload(Campaign.products))
                .where(
                    Campaign.is_active.is_(True),
                    or_(Campaign.starts_at.is_(None), Campaign.starts_at <= utcnow_naive()),
                    or_(Campaign.ends_at.is_(None), Campaign.ends_at >= utcnow_naive()),
                )
                .order_by(Campaign.created_at.desc())
                .limit(6)
            ).all()
        ],
        "bundles": [
            bundle
            for bundle in (
                bundle_out(item, active_products_only=True, lang=lang)
                for item in db.scalars(
                    select(Bundle)
                    .options(selectinload(Bundle.products))
                    .where(Bundle.is_active.is_(True))
                    .order_by(Bundle.created_at.desc())
                    .limit(50)
                ).all()
            )
            if len(bundle["products"]) >= 2
        ][:6],
    }
    cache_set(f"home:{lang}", response, ttl=60)
    return response


@router.get("/api/v1/public/offers/{offer_id}")
def public_offer_detail(offer_id: int, lang: str = "en", db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    now = utcnow_naive()
    offer = db.scalar(
        select(Offer)
        .options(selectinload(Offer.products), selectinload(Offer.category))
        .where(
            Offer.id == offer_id,
            Offer.is_active.is_(True),
            or_(Offer.starts_at.is_(None), Offer.starts_at <= now),
            or_(Offer.ends_at.is_(None), Offer.ends_at >= now),
        )
    )
    if offer is None:
        raise HTTPException(status_code=404, detail="offer_not_found")
    selected_ids = [product.id for product in offer.products]
    scopes = []
    if selected_ids:
        scopes.append(Product.id.in_(selected_ids))
    if offer.category_id:
        scopes.append(Product.category_id == offer.category_id)
    if not scopes:
        return {"offer": offer_out(offer, db=db, lang=lang), "products": []}
    products = db.scalars(
        select(Product)
        .options(selectinload(Product.category), selectinload(Product.offers))
        .where(Product.is_active.is_(True), or_(*scopes))
        .order_by(Product.is_featured.desc(), Product.created_at.desc())
    ).all()
    return {
        "offer": offer_out(offer, db=db, lang=lang),
        "products": [
            product_out(product, current_price=(priced := current_offer_price(product, db=db))[0], lang=lang, applied_offer=priced[1])
            for product in products
        ],
    }


@router.get("/api/v1/public/campaigns")
def public_campaigns(lang: str = "en", db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    now = utcnow_naive()
    rows = db.scalars(
        select(Campaign)
        .options(selectinload(Campaign.products))
        .where(
            Campaign.is_active.is_(True),
            or_(Campaign.starts_at.is_(None), Campaign.starts_at <= now),
            or_(Campaign.ends_at.is_(None), Campaign.ends_at >= now),
        )
        .order_by(Campaign.created_at.desc())
    ).all()
    return [campaign_out(row, lang=lang) for row in rows]


@router.get("/api/v1/public/campaigns/{campaign_id}")
def public_campaign_detail(campaign_id: int, lang: str = "en", db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    now = utcnow_naive()
    campaign = db.scalar(
        select(Campaign)
        .options(selectinload(Campaign.products).selectinload(Product.category), selectinload(Campaign.products).selectinload(Product.offers))
        .where(
            Campaign.id == campaign_id,
            Campaign.is_active.is_(True),
            or_(Campaign.starts_at.is_(None), Campaign.starts_at <= now),
            or_(Campaign.ends_at.is_(None), Campaign.ends_at >= now),
        )
    )
    if campaign is None:
        raise HTTPException(status_code=404, detail="campaign_not_found")
    return {
        "campaign": campaign_out(campaign, lang=lang),
        "products": [
            product_out(product, current_price=(priced := current_offer_price(product, db=db))[0], lang=lang, applied_offer=priced[1])
            for product in campaign.products if product.is_active
        ],
    }


@router.get("/api/v1/public/bundles")
def public_bundles(lang: str = "en", db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    rows = db.scalars(
        select(Bundle).options(selectinload(Bundle.products).selectinload(Product.category), selectinload(Bundle.products).selectinload(Product.offers))
        .where(Bundle.is_active.is_(True)).order_by(Bundle.created_at.desc())
    ).all()
    return {"items": [
        {
            **bundle_out(item, active_products_only=True, lang=lang),
            "products": [product_out(product, current_price=(priced := current_offer_price(product, db=db))[0], lang=lang, applied_offer=priced[1]) for product in item.products if product.is_active],
        }
        for item in rows if sum(1 for product in item.products if product.is_active) >= 2
    ]}


@router.get("/api/v1/public/bundles/{bundle_id}")
def public_bundle_detail(bundle_id: int, lang: str = "en", db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    bundle = db.scalar(
        select(Bundle).options(selectinload(Bundle.products).selectinload(Product.category), selectinload(Bundle.products).selectinload(Product.offers))
        .where(Bundle.id == bundle_id, Bundle.is_active.is_(True))
    )
    if bundle is None:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    result = bundle_out(bundle, active_products_only=True, lang=lang)
    if len(result["products"]) < 2:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    result["products"] = [product_out(product, current_price=(priced := current_offer_price(product, db=db))[0], lang=lang, applied_offer=priced[1]) for product in bundle.products if product.is_active]
    return result


@router.get("/api/v1/public/search-suggestions")
def search_suggestions(
    request: Request, q: str = "", lang: str = "en", db: Session = Depends(get_db)
):
    rate_limit(request, limit=60, window_seconds=60)
    term = q.strip()[:100]
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    if len(term) < 2:
        return {"items": []}
    cached = cache_get("suggestions:" + lang + ":" + term.casefold())
    if cached is not None:
        return cached
    pattern = contains_pattern(term)
    rows = db.scalars(
        select(Product)
        .where(
            Product.is_active.is_(True),
            or_(
                Product.name.ilike(pattern, escape="\\"),
                Product.name_ar.ilike(pattern, escape="\\"),
                Product.name_latin.ilike(pattern, escape="\\"),
                Product.name_fr.ilike(pattern, escape="\\"),
                Product.name_en.ilike(pattern, escape="\\"),
                Product.brand.ilike(pattern, escape="\\"),
                Product.sku.ilike(pattern, escape="\\"),
            ),
        )
        .order_by(Product.is_featured.desc(), Product.name)
        .limit(8)
    ).all()
    # Keep normal matching in SQL; use typo-tolerant matching only for a small catalog slice.
    if not rows:
        candidates = db.scalars(
            select(Product)
            .where(Product.is_active.is_(True))
            .order_by(Product.is_featured.desc())
            .limit(400)
        ).all()

        def similarity(product: Product) -> float:
            query = term.casefold()
            name_scores = [
                SequenceMatcher(None, query, (name or "").casefold()).ratio()
                for name in (product.name, product.name_ar, product.name_latin, product.name_fr, product.name_en)
            ]
            brand_score = SequenceMatcher(
                None, query, (product.brand or "").casefold()
            ).ratio()
            sku_score = SequenceMatcher(None, query, (product.sku or "").casefold()).ratio()
            return max(*name_scores, brand_score, sku_score)

        ranked = sorted(
            ((similarity(product), product) for product in candidates),
            key=lambda item: item[0],
            reverse=True,
        )
        rows = [product for score, product in ranked[:5] if score >= 0.48]

    response = {
        "items": [
            {
                "id": product.id,
                "name": (product.name_ar or product.name) if lang == "ar" else (product.name_fr or product.name_latin or product.name) if lang == "fr" else (product.name_en or product.name_latin or product.name),
                "brand": product.brand,
                "slug": product.slug,
                "price": str(product.price),
                "image": product.image_path,
            }
            for product in rows
        ]
    }
    cache_set("suggestions:" + lang + ":" + term.casefold(), response, ttl=45)
    return response


@router.get("/api/v1/public/products")
def products(
    request: Request,
    q: str = "", category: str = "", brand: str = "", min_price: str = "", max_price: str = "",
    sort: str = "newest", sale: int = 0, page: int = 1, page_size: int = 24, lang: str = "en",
    db: Session = Depends(get_db),
):
    rate_limit(request, limit=120, window_seconds=60, identity="public-product-search")
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    category_id = None
    if category.strip():
        try:
            category_id = int(category)
            if category_id < 1:
                raise ValueError
        except ValueError:
            raise HTTPException(status_code=422, detail="invalid_category_filter") from None
    min_value = _parse_money(min_price)
    max_value = _parse_money(max_price)
    if min_value is not None and max_value is not None and min_value > max_value:
        raise HTTPException(status_code=422, detail="minimum_price_exceeds_maximum")
    page = max(1, min(page, 1000))
    page_size = max(1, min(page_size, 48))
    rows = query_products(
        db, search=q, category_id=category_id, brand=brand,
        min_price=min_value, max_price=max_value, sort=sort,
        discounted_only=bool(sale), limit=page_size, offset=(page - 1) * page_size,
    )
    # Count uses the same filters but does not load relationships or apply pagination.
    effective = effective_price_expression()
    stmt = select(func.count(Product.id)).where(Product.is_active.is_(True))
    if q.strip():
        pattern = contains_pattern(q)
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
    if min_value is not None:
        stmt = stmt.where(effective >= min_value)
    if max_value is not None:
        stmt = stmt.where(effective <= max_value)
    if sale:
        stmt = stmt.where(effective < Product.price)
    total = db.scalar(stmt) or 0
    product_offer_map = map_best_offers([row[0] for row in rows], get_live_offers(db))
    return {
        "items": [
            product_out(
                product,
                current_price=price,
                popular_quantity=popular_count,
                lang=lang,
                applied_offer=product_offer_map.get(product.id),
            )
            for product, price, popular_count in rows
        ],
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "pages": max(1, (int(total) + page_size - 1) // page_size),
        "categories": [
            category_out(category, lang) for category in get_store_categories(db)
        ],
        "brands": get_active_brands(db),
        "filters": {
            "q": q,
            "category": category_id,
            "brand": brand,
            "min_price": min_price,
            "max_price": max_price,
            "sort": sort,
            "sale": bool(sale),
        },
    }


@router.get("/api/v1/public/products/{slug}")
def product_detail(slug: str, lang: str = "en", db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    product = get_product_by_slug(db, slug)
    if not product:
        raise HTTPException(status_code=404, detail="product_not_found")
    db.query(Product).filter(Product.id == product.id).update({Product.view_count: Product.view_count + 1}, synchronize_session=False)
    db.commit()
    product.view_count += 1
    price, applied_offer = current_offer_price(product, db=db)
    related = query_products(db, category_id=product.category_id, limit=8) if product.category_id else []
    related = [row for row in related if row[0].id != product.id][:4]

    product_profile = " ".join((product.name, product.name_ar, product.name_fr, product.name_en, product.category.name if product.category else "")).casefold()
    computer_keywords = ("laptop", "portable", "ordinateur", "notebook", "حاسوب", "لابتوب", "محمول", "pc portable")
    accessory_keywords = ("accessoire", "accessories", "accessoires", "souris", "mouse", "clavier", "keyboard", "sac", "bag", "ecran", "screen", "monitor", "شاشة", "فأرة", "ماوس", "حقيبة", "لوحة مفاتيح", "ملحقات")
    complementary = []
    if any(keyword in product_profile for keyword in computer_keywords):
        category_patterns = [f"%{keyword}%" for keyword in accessory_keywords]
        accessory_categories = db.scalars(
            select(Category.id).where(
                Category.is_active.is_(True),
                or_(*[
                    column.ilike(pattern)
                    for pattern in category_patterns
                    for column in (Category.name, Category.name_ar, Category.name_fr, Category.name_en)
                ]),
            ).order_by(Category.sort_order, Category.name)
        ).all()
        used_ids = {product.id, *(row[0].id for row in related)}
        for accessory_category_id in accessory_categories:
            candidates = query_products(db, category_id=accessory_category_id, limit=4)
            for candidate in candidates:
                if candidate[0].id not in used_ids:
                    complementary.append(candidate)
                    used_ids.add(candidate[0].id)
                if len(complementary) >= 4:
                    break
            if len(complementary) >= 4:
                break

    if len(complementary) < 4 and product.brand:
        same_brand = query_products(db, brand=product.brand, limit=12)
        used_ids = {product.id, *(row[0].id for row in related), *(row[0].id for row in complementary)}
        complementary.extend(
            row for row in same_brand
            if row[0].id not in used_ids and row[0].category_id != product.category_id
        )
        complementary = complementary[:4]
    related_products = [row[0] for row in related] + [row[0] for row in complementary]
    related_offer_map = map_best_offers(related_products, get_live_offers(db))
    return {
        "product": product_out(product, current_price=price, lang=lang, applied_offer=applied_offer),
        "applied_offer": offer_out(applied_offer, db=db, lang=lang) if applied_offer else None,
        "related": [
            product_out(
                product,
                current_price=effective_price,
                popular_quantity=popular_count,
                lang=lang,
                applied_offer=related_offer_map.get(product.id),
            )
            for product, effective_price, popular_count in related
        ],
        "complementary": [
            product_out(item, current_price=effective_price, popular_quantity=popular_count, lang=lang, applied_offer=related_offer_map.get(item.id))
            for item, effective_price, popular_count in complementary
        ],
    }


@router.get("/api/v1/cart")
def get_cart(request: Request, db: Session = Depends(get_db)):
    return _cart_response(db, request)


@router.post("/api/v1/cart/items")
def add_cart_item(
    payload: CartItemInput,
    request: Request,
    db: Session = Depends(get_db),
):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    product = db.scalar(
        select(Product).where(
            Product.id == payload.product_id,
            Product.is_active.is_(True),
        )
    )
    if not product:
        raise HTTPException(status_code=404, detail="product_not_found")
    cart = _session_cart(request)
    # Trim stale entries before enforcing a conservative cookie/session size limit.
    build_cart(db, cart)
    key = str(payload.product_id)
    if key not in cart and len(cart) >= 50:
        raise HTTPException(status_code=409, detail="cart_item_limit_reached")
    try:
        existing_quantity = int(cart.get(key, 0))
    except (TypeError, ValueError, OverflowError):
        existing_quantity = 0
    if isinstance(cart.get(key), bool):
        existing_quantity = 0
    cart[key] = min(99, max(0, existing_quantity) + payload.quantity)
    request.session["cart"] = cart
    return _cart_response(db, request)


@router.patch("/api/v1/cart/items/{product_id}")
def update_cart_item(
    product_id: int,
    payload: QuantityInput,
    request: Request,
    db: Session = Depends(get_db),
):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    cart = _session_cart(request)
    if str(product_id) not in cart:
        raise HTTPException(status_code=404, detail="cart_item_not_found")
    cart[str(product_id)] = payload.quantity
    request.session["cart"] = cart
    return _cart_response(db, request)


@router.delete("/api/v1/cart/items/{product_id}")
def delete_cart_item(product_id: int, request: Request, db: Session = Depends(get_db)):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    cart = _session_cart(request)
    cart.pop(str(product_id), None)
    request.session["cart"] = cart
    return _cart_response(db, request)


@router.post("/api/v1/cart/bundles")
def add_cart_bundle(payload: BundleCartInput, request: Request, db: Session = Depends(get_db)):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    bundle_id = payload.bundle_id
    quantity = payload.quantity
    bundle = db.scalar(select(Bundle).where(Bundle.id == bundle_id, Bundle.is_active.is_(True)).options(selectinload(Bundle.products)))
    if bundle is None or len([p for p in bundle.products if p.is_active]) < 2:
        raise HTTPException(status_code=404, detail="bundle_not_available")
    cart = _session_bundle_cart(request)
    key = str(bundle_id)
    if key not in cart and len(cart) >= 30:
        raise HTTPException(status_code=409, detail="cart_bundle_limit_reached")
    cart[key] = min(99, max(0, int(cart.get(key, 0))) + quantity)
    request.session["bundle_cart"] = cart
    return _cart_response(db, request)


@router.patch("/api/v1/cart/bundles/{bundle_id}")
def update_cart_bundle(bundle_id: int, payload: QuantityInput, request: Request, db: Session = Depends(get_db)):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    cart = _session_bundle_cart(request)
    if str(bundle_id) not in cart:
        raise HTTPException(status_code=404, detail="cart_bundle_not_found")
    cart[str(bundle_id)] = payload.quantity
    request.session["bundle_cart"] = cart
    return _cart_response(db, request)


@router.delete("/api/v1/cart/bundles/{bundle_id}")
def delete_cart_bundle(bundle_id: int, request: Request, db: Session = Depends(get_db)):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    cart = _session_bundle_cart(request)
    cart.pop(str(bundle_id), None)
    request.session["bundle_cart"] = cart
    return _cart_response(db, request)


@router.get("/api/v1/checkout")
def checkout_info(request: Request, db: Session = Depends(get_db)):
    cart = _cart_response(db, request)
    if not cart["items"] and not cart.get("bundles"):
        raise HTTPException(status_code=409, detail="cart_empty")
    nonce = secrets.token_urlsafe(24)
    request.session["checkout_nonce"] = nonce
    return {**cart, "checkout_nonce": nonce, "csrf_token": get_csrf_token(request), "delivery_fee_included": False}


@router.post("/api/v1/checkout")
def submit_checkout(payload: CheckoutInput, request: Request, db: Session = Depends(get_db)):
    verify_csrf(request, request.headers.get("x-csrf-token"))
    rate_limit(request, limit=12, window_seconds=60)
    expected_nonce = request.session.get("checkout_nonce", "")
    last = request.session.get("last_checkout")
    if (
        isinstance(last, dict)
        and last.get("reference")
        and secrets.compare_digest(str(last.get("nonce", "")), payload.checkout_nonce)
    ):
        return {"reference": last["reference"], "duplicate": True}
    if not expected_nonce or not secrets.compare_digest(str(expected_nonce), payload.checkout_nonce):
        raise HTTPException(status_code=409, detail="checkout_session_expired")
    customer = payload.model_dump(exclude={"checkout_nonce"})
    try:
        customer["phone"] = clean_phone(customer["phone"])
    except ValueError:
        raise HTTPException(status_code=422, detail={"field": "phone", "message": "invalid_phone"}) from None
    nonce_hash = hashlib.sha256(payload.checkout_nonce.encode("utf-8")).hexdigest()
    try:
        order = create_order(
            db, _session_cart(request), customer, _session_bundle_cart(request),
            checkout_nonce_hash=nonce_hash,
        )
    except ValueError:
        raise HTTPException(status_code=409, detail="cart_empty") from None
    except IntegrityError:
        db.rollback()
        # Database-level uniqueness makes concurrent retries idempotent across workers.
        order = db.scalar(select(Order).where(Order.checkout_nonce_hash == nonce_hash))
        if order is None:
            raise HTTPException(status_code=409, detail="order_creation_conflict") from None
        request.session["last_checkout"] = {"nonce": payload.checkout_nonce, "reference": order.reference}
        request.session.pop("checkout_nonce", None)
        request.session["cart"] = {}
        request.session["bundle_cart"] = {}
        return {"reference": order.reference, "duplicate": True, "total": money(order.total), "delivery_fee_included": False}
    request.session["last_checkout"] = {"nonce": payload.checkout_nonce, "reference": order.reference}
    request.session.pop("checkout_nonce", None)
    request.session["cart"] = {}
    request.session["bundle_cart"] = {}
    return {
        "reference": order.reference,
        "duplicate": False,
        "total": money(order.total),
        "delivery_fee_included": False,
    }


@router.get("/api/v1/orders/{reference}")
def order_receipt(reference: str, request: Request, db: Session = Depends(get_db)):
    last = request.session.get("last_checkout")
    if not isinstance(last, dict) or last.get("reference") != reference:
        raise HTTPException(status_code=404, detail="order_not_found")
    from database.models import Order
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.reference == reference))
    if not order:
        raise HTTPException(status_code=404, detail="order_not_found")
    return order_out(order, include_items=True)


@router.get("/api/v1/public/categories/{slug}")
def public_category_landing(slug: str, lang: str = "en", page: int = 1, db: Session = Depends(get_db)):
    if lang not in {"ar", "fr", "en"}:
        lang = "en"
    category = db.scalar(select(Category).where(Category.slug == slug, Category.is_active.is_(True)))
    if category is None:
        raise HTTPException(status_code=404, detail="category_not_found")
    page = max(1, min(page, 1000))
    rows = query_products(db, category_id=category.id, limit=24, offset=(page - 1) * 24)
    offer_map = map_best_offers([row[0] for row in rows], get_live_offers(db))
    return {"category": category_out(category, lang), "items": [product_out(p, current_price=price, popular_quantity=qty, lang=lang, applied_offer=offer_map.get(p.id)) for p, price, qty in rows]}


@router.get("/api/v1/public/brands/{brand}")
def public_brand_landing(brand: str, lang: str = "en", page: int = 1, db: Session = Depends(get_db)):
    from urllib.parse import unquote
    brand_name = unquote(brand)[:100]
    page = max(1, min(page, 1000))
    rows = query_products(db, brand=brand_name, limit=24, offset=(page - 1) * 24)
    if not rows:
        raise HTTPException(status_code=404, detail="brand_not_found")
    offer_map = map_best_offers([row[0] for row in rows], get_live_offers(db))
    return {"brand": brand_name, "items": [product_out(p, current_price=price, popular_quantity=qty, lang=lang, applied_offer=offer_map.get(p.id)) for p, price, qty in rows]}


@router.get("/api/v1/public/blog")
def public_blog(page: int = 1, page_size: int = 12, db: Session = Depends(get_db)):
    page = max(1, min(page, 1000))
    page_size = max(1, min(48, page_size))
    now = utcnow_naive()
    stmt = select(BlogPost).where(BlogPost.is_published.is_(True), or_(BlogPost.published_at.is_(None), BlogPost.published_at <= now)).order_by(BlogPost.published_at.desc(), BlogPost.created_at.desc())
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    posts = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    from backend.app.api.serializers import blog_post_out
    return {"items": [blog_post_out(post) for post in posts], "total": total, "page": page, "page_size": page_size}


@router.get("/api/v1/public/blog/{slug}")
def public_blog_post(slug: str, db: Session = Depends(get_db)):
    from backend.app.api.serializers import blog_post_out
    now = utcnow_naive()
    post = db.scalar(select(BlogPost).where(
        BlogPost.slug == slug,
        BlogPost.is_published.is_(True),
        or_(BlogPost.published_at.is_(None), BlogPost.published_at <= now),
    ))
    if not post:
        raise HTTPException(status_code=404, detail="article_not_found")
    return blog_post_out(post)


@router.get("/api/v1/public/seo-index")
def public_seo_index(db: Session = Depends(get_db)):
    products = db.execute(select(Product.slug, Product.updated_at).where(Product.is_active.is_(True))).all()
    categories = db.execute(select(Category.slug).where(Category.is_active.is_(True))).all()
    brands = db.scalars(select(Product.brand).where(Product.is_active.is_(True), Product.brand != "").distinct()).all()
    posts = db.execute(select(BlogPost.slug, BlogPost.updated_at).where(
        BlogPost.is_published.is_(True),
        or_(BlogPost.published_at.is_(None), BlogPost.published_at <= utcnow_naive()),
    )).all()
    return {
        "products": [{"slug": slug, "updated_at": updated.isoformat()} for slug, updated in products],
        "categories": [slug for (slug,) in categories],
        "brands": brands,
        "blog": [{"slug": slug, "updated_at": updated.isoformat()} for slug, updated in posts],
    }
