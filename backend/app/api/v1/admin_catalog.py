from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from database.session import get_db
from database.models import (
    AdminUser, Brand, Category, OrderItem, Product, bundle_products, offer_products,
)
from backend.app.api.deps import require_admin
from backend.app.api.serializers import brand_out, category_out, product_out
from backend.app.core.cache import cache_invalidate_catalog
from backend.app.core.security import (
    delete_category_image, delete_product_image, save_category_image, save_product_image, slugify,
)
from backend.app.schemas.requests import BrandInput, CategoryInput
from backend.app.services.catalog import contains_pattern
from .admin_common import _csrf, _decimal

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])

def _form_boolean(value: str, *, field_name: str) -> bool:
    normalized = (value or "").strip().casefold()
    if normalized in {"true", "1", "on"}:
        return True
    if normalized in {"false", "0", "off", ""}:
        return False
    raise HTTPException(status_code=422, detail=f"invalid_{field_name}")

def _get_category_from_form(db: Session, raw_id: str) -> Category | None:
    if not raw_id:
        return None
    try:
        category_id = int(raw_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="invalid_category") from None
    if category_id <= 0:
        raise HTTPException(status_code=422, detail="invalid_category")
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=422, detail="category_not_found")
    return category

def _next_slug(db: Session, name: str, current_id: int | None = None) -> str:
    base = slugify(name)
    candidate = base
    suffix = 2
    while True:
        stmt = select(Product.id).where(Product.slug == candidate)
        if current_id:
            stmt = stmt.where(Product.id != current_id)
        if not db.scalar(stmt):
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1

def _ensure_brand(db: Session, value: str) -> None:
    name = (value or "").strip()[:100]
    if not name:
        return
    existing = db.scalar(select(Brand).where(func.lower(Brand.name) == name.lower()))
    if existing:
        existing.is_active = True
    else:
        db.add(Brand(name=name, is_active=True))

@router.get("/products")
def list_products(
    q: str = "",
    page: int = 1,
    page_size: int = 50,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    stmt = select(Product).options(selectinload(Product.category)).order_by(Product.created_at.desc())
    count_stmt = select(func.count(Product.id))
    term = q.strip()[:120]
    if term:
        like = contains_pattern(term, max_length=120)
        filt = or_(
            Product.name.ilike(like, escape="\\"),
            Product.brand.ilike(like, escape="\\"),
            Product.sku.ilike(like, escape="\\"),
        )
        stmt = stmt.where(filt)
        count_stmt = count_stmt.where(filt)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [product_out(item) for item in rows], "total": total, "page": page, "page_size": page_size}

@router.get("/products/search")
def search_products(q: str = "", _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    term = q.strip()[:100]
    if len(term) < 2:
        return {"items": [], "minimum_query_length": 2}
    pattern = contains_pattern(term)
    statement = (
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
        .order_by(Product.name)
        .limit(25)
    )
    rows = db.scalars(statement).all()
    return {
        "items": [
            {
                "id": product.id,
                "name": product.name,
                "name_ar": product.name_ar or product.name,
                "name_latin": product.name_latin or product.name,
                "image_url": product.image_path or "/product-placeholder.svg",
                "brand": product.brand or "",
                "sku": product.sku or "",
                "price": str(product.price),
            }
            for product in rows
        ],
        "limit": 25,
    }

@router.post("/products")
async def create_product(
    request: Request,
    name_ar: str = Form(""), name_latin: str = Form(""),
    # Legacy aliases are accepted for old clients; the current admin form exposes only Arabic + Latin.
    name: str = Form(""), name_fr: str = Form(""), name_en: str = Form(""),
    brand: str = Form(""), sku: str = Form(""),
    short_description: str = Form(""), description: str = Form(""), price: str = Form(...),
    compare_at_price: str = Form(""), category_id: str = Form(""), is_featured: str = Form("false"),
    is_active: str = Form("true"), image: UploadFile | None = File(None),
    _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db),
):
    _csrf(request)
    cleaned_name_ar = (name_ar or name).strip()[:180]
    cleaned_name = (name_latin or name_fr or name_en or name).strip()[:180]
    if not cleaned_name_ar or not cleaned_name:
        raise HTTPException(status_code=422, detail="product_names_required")
    current_price = _decimal(price)
    old_price = _decimal(compare_at_price, allow_empty=True)
    if old_price is not None and old_price < current_price:
        raise HTTPException(status_code=422, detail="compare_price_must_exceed_price")
    category = _get_category_from_form(db, category_id)
    featured = _form_boolean(is_featured, field_name="featured")
    active = _form_boolean(is_active, field_name="active")
    try:
        image_path = await save_product_image(image)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    product = Product(
        name=cleaned_name,
        name_ar=cleaned_name_ar,
        name_latin=cleaned_name,
        name_fr=cleaned_name,
        name_en="",
        slug=_next_slug(db, cleaned_name),
        brand=brand.strip()[:100],
        sku=sku.strip()[:80] or None,
        short_description=short_description.strip()[:260],
        description=description.strip()[:5000],
        price=current_price,
        compare_at_price=old_price,
        image_path=image_path,
        category=category,
        is_featured=featured,
        is_active=active,
    )
    db.add(product)
    _ensure_brand(db, product.brand)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        delete_product_image(image_path)
        raise HTTPException(status_code=409, detail="sku_or_product_conflict") from None
    except Exception:
        db.rollback()
        delete_product_image(image_path)
        raise
    db.refresh(product)
    cache_invalidate_catalog()
    return product_out(product)

@router.get("/products/{product_id}")
def get_product(product_id: int, _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    product = db.scalar(
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.id == product_id)
    )
    if not product:
        raise HTTPException(status_code=404, detail="product_not_found")
    return product_out(product)

@router.put("/products/{product_id}")
async def update_product(
    product_id: int, request: Request,
    name_ar: str = Form(""), name_latin: str = Form(""),
    # Legacy aliases are accepted for old clients; the current admin form exposes only Arabic + Latin.
    name: str = Form(""), name_fr: str = Form(""), name_en: str = Form(""),
    brand: str = Form(""), sku: str = Form(""),
    short_description: str = Form(""), description: str = Form(""), price: str = Form(...),
    compare_at_price: str = Form(""), category_id: str = Form(""), is_featured: str = Form("false"),
    is_active: str = Form("true"), image: UploadFile | None = File(None),
    _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db),
):
    _csrf(request)
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="product_not_found")
    cleaned_name_ar = (name_ar or name).strip()[:180]
    cleaned_name = (name_latin or name_fr or name_en or name).strip()[:180]
    if not cleaned_name_ar or not cleaned_name:
        raise HTTPException(status_code=422, detail="product_names_required")
    current_price = _decimal(price)
    old_price = _decimal(compare_at_price, allow_empty=True)
    if old_price is not None and old_price < current_price:
        raise HTTPException(status_code=422, detail="compare_price_must_exceed_price")
    category = _get_category_from_form(db, category_id)
    featured = _form_boolean(is_featured, field_name="featured")
    active = _form_boolean(is_active, field_name="active")
    try:
        image_path = await save_product_image(image)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    previous_image_path = product.image_path
    product.name = cleaned_name
    product.name_ar = cleaned_name_ar
    product.name_latin = cleaned_name
    product.name_fr = cleaned_name
    product.name_en = ""
    product.slug = _next_slug(db, cleaned_name, product.id)
    product.brand = brand.strip()[:100]
    product.sku = sku.strip()[:80] or None
    product.short_description = short_description.strip()[:260]
    product.description = description.strip()[:5000]
    product.price = current_price
    product.compare_at_price = old_price
    product.category = category
    product.is_featured = featured
    product.is_active = active
    if image_path:
        product.image_path = image_path
    _ensure_brand(db, product.brand)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        delete_product_image(image_path)
        raise HTTPException(status_code=409, detail="sku_or_product_conflict") from None
    except Exception:
        db.rollback()
        delete_product_image(image_path)
        raise
    if image_path and previous_image_path != image_path:
        delete_product_image(previous_image_path)
    cache_invalidate_catalog()
    return product_out(product)

@router.patch("/products/{product_id}/toggle")
def toggle_product(
    product_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="product_not_found")
    product.is_active = not product.is_active
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "is_active": product.is_active}

@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="product_not_found")
    db.execute(update(OrderItem).where(OrderItem.product_id == product_id).values(product_id=None))
    image_path = product.image_path
    db.execute(delete(offer_products).where(offer_products.c.product_id == product_id))
    db.execute(delete(bundle_products).where(bundle_products.c.product_id == product_id))
    db.delete(product)
    db.commit()
    delete_product_image(image_path)
    cache_invalidate_catalog()
    return {"ok": True}

@router.get("/categories")
def list_categories(q: str = "", _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(Category).order_by(Category.sort_order, Category.name)
    term = q.strip()[:120]
    if term:
        like = contains_pattern(term, max_length=120)
        stmt = stmt.where(
            or_(
                Category.name.ilike(like, escape="\\"),
                Category.name_ar.ilike(like, escape="\\"),
                Category.name_latin.ilike(like, escape="\\"),
                Category.name_fr.ilike(like, escape="\\"),
                Category.name_en.ilike(like, escape="\\"),
                Category.slug.ilike(like, escape="\\"),
            )
        )
    rows = db.scalars(stmt).all()
    category_ids = [row.id for row in rows]
    counts = {}
    if category_ids:
        counts = dict(db.execute(
            select(Product.category_id, func.count(Product.id))
            .where(Product.category_id.in_(category_ids))
            .group_by(Product.category_id)
        ).all())
    return {
        "items": [
            {**category_out(row), "product_count": int(counts.get(row.id, 0))}
            for row in rows
        ]
    }

@router.post("/categories")
def create_category(
    payload: CategoryInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    canonical = payload.name_latin.strip() or payload.name_ar.strip()
    if not payload.name_ar.strip() or not payload.name_latin.strip():
        raise HTTPException(status_code=422, detail="category_name_required")
    slug = slugify(payload.name_latin)
    base, suffix = slug, 2
    while db.scalar(select(Category.id).where(Category.slug == slug)):
        slug = f"{base}-{suffix}"
        suffix += 1
    category = Category(
        name=canonical[:120],
        name_ar=payload.name_ar.strip(),
        name_latin=payload.name_latin.strip(),
        # Keep legacy translation columns populated for older reports/API clients.
        name_fr=payload.name_latin.strip(),
        name_en="",
        slug=slug,
        description=payload.description.strip(),
        sort_order=payload.sort_order,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    cache_invalidate_catalog()
    return category_out(category)

@router.put("/categories/{category_id}")
def update_category(
    category_id: int,
    payload: CategoryInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="category_not_found")
    category.name_ar = payload.name_ar.strip()
    category.name_latin = payload.name_latin.strip()
    category.name_fr = payload.name_latin.strip()
    category.name_en = ""
    category.name = category.name_latin or category.name_ar
    category.description = payload.description.strip()
    category.sort_order = payload.sort_order
    db.commit()
    cache_invalidate_catalog()
    return category_out(category)

@router.post("/categories/{category_id}/image")
async def upload_category_image(
    category_id: int,
    request: Request,
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="category_not_found")
    try:
        image_path = await save_category_image(file)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if not image_path:
        raise HTTPException(status_code=422, detail="image_required")

    previous_image = category.image_path
    category.image_path = image_path
    db.commit()
    db.refresh(category)
    if previous_image != image_path:
        delete_category_image(previous_image)
    cache_invalidate_catalog()
    return category_out(category)


@router.delete("/categories/{category_id}/image")
def delete_category_image_endpoint(
    category_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="category_not_found")
    previous_image = category.image_path
    category.image_path = ""
    db.commit()
    delete_category_image(previous_image)
    cache_invalidate_catalog()
    return category_out(category)


@router.patch("/categories/{category_id}/toggle")
def toggle_category(
    category_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="category_not_found")
    category.is_active = not category.is_active
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "is_active": category.is_active}

@router.delete("/categories/{category_id}")
def delete_category(
    category_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="category_not_found")
    db.execute(update(Product).where(Product.category_id == category_id).values(category_id=None))
    db.execute(update(Category).where(Category.parent_id == category_id).values(parent_id=None))
    previous_image = category.image_path
    db.delete(category)
    db.commit()
    delete_category_image(previous_image)
    cache_invalidate_catalog()
    return {"ok": True}

@router.get("/brands")
def list_brands(q: str = "", _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    term = q.strip()[:100]
    stmt = select(Brand).order_by(Brand.name)
    if term:
        pattern = contains_pattern(term, max_length=100)
        stmt = stmt.where(Brand.name.ilike(pattern, escape="\\"))
    rows = db.scalars(stmt).all()
    registered = {row.name.casefold() for row in rows}
    legacy_names = db.scalars(select(Product.brand).where(Product.brand != "").distinct()).all()
    legacy = [
        {"id": None, "name": name, "is_active": True, "legacy": True}
        for name in legacy_names
        if name
        and name.casefold() not in registered
        and (not term or term.casefold() in name.casefold())
    ]
    return {"items": [brand_out(row) | {"legacy": False} for row in rows] + legacy}

@router.post("/brands")
def create_brand(
    payload: BrandInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    name = payload.name.strip()[:100]
    if not name:
        raise HTTPException(status_code=422, detail="brand_name_required")
    existing = db.scalar(select(Brand).where(func.lower(Brand.name) == name.lower()))
    if existing:
        existing.is_active = True
        db.commit()
        cache_invalidate_catalog()
        return brand_out(existing)
    brand = Brand(name=name, is_active=True)
    db.add(brand)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="brand_exists") from None
    db.refresh(brand)
    cache_invalidate_catalog()
    return brand_out(brand)

@router.put("/brands/{brand_id}")
def update_brand(
    brand_id: int,
    payload: BrandInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    brand = db.get(Brand, brand_id)
    if not brand:
        raise HTTPException(status_code=404, detail="brand_not_found")
    name = payload.name.strip()[:100]
    duplicate = db.scalar(select(Brand).where(func.lower(Brand.name) == name.lower(), Brand.id != brand_id))
    if duplicate:
        raise HTTPException(status_code=409, detail="brand_exists")
    old = brand.name
    brand.name = name
    db.execute(update(Product).where(func.lower(Product.brand) == old.lower()).values(brand=name))
    db.commit()
    cache_invalidate_catalog()
    return brand_out(brand)

@router.patch("/brands/{brand_id}/toggle")
def toggle_brand(
    brand_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    brand = db.get(Brand, brand_id)
    if not brand:
        raise HTTPException(status_code=404, detail="brand_not_found")
    brand.is_active = not brand.is_active
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "is_active": brand.is_active}

@router.delete("/brands/legacy")
def delete_legacy_brand(
    name: str,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    normalized = name.strip()[:100]
    if not normalized:
        raise HTTPException(status_code=422, detail="brand_name_required")
    db.execute(update(Product).where(func.lower(Product.brand) == normalized.lower()).values(brand=""))
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True}

@router.delete("/brands/{brand_id}")
def delete_brand(
    brand_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    brand = db.get(Brand, brand_id)
    if not brand:
        raise HTTPException(status_code=404, detail="brand_not_found")
    db.execute(update(Product).where(func.lower(Product.brand) == brand.name.lower()).values(brand=""))
    db.delete(brand)
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True}
