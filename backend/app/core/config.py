from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def repair_mojibake(value: str) -> str:
    if not value or not any(marker in value for marker in ("Ã", "Â")):
        return value
    try:
        fixed = value.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return value
    return fixed if "�" not in fixed else value


@dataclass(frozen=True)
class Settings:
    app_env: str
    session_secret: str
    database_url: str
    migration_database_url: str | None
    media_dir: Path
    max_upload_mb: int
    frontend_origin: str
    store_name: str
    store_phone: str
    store_email: str
    store_address: str
    store_map_url: str
    store_facebook_url: str
    store_whatsapp_url: str
    redis_url: str | None
    lock_admin_mfa: bool
    mfa_encryption_key: str
    trusted_proxy_cidrs: tuple[str, ...]
    db_pool_size: int
    db_max_overflow: int
    db_pool_timeout: int
    db_statement_timeout_ms: int

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def load_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "development").lower()
    secret = os.getenv("SESSION_SECRET", "dev-only-change-me-before-deployment")
    # MFA is an explicit dashboard choice. LOCK_ADMIN_MFA prevents disabling
    # an already enrolled authenticator but never blocks first-time setup.
    lock_admin_mfa = os.getenv("LOCK_ADMIN_MFA", "false").lower() in {"1", "true", "yes", "on"}
    mfa_key = os.getenv("MFA_ENCRYPTION_KEY", "")
    redis_url = os.getenv("REDIS_URL") or None
    database_url = os.getenv("DATABASE_URL", f"sqlite:///{PROJECT_ROOT / 'microstar.db'}")
    migration_database_url = os.getenv("MIGRATION_DATABASE_URL") or (database_url if app_env != "production" else None)
    if app_env == "production":
        if len(secret) < 48 or any(marker in secret.lower() for marker in ("replace", "change", "example", "dev-only")):
            raise RuntimeError("SESSION_SECRET must be a unique random value with at least 48 characters in production.")
        if not database_url.startswith(("postgresql://", "postgresql+psycopg://")):
            raise RuntimeError("Production deployments must use PostgreSQL through DATABASE_URL.")
        if not redis_url:
            raise RuntimeError("REDIS_URL is required in production for shared rate limiting and caching.")
        # The dashboard lets the single administrator opt in to TOTP at any
        # time, so production must always keep a stable encryption key.
        if not mfa_key:
            raise RuntimeError("MFA_ENCRYPTION_KEY is required in production for administrator authenticator enrollment.")
    if mfa_key:
        try:
            Fernet(mfa_key.encode("ascii"))
        except (ValueError, TypeError, UnicodeEncodeError):
            raise RuntimeError("MFA_ENCRYPTION_KEY must be a valid Fernet key.") from None
    media_raw = Path(os.getenv("MEDIA_DIR", str(PROJECT_ROOT / "media")))
    media_dir = media_raw if media_raw.is_absolute() else (PROJECT_ROOT / media_raw).resolve()
    return Settings(
        app_env=app_env,
        session_secret=secret,
        database_url=database_url,
        migration_database_url=migration_database_url,
        media_dir=media_dir,
        max_upload_mb=max(1, min(20, int(os.getenv("MAX_UPLOAD_MB", "5")))),
        frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:3000").rstrip("/"),
        store_name=os.getenv("STORE_NAME", "MICROSTAR INFORMATIQUE"),
        store_phone=os.getenv("STORE_PHONE", "0798943931"),
        store_email=os.getenv("STORE_EMAIL", "microstar14@yahoo.fr"),
        store_address=repair_mojibake(os.getenv("STORE_ADDRESS", "Route de Sougueur, Hôtel Bouazza, Tiaret, Algérie")),
        store_map_url=os.getenv("STORE_MAP_URL", "https://maps.app.goo.gl/oznHtwtzVtQjqjHZA"),
        store_facebook_url=os.getenv("STORE_FACEBOOK_URL", "https://www.facebook.com/share/19ySr3FoAJ/"),
        store_whatsapp_url=os.getenv("STORE_WHATSAPP_URL", "https://wa.me/213798943931"),
        redis_url=redis_url,
        lock_admin_mfa=lock_admin_mfa,
        mfa_encryption_key=mfa_key,
        trusted_proxy_cidrs=tuple(item.strip() for item in os.getenv("TRUSTED_PROXY_CIDRS", "172.16.0.0/12,127.0.0.1/32,::1/128").split(",") if item.strip()),
        db_pool_size=max(1, min(30, int(os.getenv("DB_POOL_SIZE", "5")))),
        db_max_overflow=max(0, min(50, int(os.getenv("DB_MAX_OVERFLOW", "10")))),
        db_pool_timeout=max(5, min(120, int(os.getenv("DB_POOL_TIMEOUT", "30")))),
        db_statement_timeout_ms=max(1000, min(120000, int(os.getenv("DB_STATEMENT_TIMEOUT_MS", "15000")))),
    )


settings = load_settings()
