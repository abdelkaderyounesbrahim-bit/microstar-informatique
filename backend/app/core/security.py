from __future__ import annotations

import hmac
import re
import base64
import binascii
import hashlib
import struct
import ipaddress
import logging
from urllib.parse import quote
import secrets
import time
import unicodedata
from collections import deque
from datetime import datetime, timezone, timedelta
from pathlib import Path
from threading import Lock
from cryptography.fernet import Fernet, InvalidToken
from uuid import uuid4
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import HTTPException, Request, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from .config import settings
from database.models import AdminUser

try:
    from redis import Redis
    from redis.exceptions import RedisError
except ImportError:  # Redis is optional for isolated local tests.
    Redis = None
    class RedisError(Exception):
        pass

_password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
_rate_buckets: dict[str, deque[float]] = {}
_rate_lock = Lock()
_next_rate_cleanup = 0.0
_MAX_RATE_BUCKETS = 20_000
_redis_limiter = None
_dummy_password_hash = _password_hasher.hash("not-a-real-microstar-admin-password")


def _fernet() -> Fernet:
    key = settings.mfa_encryption_key
    if not key:
        raise RuntimeError("MFA_ENCRYPTION_KEY is not configured.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError, UnicodeEncodeError):
        raise RuntimeError("MFA_ENCRYPTION_KEY must be a valid Fernet key.") from None


def encrypt_totp_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("ascii")).decode("ascii")


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_uri(secret: str, username: str) -> str:
    label = quote(f"MICROSTAR:{username}", safe=":")
    issuer = quote("MICROSTAR", safe="")
    return f"otpauth://totp/{label}?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"


def verify_totp(secret: str, code: str | None, now: float | None = None) -> int | None:
    """Verify an RFC 6238 six-digit TOTP and return its time counter."""
    if not code or not re.fullmatch(r"\d{6}", code):
        return None
    normalized = secret.strip().upper()
    normalized += "=" * ((8 - len(normalized) % 8) % 8)
    try:
        key = base64.b32decode(normalized, casefold=True)
    except (ValueError, binascii.Error):
        return None
    counter = int((time.time() if now is None else now) // 30)
    for candidate in (counter - 1, counter, counter + 1):
        digest = hmac.new(key, struct.pack(">Q", candidate), hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
        expected = f"{binary % 1_000_000:06d}"
        if hmac.compare_digest(expected, code):
            return candidate
    return None


def _trusted_client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    try:
        peer_ip = ipaddress.ip_address(peer)
        trusted = any(peer_ip in ipaddress.ip_network(item, strict=False) for item in settings.trusted_proxy_cidrs)
    except ValueError:
        trusted = False
    if trusted:
        forwarded = request.headers.get("x-forwarded-for", "")
        candidate = forwarded.split(",", 1)[0].strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return peer


def _redis_client():
    global _redis_limiter
    if not settings.redis_url or Redis is None:
        return None
    if _redis_limiter is None:
        _redis_limiter = Redis.from_url(
            settings.redis_url, decode_responses=True,
            socket_connect_timeout=0.5, socket_timeout=0.5,
            health_check_interval=30, retry_on_timeout=False,
        )
    return _redis_limiter


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Admin password must contain at least 12 characters.")
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, TypeError):
        return False


def burn_password_verification(password: str) -> None:
    """Reduce username-enumeration timing differences for unknown accounts."""
    verify_password(_dummy_password_hash, password)


def decrypt_totp_secret(encrypted_secret: str) -> str:
    try:
        return _fernet().decrypt(encrypted_secret.encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError, TypeError, UnicodeDecodeError):
        raise RuntimeError("The stored administrator MFA secret cannot be decrypted.") from None


def get_csrf_token(request: Request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


def verify_csrf(request: Request, token: str | None) -> None:
    expected = request.session.get("csrf_token", "")
    if not token or not expected or not hmac.compare_digest(str(token), str(expected)):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


def get_admin(request: Request, db) -> AdminUser | None:
    admin_id = request.session.get("admin_user_id")
    if not admin_id:
        return None
    try:
        admin_pk = int(admin_id)
    except (TypeError, ValueError, OverflowError):
        request.session.pop("admin_user_id", None)
        return None
    user = db.get(AdminUser, admin_pk)
    session_version = request.session.get("admin_session_version")
    if (
        not user or not user.is_active
        or session_version != user.session_version
    ):
        request.session.clear()
        return None
    return user


def rate_limit(
    request: Request, limit: int = 8, window_seconds: int = 60, *, identity: str = "", include_ip: bool = True,
) -> None:
    """Shared Redis fixed-window limiter; bounded in-memory fallback is for development only."""
    global _next_rate_cleanup
    client_ip = _trusted_client_ip(request)
    scope_key = client_ip if include_ip else "global"
    route_scope = "__all_api_routes__" if identity == "__global__" else request.url.path
    raw_key = f"{scope_key}:{route_scope}:{identity}"
    key = "microstar:ratelimit:v1:" + hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    client = _redis_client()
    if client is not None:
        try:
            count = int(client.eval(
                "local n = redis.call('INCR', KEYS[1]); "
                "if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]); end; "
                "return n",
                1, key, max(1, window_seconds),
            ))
            if count > limit:
                raise HTTPException(status_code=429, detail="Too many requests")
            return
        except HTTPException:
            raise
        except RedisError:
            logging.getLogger("microstar.security").exception("Shared rate limiter unavailable")
            if settings.is_production:
                raise HTTPException(status_code=503, detail="rate_limiter_unavailable") from None
    elif settings.is_production:
        raise HTTPException(status_code=503, detail="rate_limiter_unavailable")

    now = time.monotonic()
    with _rate_lock:
        if now >= _next_rate_cleanup:
            stale_before = now - max(window_seconds, 60)
            stale_keys = [bucket_key for bucket_key, values in _rate_buckets.items()
                          if not values or values[-1] <= stale_before]
            for bucket_key in stale_keys:
                _rate_buckets.pop(bucket_key, None)
            _next_rate_cleanup = now + 60
        bucket = _rate_buckets.setdefault(key, deque())
        while bucket and now - bucket[0] >= window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(status_code=429, detail="Too many requests")
        bucket.append(now)
        if len(_rate_buckets) > _MAX_RATE_BUCKETS:
            oldest_key = next(iter(_rate_buckets))
            if oldest_key != key:
                _rate_buckets.pop(oldest_key, None)


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return slug or f"item-{uuid4().hex[:8]}"


def parse_datetime_local(value: str | None) -> datetime | None:
    """Convert a browser datetime-local value from Algeria time to naive UTC.

    Explicit offsets and ``Z`` values are respected. Offset-free values are
    interpreted as Africa/Algiers (UTC+1), matching the store's operating locale.
    """
    if not value:
        return None

    parsed = datetime.fromisoformat(value)
    algeria_offset = timezone(timedelta(hours=1))
    source = parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=algeria_offset)
    return source.astimezone(timezone.utc).replace(tzinfo=None)


def parse_local_date_boundary(value: str, *, end: bool = False) -> datetime:
    """Return the UTC boundary for an inclusive Algeria-local calendar date."""
    parsed_date = datetime.fromisoformat(value).date()
    if end:
        parsed_date += timedelta(days=1)
    local_midnight = datetime.combine(parsed_date, datetime.min.time())
    return parse_datetime_local(local_midnight.isoformat())  # type: ignore[return-value]


def clean_phone(value: str) -> str:
    phone = re.sub(r"[\s().-]", "", value or "")
    if not re.fullmatch(r"(?:\+213|0)(?:[567]\d{8})", phone):
        raise ValueError("invalid_phone")
    return phone


class ImageUploadError(ValueError):
    """A safe, user-facing image validation error code."""


async def _save_optimized_image(upload: UploadFile | None, subdirectory: str) -> str:
    """Validate image bytes (not browser MIME alone) and save an optimized WebP."""
    if not upload or not upload.filename:
        return ""

    if subdirectory not in {"products", "categories", "campaigns", "bundles", "articles"}:
        raise ImageUploadError("image_invalid_destination")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    payload = await upload.read(max_bytes + 1)
    if not payload:
        raise ImageUploadError("image_empty")
    if len(payload) > max_bytes:
        raise ImageUploadError("image_too_large")

    from io import BytesIO

    # Some Windows/mobile pickers report JPEG as image/jpg or image/pjpeg.
    # MIME is only a hint: Pillow inspects the actual bytes before we accept it.
    mime_aliases = {
        "image/jpeg": "JPEG",
        "image/jpg": "JPEG",
        "image/pjpeg": "JPEG",
        "image/x-jpeg": "JPEG",
        "image/png": "PNG",
        "image/x-png": "PNG",
        "image/webp": "WEBP",
        "application/octet-stream": None,
        "binary/octet-stream": None,
    }
    declared_mime = (upload.content_type or "").split(";", 1)[0].strip().casefold()
    declared_format = mime_aliases.get(declared_mime)
    if declared_mime and declared_mime not in mime_aliases:
        raise ImageUploadError("image_mime_unsupported")

    try:
        with Image.open(BytesIO(payload)) as probe:
            actual_format = (probe.format or "").upper()
            width, height = probe.size
            if width < 1 or height < 1:
                raise ImageUploadError("image_dimensions")
            if width * height > 30_000_000:
                raise ImageUploadError("image_dimensions")
            if actual_format not in {"JPEG", "PNG", "WEBP"}:
                raise ImageUploadError("image_format_unsupported")
            if declared_format is not None and declared_format != actual_format:
                raise ImageUploadError("image_mime_mismatch")
            probe.verify()

        with Image.open(BytesIO(payload)) as source:
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
    except ImageUploadError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        raise ValueError("image_decode_failed") from None

    try:
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.getchannel("A"))
        output = BytesIO()
        background.save(output, format="WEBP", quality=84, method=6)
    except (OSError, ValueError):
        raise ValueError("image_webp_encode_failed") from None

    target_dir = settings.media_dir / subdirectory
    filename = f"{uuid4().hex}.webp"
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / filename).write_bytes(output.getvalue())
    except OSError:
        raise ValueError("image_storage_failed") from None

    return f"/media/{subdirectory}/{filename}"


async def save_product_image(upload: UploadFile | None) -> str:
    return await _save_optimized_image(upload, "products")


async def save_category_image(upload: UploadFile | None) -> str:
    return await _save_optimized_image(upload, "categories")


async def save_campaign_banner(upload: UploadFile | None) -> str:
    return await _save_optimized_image(upload, "campaigns")


async def save_bundle_image(upload: UploadFile | None) -> str:
    return await _save_optimized_image(upload, "bundles")


async def save_blog_cover(upload: UploadFile | None) -> str:
    return await _save_optimized_image(upload, "articles")


def _delete_generated_image(image_path: str | None, subdirectory: str) -> None:
    if not image_path or not image_path.startswith(f"/media/{subdirectory}/"):
        return

    filename = Path(image_path).name
    if not filename.endswith(".webp"):
        return

    target_dir = (settings.media_dir / subdirectory).resolve()
    target = (target_dir / filename).resolve()
    if target.parent != target_dir:
        return

    try:
        target.unlink(missing_ok=True)
    except OSError:
        import logging

        logging.getLogger("microstar.media").warning(
            "Unable to remove obsolete %s image: %s", subdirectory, target, exc_info=True
        )


def delete_product_image(image_path: str | None) -> None:
    _delete_generated_image(image_path, "products")


def delete_category_image(image_path: str | None) -> None:
    _delete_generated_image(image_path, "categories")


def delete_campaign_banner(image_path: str | None) -> None:
    _delete_generated_image(image_path, "campaigns")


def delete_bundle_image(image_path: str | None) -> None:
    _delete_generated_image(image_path, "bundles")


def delete_blog_cover(image_path: str | None) -> None:
    _delete_generated_image(image_path, "articles")
