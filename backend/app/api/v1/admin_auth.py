from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.orm import Session, selectinload

from database.session import get_db
from database.models import (
    AdminUser, Brand, Category, Offer, Order, OrderItem, Product, utcnow_naive,
)
from backend.app.api.deps import require_admin
from backend.app.core.admin_mfa import is_admin_mfa_enabled
from backend.app.api.serializers import order_out
from backend.app.core.mfa_recovery import consume_recovery_code
from backend.app.core.security import (
    get_admin,
    get_csrf_token,
    parse_local_date_boundary,
    rate_limit,
    verify_password,
    burn_password_verification,
    decrypt_totp_secret,
    verify_totp,
)
from backend.app.schemas.requests import LoginInput
from .admin_common import _csrf

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])

@router.get("/session")
def admin_session(request: Request, db: Session = Depends(get_db)):
    admin = get_admin(request, db)
    return {
        "authenticated": bool(admin),
        "username": admin.username if admin else None,
        "csrf_token": get_csrf_token(request),
    }

@router.post("/login")
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)):
    _csrf(request)
    rate_limit(request, limit=6, window_seconds=60, identity="admin-login-ip")
    rate_limit(request, limit=5, window_seconds=300, identity=f"admin-login-user:{payload.username}", include_ip=False)
    admin = db.scalar(
        select(AdminUser).where(
            AdminUser.username == payload.username,
            AdminUser.is_active.is_(True),
        )
    )
    if not admin:
        burn_password_verification(payload.password)
        raise HTTPException(status_code=401, detail="invalid_credentials")
    if not verify_password(admin.password_hash, payload.password):
        raise HTTPException(status_code=401, detail="invalid_credentials")

    mfa_enabled = is_admin_mfa_enabled(db)
    if mfa_enabled:
        if not (admin.totp_enabled and admin.totp_secret_encrypted):
            # Never silently fall back to password-only login when the policy
            # requires MFA but the authenticator is missing.
            raise HTTPException(status_code=503, detail="admin_mfa_not_configured")
        if payload.recovery_code:
            if not consume_recovery_code(db, admin.id, payload.recovery_code):
                raise HTTPException(status_code=401, detail="invalid_credentials")
        else:
            if not admin.totp_secret_encrypted or not payload.totp_code:
                raise HTTPException(status_code=401, detail="mfa_code_required")
            try:
                totp_secret = decrypt_totp_secret(admin.totp_secret_encrypted)
            except RuntimeError:
                raise HTTPException(status_code=503, detail="admin_mfa_configuration_error") from None
            accepted_counter = verify_totp(totp_secret, payload.totp_code)
            if accepted_counter is None:
                raise HTTPException(status_code=401, detail="invalid_credentials")
            # Atomically reject TOTP replay even when two login requests race.
            claimed = db.execute(
                update(AdminUser)
                .where(
                    AdminUser.id == admin.id,
                    or_(AdminUser.totp_last_counter.is_(None), AdminUser.totp_last_counter < accepted_counter),
                )
                .values(totp_last_counter=accepted_counter)
            )
            if claimed.rowcount != 1:
                db.rollback()
                raise HTTPException(status_code=401, detail="invalid_credentials")

    request.session.clear()
    request.session["admin_user_id"] = admin.id
    request.session["admin_session_version"] = admin.session_version
    request.state.admin_user_id = admin.id
    get_csrf_token(request)
    admin.last_login_at = utcnow_naive()
    db.commit()
    return {"authenticated": True, "username": admin.username, "csrf_token": request.session["csrf_token"]}

@router.post("/logout")
def logout(request: Request, _admin: AdminUser = Depends(require_admin)):
    _csrf(request)
    request.session.clear()
    return {"ok": True}

@router.get("/dashboard")
def dashboard(_admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    now = utcnow_naive()
    local_now = datetime.now(timezone(timedelta(hours=1)))
    today_start = parse_local_date_boundary(local_now.date().isoformat())
    month_start = parse_local_date_boundary(
        local_now.replace(day=1).date().isoformat()
    )

    stats = {
        "products": db.scalar(
            select(func.count(Product.id)).where(Product.is_active.is_(True))
        ) or 0,
        "categories": db.scalar(
            select(func.count(Category.id)).where(Category.is_active.is_(True))
        ) or 0,
        "brands": db.scalar(
            select(func.count(Brand.id)).where(Brand.is_active.is_(True))
        ) or 0,
        "offers": db.scalar(
            select(func.count(Offer.id)).where(
                Offer.is_active.is_(True),
                or_(Offer.starts_at.is_(None), Offer.starts_at <= now),
                or_(Offer.ends_at.is_(None), Offer.ends_at >= now),
            )
        ) or 0,
        "new_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "new")
        ) or 0,
        "orders_today": db.scalar(
            select(func.count(Order.id)).where(Order.created_at >= today_start)
        ) or 0,
        "confirmed_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "confirmed")
        ) or 0,
        "cancelled_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "cancelled")
        ) or 0,
        "confirmed_value": str(
            db.scalar(
                select(func.coalesce(func.sum(Order.total), 0)).where(
                    Order.status == "confirmed"
                )
            ) or 0
        ),
    }

    top_products = db.execute(
        select(
            OrderItem.product_name,
            func.sum(OrderItem.quantity).label("quantity"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == "confirmed")
        .group_by(OrderItem.product_name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
    ).all()
    top_brands = db.execute(
        select(Product.brand, func.count(func.distinct(Order.id)).label("orders"))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == "confirmed", Product.brand != "")
        .group_by(Product.brand)
        .order_by(func.count(func.distinct(Order.id)).desc())
        .limit(5)
    ).all()

    # Aggregate trend charts in SQL. Fetching every order from the last year and
    # grouping it in Python made dashboard memory/latency grow with store size.
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        local_created_at = Order.created_at + text("INTERVAL '1 hour'")
        daily_key = func.to_char(local_created_at, "YYYY-MM-DD")
        monthly_key = func.to_char(local_created_at, "YYYY-MM")
    else:
        daily_key = func.strftime("%Y-%m-%d", Order.created_at, "+1 hour")
        monthly_key = func.strftime("%Y-%m", Order.created_at, "+1 hour")

    tomorrow_start = parse_local_date_boundary((local_now.date() + timedelta(days=1)).isoformat())
    daily_rows = db.execute(
        select(
            daily_key.label("date"),
            func.count(Order.id).label("orders"),
            func.coalesce(func.sum(Order.total), 0).label("value"),
        )
        .where(
            Order.status == "confirmed",
            Order.created_at >= today_start - timedelta(days=13),
            Order.created_at < tomorrow_start,
        )
        .group_by(daily_key)
        .order_by(daily_key)
    ).all()
    daily = [
        {"date": day, "orders": int(count), "value": str(value)}
        for day, count, value in daily_rows
    ]

    monthly_rows = db.execute(
        select(
            monthly_key.label("month"),
            func.count(Order.id).label("orders"),
            func.coalesce(func.sum(Order.total), 0).label("value"),
        )
        .where(
            Order.status == "confirmed",
            Order.created_at >= month_start - timedelta(days=365),
            Order.created_at < tomorrow_start,
        )
        .group_by(monthly_key)
        .order_by(monthly_key)
    ).all()
    monthly = [
        {"month": month, "orders": int(count), "value": str(value)}
        for month, count, value in monthly_rows
    ]

    recent_orders = db.scalars(
        select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc()).limit(8)
    ).all()
    return {
        "stats": stats,
        "top_products": [
            {"name": name, "quantity": int(quantity)}
            for name, quantity in top_products
        ],
        "top_brands": [
            {"name": name, "orders": int(order_count)}
            for name, order_count in top_brands
        ],
        "daily": daily,
        "monthly": monthly,
        "recent_orders": [order_out(order) for order in recent_orders],
    }
