from __future__ import annotations

import base64
import hashlib
import hmac
import io
import secrets
from datetime import timedelta

import qrcode
from fastapi import HTTPException, Request
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from backend.app.core.security import (
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    totp_uri,
    verify_totp,
)
from database.models import AdminUser, utcnow_naive

_ENROLLMENT_TTL = timedelta(minutes=10)


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _qr_data_url(uri: str) -> str:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=7, border=4)
    qr.add_data(uri)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#102f45", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def begin_mfa_enrollment(admin: AdminUser, request: Request, db: Session, *, reset_session: bool = False) -> dict:
    """Create a 10-minute one-browser enrollment challenge; never store plaintext TOTP."""
    # Enrollment is initiated only from an authenticated settings flow while
    # MFA is disabled. This intentionally allows replacing an older TOTP seed.
    try:
        secret = generate_totp_secret()
        encrypted = encrypt_totp_secret(secret)
        uri = totp_uri(secret, admin.username)
        qr_data_url = _qr_data_url(uri)
    except (RuntimeError, ValueError):
        raise HTTPException(status_code=503, detail="admin_mfa_configuration_error") from None

    token = secrets.token_urlsafe(32)
    expires_at = utcnow_naive() + _ENROLLMENT_TTL
    admin.totp_pending_secret_encrypted = encrypted
    admin.totp_pending_token_hash = _token_digest(token)
    admin.totp_pending_expires_at = expires_at
    # A disabled authenticator may be re-enrolled in the same 30-second TOTP
    # window as its previous seed; reset the replay counter before verification.
    admin.totp_last_counter = None

    if reset_session:
        request.session.clear()
    request.session["mfa_enrollment_admin_id"] = admin.id
    request.session["mfa_enrollment_token"] = token

    return {
        "qr_data_url": qr_data_url,
        "manual_secret": secret,
        "expires_in_seconds": int(_ENROLLMENT_TTL.total_seconds()),
    }


def get_pending_enrollment_admin(request: Request, db: Session) -> tuple[AdminUser, str]:
    admin_id = request.session.get("mfa_enrollment_admin_id")
    token = request.session.get("mfa_enrollment_token")
    try:
        admin_id = int(admin_id)
    except (TypeError, ValueError, OverflowError):
        raise HTTPException(status_code=403, detail="admin_mfa_enrollment_expired") from None
    if not isinstance(token, str) or len(token) < 32:
        raise HTTPException(status_code=403, detail="admin_mfa_enrollment_expired")

    admin = db.get(AdminUser, admin_id)
    if not admin or not admin.is_active:
        raise HTTPException(status_code=403, detail="admin_mfa_enrollment_expired")
    expected = admin.totp_pending_token_hash or ""
    if not hmac.compare_digest(expected, _token_digest(token)):
        raise HTTPException(status_code=403, detail="admin_mfa_enrollment_expired")
    if (
        not admin.totp_pending_secret_encrypted
        or not admin.totp_pending_expires_at
        or admin.totp_pending_expires_at <= utcnow_naive()
    ):
        admin.totp_pending_secret_encrypted = None
        admin.totp_pending_token_hash = None
        admin.totp_pending_expires_at = None
        db.commit()
        request.session.pop("mfa_enrollment_admin_id", None)
        request.session.pop("mfa_enrollment_token", None)
        raise HTTPException(status_code=410, detail="admin_mfa_enrollment_expired")
    return admin, token


def confirm_mfa_enrollment(
    request: Request,
    db: Session,
    code: str,
    *,
    authenticate: bool,
) -> AdminUser:
    admin, token = get_pending_enrollment_admin(request, db)
    try:
        secret = decrypt_totp_secret(admin.totp_pending_secret_encrypted or "")
    except RuntimeError:
        raise HTTPException(status_code=503, detail="admin_mfa_configuration_error") from None
    accepted_counter = verify_totp(secret, code)
    if accepted_counter is None:
        raise HTTPException(status_code=401, detail="invalid_credentials")

    old_version = admin.session_version
    claimed = db.execute(
        update(AdminUser)
        .where(
            AdminUser.id == admin.id,
            AdminUser.totp_pending_token_hash == _token_digest(token),
            AdminUser.totp_pending_expires_at > utcnow_naive(),
            or_(AdminUser.totp_last_counter.is_(None), AdminUser.totp_last_counter < accepted_counter),
        )
        .values(
            totp_secret_encrypted=admin.totp_pending_secret_encrypted,
            totp_enabled=True,
            totp_last_counter=accepted_counter,
            totp_pending_secret_encrypted=None,
            totp_pending_token_hash=None,
            totp_pending_expires_at=None,
            session_version=old_version + 1,
        )
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=401, detail="invalid_credentials")

    db.commit()
    db.refresh(admin)
    request.session.pop("mfa_enrollment_admin_id", None)
    request.session.pop("mfa_enrollment_token", None)
    if authenticate:
        request.session.clear()
        request.session["admin_user_id"] = admin.id
        request.session["admin_session_version"] = admin.session_version
    else:
        request.session["admin_session_version"] = admin.session_version
    return admin
