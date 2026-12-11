from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin
from backend.app.core.admin_mfa import get_or_create_admin_security_settings, is_admin_mfa_enabled
from backend.app.core.config import settings
from backend.app.core.security import decrypt_totp_secret, get_csrf_token, rate_limit, verify_password, verify_totp
from backend.app.core.mfa_recovery import consume_recovery_code, issue_recovery_codes, remaining_recovery_codes
from backend.app.core.mfa_enrollment import (
    begin_mfa_enrollment,
    confirm_mfa_enrollment,
    get_pending_enrollment_admin,
)
from backend.app.schemas.requests import AdminMfaEnrollmentConfirmInput, AdminMfaEnrollmentStartInput, AdminMfaSettingsInput
from database.models import AdminSecuritySettings, AdminUser, utcnow_naive
from database.session import get_db
from .admin_common import _csrf

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])


def _security_settings_payload(db: Session, admin: AdminUser) -> dict:
    policy = db.get(AdminSecuritySettings, 1)
    enabled = is_admin_mfa_enabled(db)
    return {
        "mfa_enabled": enabled,
        "mfa_locked": settings.lock_admin_mfa,
        "totp_enrolled": bool(admin.totp_enabled and admin.totp_secret_encrypted),
        "recovery_codes_remaining": remaining_recovery_codes(db, admin.id),
        "updated_at": policy.updated_at.isoformat() if policy and policy.updated_at else None,
    }


@router.get("/login-options")
def login_options(db: Session = Depends(get_db)):
    """Expose only whether the single-admin login needs a second factor."""
    return {"mfa_enabled": is_admin_mfa_enabled(db)}


@router.get("/security-settings")
def read_security_settings(
    admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return _security_settings_payload(db, admin)


@router.post("/security-settings/mfa/enrollment/start")
def start_mfa_enrollment(
    payload: AdminMfaEnrollmentStartInput,
    request: Request,
    admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    rate_limit(request, limit=3, window_seconds=300, identity="admin-mfa-enrollment-start")
    if not verify_password(admin.password_hash, payload.current_password):
        raise HTTPException(status_code=401, detail="invalid_credentials")
    if is_admin_mfa_enabled(db):
        raise HTTPException(status_code=409, detail="admin_mfa_already_enabled")
    enrollment = begin_mfa_enrollment(admin, request, db)
    db.commit()
    enrollment["csrf_token"] = get_csrf_token(request)
    return enrollment


@router.post("/security-settings/mfa/enrollment/confirm")
def confirm_settings_mfa_enrollment(
    payload: AdminMfaEnrollmentConfirmInput,
    request: Request,
    admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    rate_limit(request, limit=5, window_seconds=300, identity="admin-mfa-enrollment-confirm")
    pending_admin, _token = get_pending_enrollment_admin(request, db)
    if pending_admin.id != admin.id:
        raise HTTPException(status_code=403, detail="admin_mfa_enrollment_expired")
    enrolled = confirm_mfa_enrollment(request, db, payload.totp_code, authenticate=False)
    policy = get_or_create_admin_security_settings(db)
    policy.mfa_enabled = True
    policy.updated_by_admin_id = enrolled.id
    policy.updated_at = utcnow_naive()
    recovery_codes = issue_recovery_codes(db, enrolled.id)
    db.commit()
    request.state.admin_user_id = enrolled.id
    response = _security_settings_payload(db, enrolled)
    response["recovery_codes"] = recovery_codes
    return response


@router.put("/security-settings/mfa")
def update_mfa_settings(
    payload: AdminMfaSettingsInput,
    request: Request,
    admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _csrf(request)
    rate_limit(request, limit=5, window_seconds=300, identity="admin-mfa-settings")

    if not verify_password(admin.password_hash, payload.current_password):
        raise HTTPException(status_code=401, detail="invalid_credentials")

    current_enabled = is_admin_mfa_enabled(db)
    if payload.enabled == current_enabled:
        return _security_settings_payload(db, admin)

    if not payload.enabled and settings.lock_admin_mfa:
        raise HTTPException(status_code=403, detail="admin_mfa_locked_by_server")

    # Require a fresh authenticator or one-time recovery proof when changing
    # an already enrolled MFA policy. Initial enablement is completed by the
    # password + QR + TOTP enrollment flow above.

    if not admin.totp_enabled or not admin.totp_secret_encrypted:
        if payload.enabled or current_enabled:
            raise HTTPException(status_code=409, detail="admin_mfa_enrollment_required")
    elif payload.totp_code:
        try:
            secret = decrypt_totp_secret(admin.totp_secret_encrypted)
        except RuntimeError:
            raise HTTPException(status_code=503, detail="admin_mfa_configuration_error") from None
        accepted_counter = verify_totp(secret, payload.totp_code)
        if accepted_counter is None:
            raise HTTPException(status_code=401, detail="invalid_credentials")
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
        admin.totp_last_counter = accepted_counter
    elif payload.recovery_code:
        if not consume_recovery_code(db, admin.id, payload.recovery_code):
            raise HTTPException(status_code=401, detail="invalid_credentials")
    else:
        raise HTTPException(status_code=401, detail="mfa_code_required")

    policy = get_or_create_admin_security_settings(db)
    policy.mfa_enabled = payload.enabled
    policy.updated_by_admin_id = admin.id
    policy.updated_at = utcnow_naive()

    # Revoke previous sessions for the single administrator account while
    # preserving the browser session that performed this security change.
    next_session_version = admin.session_version + 1
    admin.session_version = next_session_version
    request.session["admin_session_version"] = next_session_version
    db.commit()
    db.refresh(policy)
    return _security_settings_payload(db, admin)
