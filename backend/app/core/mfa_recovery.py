from __future__ import annotations

import hashlib
import re
import secrets

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from database.models import AdminRecoveryCode, utcnow_naive

_CODE_HEX_LENGTH = 32
_CODE_RE = re.compile(r"^[A-F0-9]{32}$")


def _normalise(code: str) -> str | None:
    value = re.sub(r"[-\s]", "", (code or "").upper())
    return value if _CODE_RE.fullmatch(value) else None


def _digest(code: str) -> str:
    return hashlib.sha256(code.encode("ascii")).hexdigest()


def issue_recovery_codes(db: Session, admin_user_id: int, count: int = 10) -> list[str]:
    """Replace the previous set with high-entropy one-time backup codes.

    Only the raw values are returned to the caller once. The database stores
    SHA-256 digests; 128-bit random codes are not susceptible to practical
    offline guessing if a database backup is exposed.
    """
    db.execute(delete(AdminRecoveryCode).where(AdminRecoveryCode.admin_user_id == admin_user_id))
    raw_codes: list[str] = []
    records: list[AdminRecoveryCode] = []
    for _ in range(count):
        raw = secrets.token_hex(16).upper()
        raw_codes.append("-".join(raw[i:i + 4] for i in range(0, _CODE_HEX_LENGTH, 4)))
        records.append(AdminRecoveryCode(admin_user_id=admin_user_id, code_hash=_digest(raw)))
    db.add_all(records)
    db.flush()
    return raw_codes


def consume_recovery_code(db: Session, admin_user_id: int, supplied_code: str | None) -> bool:
    """Atomically consume a recovery code exactly once."""
    normalised = _normalise(supplied_code or "")
    if not normalised:
        return False
    result = db.execute(
        update(AdminRecoveryCode)
        .where(
            AdminRecoveryCode.admin_user_id == admin_user_id,
            AdminRecoveryCode.code_hash == _digest(normalised),
            AdminRecoveryCode.used_at.is_(None),
        )
        .values(used_at=utcnow_naive())
    )
    return result.rowcount == 1


def remaining_recovery_codes(db: Session, admin_user_id: int) -> int:
    statement = (
        select(func.count(AdminRecoveryCode.id))
        .where(
            AdminRecoveryCode.admin_user_id == admin_user_id,
            AdminRecoveryCode.used_at.is_(None),
        )
    )
    return int(db.scalar(statement) or 0)
