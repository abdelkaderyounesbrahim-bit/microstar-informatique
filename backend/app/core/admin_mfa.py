from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from database.models import AdminSecuritySettings, AdminUser, utcnow_naive


def is_admin_mfa_enabled(db: Session) -> bool:
    """Return the singleton administrator's persisted, opt-in MFA policy.

    MFA remains off until the administrator enrolls an authenticator and
    confirms the choice in Settings. LOCK_ADMIN_MFA prevents disabling an
    already enrolled authenticator, but does not lock the owner out before
    the first QR enrollment can be completed.
    """
    enrolled = db.scalar(
        select(AdminUser.id)
        .where(
            AdminUser.is_active.is_(True),
            AdminUser.totp_enabled.is_(True),
            AdminUser.totp_secret_encrypted.is_not(None),
        )
        .limit(1)
    ) is not None

    if settings.lock_admin_mfa:
        return enrolled

    policy = db.get(AdminSecuritySettings, 1)
    if policy is not None:
        return bool(policy.mfa_enabled)

    # Preserve MFA for a previously enrolled account when the singleton row
    # has not yet been initialized. A fresh, un-enrolled account stays on
    # password-only login even if an old seed flag is present.
    return enrolled

def get_or_create_admin_security_settings(db: Session) -> AdminSecuritySettings:
    """Create the singleton settings row without committing the caller's transaction."""
    policy = db.get(AdminSecuritySettings, 1)
    if policy is not None:
        return policy

    values = {
        "id": 1,
        "mfa_enabled": is_admin_mfa_enabled(db),
        "updated_at": utcnow_naive(),
    }
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        statement = postgresql_insert(AdminSecuritySettings).values(**values).on_conflict_do_nothing(
            index_elements=["id"]
        )
        db.execute(statement)
    elif dialect == "sqlite":
        statement = sqlite_insert(AdminSecuritySettings).values(**values).on_conflict_do_nothing(
            index_elements=["id"]
        )
        db.execute(statement)
    else:
        db.add(AdminSecuritySettings(**values))
        db.flush()

    # A concurrent request may have inserted the singleton row first.
    policy = db.get(AdminSecuritySettings, 1)
    if policy is None:
        raise RuntimeError("Unable to initialize administrator security settings.")
    return policy
