from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException, Request

from backend.app.core.security import parse_datetime_local, verify_csrf


def _csrf(request: Request) -> None:
    verify_csrf(request, request.headers.get("x-csrf-token"))


def _decimal(value: str, allow_empty: bool = False) -> Decimal | None:
    if allow_empty and not (value or "").strip():
        return None

    try:
        number = Decimal((value or "").replace(",", ".").strip())
        if not number.is_finite() or number < 0:
            raise ValueError
        number = number.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, AttributeError):
        raise HTTPException(status_code=422, detail="invalid_price") from None

    # Product and bundle columns use NUMERIC(12, 2): ten integer digits.
    if number > Decimal("9999999999.99"):
        raise HTTPException(status_code=422, detail="price_out_of_range")
    return number


def _parse_offer_dates(
    starts_at: str | None, ends_at: str | None
) -> tuple[datetime | None, datetime | None]:
    try:
        start_dt = parse_datetime_local(starts_at)
        end_dt = parse_datetime_local(ends_at)
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="invalid_offer_date") from None

    if start_dt and end_dt and end_dt <= start_dt:
        raise HTTPException(status_code=422, detail="invalid_offer_period")
    return start_dt, end_dt
