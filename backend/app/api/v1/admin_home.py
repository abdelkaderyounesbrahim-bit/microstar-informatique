from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import AdminUser, HomePageSettings, Product
from database.session import get_db
from backend.app.api.deps import require_admin
from backend.app.core.cache import cache_invalidate_catalog
from backend.app.schemas.requests import HomePageSettingsInput
from .admin_common import _csrf

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])


def _get_or_create_settings(db: Session) -> HomePageSettings:
    settings = db.get(HomePageSettings, 1)
    if settings is None:
        settings = HomePageSettings(
            id=1,
            featured_product_ids=[],
            featured_mode="auto",
            recommended_mode="auto",
            recommended_product_ids=[],
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def _ordered_products(db: Session, ids: list[int], lang: str = "en") -> list[dict]:
    clean_ids = list(dict.fromkeys(int(value) for value in (ids or []) if int(value) > 0))
    if not clean_ids:
        return []
    rows = db.scalars(
        select(Product).where(Product.id.in_(clean_ids), Product.is_active.is_(True))
    ).all()
    by_id = {item.id: item for item in rows}
    return [
        {
            "id": product.id,
            "name": (product.name_ar or product.name) if lang == "ar" else (product.name_latin or product.name),
            "name_ar": product.name_ar or product.name,
            "name_latin": product.name_latin or product.name,
            "brand": product.brand or "",
            "sku": product.sku or "",
            "image_url": product.image_path or "/product-placeholder.svg",
            "price": str(product.price),
            "slug": product.slug,
        }
        for product_id in clean_ids
        if (product := by_id.get(product_id)) is not None
    ]


@router.get("/home-settings")
def read_home_settings(
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    settings = _get_or_create_settings(db)
    return {
        "featured_product_ids": list(settings.featured_product_ids or []),
        "featured_mode": settings.featured_mode or "auto",
        "featured_products": _ordered_products(db, settings.featured_product_ids or []),
        "recommended_mode": settings.recommended_mode or "auto",
        "recommended_product_ids": list(settings.recommended_product_ids or []),
        "recommended_products": _ordered_products(db, settings.recommended_product_ids or []),
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
    }


@router.put("/home-settings")
def update_home_settings(
    payload: HomePageSettingsInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    featured_ids = list(dict.fromkeys(payload.featured_product_ids))
    recommended_ids = list(dict.fromkeys(payload.recommended_product_ids))
    all_ids = set(featured_ids + recommended_ids)
    if all_ids:
        rows = db.scalars(
            select(Product).where(Product.id.in_(all_ids), Product.is_active.is_(True))
        ).all()
        active_ids = {product.id for product in rows}
        missing = sorted(all_ids - active_ids)
        if missing:
            raise HTTPException(status_code=422, detail={"code": "home_product_unavailable", "product_ids": missing})

    settings = _get_or_create_settings(db)
    settings.featured_product_ids = featured_ids
    settings.featured_mode = payload.featured_mode
    settings.recommended_mode = payload.recommended_mode
    settings.recommended_product_ids = recommended_ids
    db.commit()
    db.refresh(settings)
    cache_invalidate_catalog()
    return {
        "ok": True,
        "featured_product_ids": featured_ids,
        "featured_mode": settings.featured_mode,
        "featured_products": _ordered_products(db, featured_ids),
        "recommended_mode": settings.recommended_mode,
        "recommended_product_ids": recommended_ids,
        "recommended_products": _ordered_products(db, recommended_ids),
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
    }
