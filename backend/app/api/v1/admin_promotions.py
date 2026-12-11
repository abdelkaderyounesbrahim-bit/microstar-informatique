from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from database.session import get_db
from database.models import AdminUser, Bundle, Campaign, Category, Offer, Product, campaign_products, offer_products
from backend.app.api.deps import require_admin
from backend.app.api.serializers import bundle_out, campaign_out, offer_out
from backend.app.core.cache import cache_invalidate_catalog
from backend.app.core.security import (
    delete_bundle_image, delete_campaign_banner, save_bundle_image, save_campaign_banner,
)
from backend.app.schemas.requests import BundleInput, CampaignInput, OfferInput
from .admin_common import _csrf, _decimal, _parse_offer_dates

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])

def _validate_banner_path(value: str) -> str:
    """Allow a local campaign media path or a normal HTTP(S) image URL only."""
    path = (value or "").strip()
    if not path:
        return ""
    try:
        parsed = urlsplit(path)
    except ValueError:
        raise HTTPException(status_code=422, detail="invalid_campaign_banner") from None
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return path[:260]
    if path.startswith("/media/campaigns/") and ".." not in Path(path).parts:
        return path[:260]
    raise HTTPException(status_code=422, detail="invalid_campaign_banner")

def _save_campaign_fields(
    db: Session,
    campaign: Campaign | None,
    data: CampaignInput,
) -> Campaign:
    starts_at, ends_at = _parse_offer_dates(data.starts_at, data.ends_at)
    if campaign is None:
        campaign = Campaign()
        db.add(campaign)

    product_ids = list(dict.fromkeys(data.product_ids))
    products = db.scalars(
        select(Product).where(Product.id.in_(product_ids), Product.is_active.is_(True))
    ).all() if product_ids else []
    if len(products) != len(product_ids):
        raise HTTPException(status_code=422, detail="one_or_more_campaign_products_unavailable")

    previous_banner = campaign.banner_path or ""
    campaign.title = data.title
    campaign.description = data.description
    campaign.banner_path = _validate_banner_path(data.banner_path)
    campaign.campaign_type = data.campaign_type
    campaign.starts_at = starts_at
    campaign.ends_at = ends_at
    campaign.is_active = data.is_active
    campaign.products = products
    db.commit()
    db.refresh(campaign)
    if previous_banner != campaign.banner_path:
        delete_campaign_banner(previous_banner)
    cache_invalidate_catalog()
    return campaign

def _save_bundle_fields(
    db: Session,
    bundle: Bundle | None,
    data: BundleInput,
) -> Bundle:
    price = _decimal(data.bundle_price)
    if price is None:
        raise HTTPException(status_code=422, detail="invalid_bundle_price")

    product_ids = list(dict.fromkeys(data.product_ids))
    products = db.scalars(
        select(Product).where(
            Product.id.in_(product_ids),
            Product.is_active.is_(True),
        )
    ).all()
    if len(products) != len(product_ids) or len(products) < 2:
        raise HTTPException(
            status_code=422,
            detail="bundle_requires_two_available_products",
        )

    if bundle is None:
        bundle = Bundle()
        db.add(bundle)

    bundle.title = data.title
    bundle.description = data.description
    bundle.bundle_price = price
    bundle.is_active = data.is_active
    bundle.products = products
    db.commit()
    db.refresh(bundle)
    cache_invalidate_catalog()
    return bundle

def _save_offer_fields(db: Session, offer: Offer | None, data: OfferInput):
    value = _decimal(data.discount_value)
    if (
        value is None
        or value <= 0
        or value > Decimal("99999999.99")
        or (data.discount_type == "percent" and value > 90)
    ):
        raise HTTPException(status_code=422, detail="invalid_discount")
    product_ids = list(dict.fromkeys(data.product_ids))
    chosen = db.scalars(select(Product).where(Product.id.in_(product_ids), Product.is_active.is_(True))).all() if product_ids else []
    if len(chosen) != len(product_ids):
        raise HTTPException(status_code=422, detail="one_or_more_products_unavailable")
    category = db.get(Category, data.category_id) if data.category_id else None
    if data.category_id and (category is None or not category.is_active):
        raise HTTPException(status_code=422, detail="offer_category_unavailable")
    if not chosen and category is None:
        raise HTTPException(status_code=422, detail="offer_requires_products_or_category")
    starts_at, ends_at = _parse_offer_dates(data.starts_at, data.ends_at)
    if data.is_flash_deal and ends_at is None:
        raise HTTPException(status_code=422, detail="flash_deal_requires_end_date")
    if offer is None:
        offer = Offer(
            title=data.title.strip(),
            description=data.description.strip(),
            discount_type=data.discount_type,
            discount_value=value,
            category=category,
            is_flash_deal=data.is_flash_deal,
            starts_at=starts_at,
            ends_at=ends_at,
            is_active=data.is_active,
            products=chosen,
        )
        db.add(offer)
    else:
        offer.title = data.title.strip()
        offer.description = data.description.strip()
        offer.discount_type = data.discount_type
        offer.discount_value = value
        offer.category = category
        offer.is_flash_deal = data.is_flash_deal
        offer.starts_at = starts_at
        offer.ends_at = ends_at
        offer.is_active = data.is_active
        offer.products = chosen
    db.commit()
    db.refresh(offer)
    cache_invalidate_catalog()
    return offer

@router.get("/offers")
def list_offers(_admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Offer)
        .options(selectinload(Offer.products))
        .order_by(Offer.created_at.desc())
    ).all()
    return {"items": [offer_out(row, db=db) for row in rows]}

@router.post("/offers")
def create_offer(
    payload: OfferInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    return offer_out(_save_offer_fields(db, None, payload), db=db)

@router.put("/offers/{offer_id}")
def update_offer(
    offer_id: int,
    payload: OfferInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    offer = db.scalar(
        select(Offer)
        .options(selectinload(Offer.products))
        .where(Offer.id == offer_id)
    )
    if not offer:
        raise HTTPException(status_code=404, detail="offer_not_found")
    return offer_out(_save_offer_fields(db, offer, payload), db=db)

@router.patch("/offers/{offer_id}/toggle")
def toggle_offer(
    offer_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    offer = db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="offer_not_found")
    offer.is_active = not offer.is_active
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "is_active": offer.is_active}

@router.delete("/offers/{offer_id}")
def delete_offer(
    offer_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    offer = db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="offer_not_found")
    db.execute(delete(offer_products).where(offer_products.c.offer_id == offer_id))
    db.delete(offer)
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True}

@router.get("/campaigns")
def list_campaigns(
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    campaigns = db.scalars(
        select(Campaign).options(selectinload(Campaign.products)).order_by(Campaign.created_at.desc())
    ).all()
    return [campaign_out(campaign) for campaign in campaigns]

@router.post("/campaigns/{campaign_id}/banner")
async def upload_campaign_banner(
    campaign_id: int,
    request: Request,
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="campaign_not_found")
    try:
        banner_path = await save_campaign_banner(file)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if not banner_path:
        raise HTTPException(status_code=422, detail="image_required")
    previous_banner = campaign.banner_path
    campaign.banner_path = banner_path
    db.commit()
    db.refresh(campaign)
    if previous_banner != banner_path:
        delete_campaign_banner(previous_banner)
    cache_invalidate_catalog()
    return campaign_out(campaign)


@router.post("/campaigns")
def create_campaign(
    payload: CampaignInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    return campaign_out(_save_campaign_fields(db, None, payload))

@router.put("/campaigns/{campaign_id}")
def update_campaign(
    campaign_id: int,
    payload: CampaignInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="campaign_not_found")
    return campaign_out(_save_campaign_fields(db, campaign, payload))

@router.patch("/campaigns/{campaign_id}/toggle")
def toggle_campaign(
    campaign_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="campaign_not_found")
    campaign.is_active = not campaign.is_active
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "is_active": campaign.is_active}

@router.delete("/campaigns/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="campaign_not_found")
    previous_banner = campaign.banner_path
    db.execute(delete(campaign_products).where(campaign_products.c.campaign_id == campaign_id))
    db.delete(campaign)
    db.commit()
    delete_campaign_banner(previous_banner)
    cache_invalidate_catalog()
    return {"ok": True}

@router.get("/bundles")
def list_bundles(
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    bundles = db.scalars(
        select(Bundle)
        .options(selectinload(Bundle.products))
        .order_by(Bundle.created_at.desc())
    ).all()
    return [bundle_out(bundle) for bundle in bundles]

@router.post("/bundles")
def create_bundle(
    payload: BundleInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    return bundle_out(_save_bundle_fields(db, None, payload))

@router.put("/bundles/{bundle_id}")
def update_bundle(
    bundle_id: int,
    payload: BundleInput,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    bundle = db.scalar(
        select(Bundle)
        .options(selectinload(Bundle.products))
        .where(Bundle.id == bundle_id)
    )
    if bundle is None:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    return bundle_out(_save_bundle_fields(db, bundle, payload))

@router.patch("/bundles/{bundle_id}/toggle")
def toggle_bundle(
    bundle_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    bundle = db.get(Bundle, bundle_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    bundle.is_active = not bundle.is_active
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "is_active": bundle.is_active}


@router.post("/bundles/{bundle_id}/image")
async def upload_bundle_image(
    bundle_id: int,
    request: Request,
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    bundle = db.get(Bundle, bundle_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    try:
        image_path = await save_bundle_image(file)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if not image_path:
        raise HTTPException(status_code=422, detail="image_required")
    previous_image = bundle.image_path
    bundle.image_path = image_path
    db.commit()
    db.refresh(bundle)
    if previous_image != image_path:
        delete_bundle_image(previous_image)
    cache_invalidate_catalog()
    return bundle_out(bundle)


@router.delete("/bundles/{bundle_id}/image")
def delete_bundle_image_endpoint(
    bundle_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    bundle = db.get(Bundle, bundle_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    previous_image = bundle.image_path
    bundle.image_path = ""
    db.commit()
    delete_bundle_image(previous_image)
    cache_invalidate_catalog()
    return bundle_out(bundle)

@router.delete("/bundles/{bundle_id}")
def delete_bundle(
    bundle_id: int,
    request: Request,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    bundle = db.get(Bundle, bundle_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="bundle_not_found")
    previous_image = bundle.image_path
    db.delete(bundle)
    db.commit()
    delete_bundle_image(previous_image)
    cache_invalidate_catalog()
    return {"ok": True}
