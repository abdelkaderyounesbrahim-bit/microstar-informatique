from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import struct
import time
from dataclasses import replace
from io import BytesIO

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from starlette.datastructures import Headers, UploadFile

from backend.app.core import security
from backend.app.core.config import load_settings
from backend.app.core.security import (
    encrypt_totp_secret,
    get_admin,
    hash_password,
    rate_limit,
    verify_csrf,
    verify_totp,
)
from backend.app.schemas.requests import BundleCartInput, CartItemInput
from backend.app.api.v1 import admin_auth, admin_security
from backend.app import cli as admin_cli
from backend.app.core import admin_mfa
from backend.app.core import mfa_enrollment as admin_mfa_enrollment
from backend.app.main import RequestShapeLimitMiddleware, create_app
from database.base import Base
from database.models import AdminAuditLog, AdminSecuritySettings, AdminUser, Order, utcnow_naive


def _request(*, client_ip: str = "198.51.100.10", session: dict | None = None, path: str = "/api/v1/admin/login") -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("utf-8"),
            "query_string": b"",
            "headers": [],
            "client": (client_ip, 12345),
            "server": ("testserver", 80),
            "session": session if session is not None else {},
        }
    )


def _totp_code(secret: str, now: float) -> str:
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded)
    counter = int(now // 30)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def _new_app(tmp_path):
    database_path = tmp_path / "security-tests.sqlite3"
    app = create_app(f"sqlite:///{database_path}")
    Base.metadata.create_all(app.state.engine)
    return app


def test_totp_matches_rfc6238_six_digit_vector():
    # RFC 6238 test secret; the six-digit output at T=59 is 287082.
    secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    assert verify_totp(secret, "287082", now=59) == 1
    assert verify_totp(secret, "000000", now=59) is None
    assert verify_totp(secret, "12x456", now=59) is None


def test_totp_secret_is_encrypted_and_decryptable(monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(security, "settings", replace(security.settings, mfa_encryption_key=key))
    secret = security.generate_totp_secret()
    encrypted = security.encrypt_totp_secret(secret)
    assert secret not in encrypted
    assert security.decrypt_totp_secret(encrypted) == secret


def test_csrf_requires_constant_time_matching_token():
    request = _request(session={"csrf_token": "a-long-random-token"})
    verify_csrf(request, "a-long-random-token")
    with pytest.raises(HTTPException) as exc:
        verify_csrf(request, "wrong-token")
    assert exc.value.status_code == 403
    with pytest.raises(HTTPException):
        verify_csrf(request, None)


def test_rate_limiter_can_apply_a_global_username_bucket(monkeypatch):
    monkeypatch.setattr(security, "_redis_client", lambda: None)
    monkeypatch.setattr(security, "settings", replace(security.settings, app_env="development", redis_url=None))
    security._rate_buckets.clear()
    monkeypatch.setattr(security, "_next_rate_cleanup", 0.0)

    rate_limit(_request(client_ip="198.51.100.10"), limit=1, window_seconds=300, identity="user:owner", include_ip=False)
    with pytest.raises(HTTPException) as exc:
        rate_limit(_request(client_ip="203.0.113.20"), limit=1, window_seconds=300, identity="user:owner", include_ip=False)
    assert exc.value.status_code == 429


def test_admin_session_version_revokes_previous_cookie(tmp_path):
    app = _new_app(tmp_path)
    factory = app.state.session_factory
    with factory() as db:
        admin = AdminUser(username="owner", password_hash=hash_password("a-very-strong-test-password"), is_active=True)
        db.add(admin)
        db.commit()
        admin_id = admin.id

        current_cookie = _request(session={"admin_user_id": admin_id, "admin_session_version": 1})
        assert get_admin(current_cookie, db) is not None

        admin.session_version += 1
        db.commit()
        stale_cookie = _request(session={"admin_user_id": admin_id, "admin_session_version": 1})
        assert get_admin(stale_cookie, db) is None
        assert stale_cookie.session == {}
    app.state.engine.dispose()


def test_strict_cart_schemas_reject_coercion_and_unbounded_quantities():
    assert CartItemInput.model_validate({"product_id": 2, "quantity": 3}).quantity == 3
    with pytest.raises(ValueError):
        CartItemInput.model_validate({"product_id": "2", "quantity": 3})
    with pytest.raises(ValueError):
        BundleCartInput.model_validate({"bundle_id": 2, "quantity": 100})
    with pytest.raises(ValueError):
        BundleCartInput.model_validate({"bundle_id": -1, "quantity": 1})


def test_upload_rejects_svg_even_when_filename_claims_image(monkeypatch, tmp_path):
    monkeypatch.setattr(security, "settings", replace(security.settings, media_dir=tmp_path, max_upload_mb=5))
    upload = UploadFile(
        filename="payload.svg",
        file=BytesIO(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
        headers=Headers({"content-type": "image/svg+xml"}),
    )
    with pytest.raises(security.ImageUploadError):
        asyncio.run(security._save_optimized_image(upload, "products"))
    assert not list(tmp_path.rglob("*"))


def test_admin_api_denies_anonymous_writes_and_logs_login_attempts(tmp_path, monkeypatch):
    app = _new_app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/dashboard").status_code == 401
        session = client.get("/api/v1/admin/session").json()
        blocked_cart_write = client.post(
            "/api/v1/cart/items",
            json={"product_id": 1, "quantity": 1},
        )
        assert blocked_cart_write.status_code == 403

        failed_login = client.post(
            "/api/v1/admin/login",
            json={"username": "missing-user", "password": "incorrect-password"},
            headers={"X-CSRF-Token": session["csrf_token"]},
        )
        assert failed_login.status_code == 401
        with app.state.session_factory() as db:
            events = db.scalar(select(func.count(AdminAuditLog.id)))
            assert events == 1


def test_login_requires_mfa_and_rejects_totp_replay(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(security, "settings", replace(security.settings, mfa_encryption_key=key, app_env="development", redis_url=None))
    security._rate_buckets.clear()
    app = _new_app(tmp_path)
    secret = security.generate_totp_secret()
    password = "a-very-strong-test-password"
    with app.state.session_factory() as db:
        user = AdminUser(
            username="owner",
            password_hash=hash_password(password),
            is_active=True,
            totp_secret_encrypted=encrypt_totp_secret(secret),
            totp_enabled=True,
            totp_last_counter=None,
        )
        db.add(user)
        db.commit()

    current_time = time.time()
    code = _totp_code(secret, current_time)
    with TestClient(app) as client:
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        first = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password, "totp_code": code},
            headers={"X-CSRF-Token": csrf},
        )
        assert first.status_code == 200
        second = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password, "totp_code": code},
            headers={"X-CSRF-Token": first.json()["csrf_token"]},
        )
        assert second.status_code == 401

        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        logout = client.post("/api/v1/admin/logout", headers={"X-CSRF-Token": csrf})
        assert logout.status_code == 200

    with app.state.session_factory() as db:
        owner = db.scalar(select(AdminUser).where(AdminUser.username == "owner"))
        assert owner is not None and owner.totp_last_counter is not None
        audit_events = [row.event for row in db.scalars(select(AdminAuditLog).order_by(AdminAuditLog.id)).all()]
        assert "auth.login_attempt" in audit_events
        assert "auth.logout" in audit_events
    app.state.engine.dispose()


def test_request_shape_limits_reject_huge_targets_and_headers():
    async def invoke(scope):
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        middleware = RequestShapeLimitMiddleware(lambda *_: None)
        await middleware(scope, receive, send)
        return messages

    base_scope = {"type": "http", "method": "GET", "path": "/", "raw_path": b"/", "query_string": b"q=" + b"x" * 8200, "headers": []}
    target_messages = asyncio.run(invoke(base_scope))
    assert target_messages[0]["status"] == 414

    header_scope = {"type": "http", "method": "GET", "path": "/", "raw_path": b"/", "query_string": b"", "headers": [(b"x-test", b"1")] * 65}
    header_messages = asyncio.run(invoke(header_scope))
    assert header_messages[0]["status"] == 431


def test_global_api_rate_limit_uses_one_shared_bucket_across_paths(monkeypatch):
    monkeypatch.setattr(security, "_redis_client", lambda: None)
    monkeypatch.setattr(security, "settings", replace(security.settings, app_env="development", redis_url=None))
    security._rate_buckets.clear()
    monkeypatch.setattr(security, "_next_rate_cleanup", 0.0)

    first = _request(client_ip="198.51.100.10", path="/api/v1/products")
    second = _request(client_ip="198.51.100.10", path="/api/v1/orders")
    rate_limit(first, limit=1, window_seconds=60, identity="__global__")
    with pytest.raises(HTTPException) as exc:
        rate_limit(second, limit=1, window_seconds=60, identity="__global__")
    assert exc.value.status_code == 429


def test_admin_dashboard_aggregates_trends_in_database(tmp_path):
    app = _new_app(tmp_path)
    now = utcnow_naive()
    with app.state.session_factory() as db:
        owner = AdminUser(
            username="dashboard-owner",
            password_hash=hash_password("a-very-strong-test-password"),
            is_active=True,
        )
        db.add(owner)
        db.add_all([
            Order(
                reference="MS-DASH-0001", first_name="Ali", last_name="One",
                phone="0550000001", wilaya="Tiaret", municipality="Tiaret",
                subtotal=1000, total=1000, status="confirmed", created_at=now,
            ),
            Order(
                reference="MS-DASH-0002", first_name="Sara", last_name="Two",
                phone="0550000002", wilaya="Tiaret", municipality="Tiaret",
                subtotal=2000, total=2000, status="confirmed", created_at=now,
            ),
        ])
        db.commit()
        result = admin_auth.dashboard(owner, db)
        assert result["stats"]["confirmed_orders"] == 2
        assert result["stats"]["confirmed_value"] == "3000.00"
        assert sum(item["orders"] for item in result["daily"]) == 2
        assert sum(item["orders"] for item in result["monthly"]) == 2
        assert len(result["recent_orders"]) == 2
    app.state.engine.dispose()


def test_production_settings_fail_closed_without_redis_and_mfa_key(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "s" * 64)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://app:password@db:5432/microstar")
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("MFA_ENCRYPTION_KEY", raising=False)
    with pytest.raises(RuntimeError, match="REDIS_URL"):
        load_settings()

    monkeypatch.setenv("REDIS_URL", "redis://:password@redis:6379/0")
    with pytest.raises(RuntimeError, match="MFA_ENCRYPTION_KEY"):
        load_settings()

    monkeypatch.setenv("MFA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    settings = load_settings()
    assert settings.is_production is True



def test_production_requires_persistent_mfa_key_even_when_initial_policy_is_false(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "s" * 64)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://app:password@db:5432/microstar")
    monkeypatch.setenv("REDIS_URL", "redis://:password@redis:6379/0")
    monkeypatch.setenv("LOCK_ADMIN_MFA", "false")
    monkeypatch.delenv("MFA_ENCRYPTION_KEY", raising=False)
    with pytest.raises(RuntimeError, match="MFA_ENCRYPTION_KEY"):
        load_settings()


def test_admin_can_toggle_global_mfa_and_login_field_policy(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(security, "settings", replace(security.settings, mfa_encryption_key=key, app_env="development", redis_url=None))
    monkeypatch.setattr(admin_mfa, "settings", replace(admin_mfa.settings, lock_admin_mfa=False))
    monkeypatch.setattr(admin_security, "settings", replace(admin_security.settings, lock_admin_mfa=False))
    monkeypatch.setattr(admin_auth, "verify_totp", lambda secret, code: None)
    monkeypatch.setattr(admin_security, "verify_totp", lambda secret, code: 100 if code == "123456" else None)
    security._rate_buckets.clear()

    app = _new_app(tmp_path)
    password = "a-very-strong-test-password"
    secret = security.generate_totp_secret()
    with app.state.session_factory() as db:
        admin = AdminUser(
            username="owner",
            password_hash=hash_password(password),
            is_active=True,
            totp_secret_encrypted=encrypt_totp_secret(secret),
            totp_enabled=True,
            totp_last_counter=None,
        )
        db.add(admin)
        db.add(AdminSecuritySettings(id=1, mfa_enabled=False))
        db.commit()

    with TestClient(app) as client, TestClient(app) as second_client:
        assert client.get("/api/v1/admin/login-options").json() == {"mfa_enabled": False}
        second_csrf = second_client.get("/api/v1/admin/session").json()["csrf_token"]
        second_login = second_client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password},
            headers={"X-CSRF-Token": second_csrf},
        )
        assert second_login.status_code == 200
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        login = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password},
            headers={"X-CSRF-Token": csrf},
        )
        assert login.status_code == 200

        enabled = client.put(
            "/api/v1/admin/security-settings/mfa",
            json={"enabled": True, "current_password": password, "totp_code": "123456"},
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert enabled.status_code == 200
        assert enabled.json()["mfa_enabled"] is True
        assert enabled.json()["totp_enrolled"] is True
        assert "active_admin_count" not in enabled.json()
        assert "enrolled_admin_count" not in enabled.json()
        assert "can_enable_mfa" not in enabled.json()
        assert client.get("/api/v1/admin/login-options").json() == {"mfa_enabled": True}
        # A second browser session for the same only administrator is revoked.
        assert second_client.get("/api/v1/admin/session").json()["authenticated"] is False

        # The API is authoritative even if a browser submits without the field.
        missing_code = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password},
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert missing_code.status_code == 401
        assert missing_code.json()["detail"] == "mfa_code_required"

        monkeypatch.setattr(admin_security, "verify_totp", lambda secret, code: 101 if code == "123456" else None)
        disabled = client.put(
            "/api/v1/admin/security-settings/mfa",
            json={"enabled": False, "current_password": password, "totp_code": "123456"},
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert disabled.status_code == 200
        assert disabled.json()["mfa_enabled"] is False
        assert client.get("/api/v1/admin/login-options").json() == {"mfa_enabled": False}

        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        logout = client.post("/api/v1/admin/logout", headers={"X-CSRF-Token": csrf})
        assert logout.status_code == 200
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        password_only_login = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password},
            headers={"X-CSRF-Token": csrf},
        )
        assert password_only_login.status_code == 200

    app.state.engine.dispose()


def test_admin_provisioning_rejects_a_second_account(tmp_path, monkeypatch):
    app = _new_app(tmp_path)
    factory = app.state.session_factory
    db = factory()
    db.add(AdminUser(
        username="owner",
        password_hash=hash_password("a-very-strong-test-password"),
        is_active=True,
    ))
    db.commit()
    monkeypatch.setattr(admin_cli, "getpass", lambda _prompt: "a-very-strong-test-password")
    monkeypatch.setattr(admin_cli, "make_session", lambda: (db, app.state.engine))

    with pytest.raises(SystemExit, match="single administrator account"):
        admin_cli.create_admin("second-owner")

    # The existing account remains the only record; no destructive cleanup occurs.
    assert db.scalar(select(func.count(AdminUser.id))) == 1
    app.state.engine.dispose()


def test_mfa_dashboard_lock_prevents_disabling(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(security, "settings", replace(security.settings, mfa_encryption_key=key, app_env="development", redis_url=None))
    monkeypatch.setattr(admin_mfa, "settings", replace(admin_mfa.settings, lock_admin_mfa=True))
    monkeypatch.setattr(admin_security, "settings", replace(admin_security.settings, lock_admin_mfa=True))
    security._rate_buckets.clear()

    app = _new_app(tmp_path)
    password = "a-very-strong-test-password"
    secret = security.generate_totp_secret()
    with app.state.session_factory() as db:
        db.add(AdminUser(
            username="owner",
            password_hash=hash_password(password),
            is_active=True,
            totp_secret_encrypted=encrypt_totp_secret(secret),
            totp_enabled=True,
        ))
        db.add(AdminSecuritySettings(id=1, mfa_enabled=False))
        db.commit()

    with TestClient(app) as client:
        assert client.get("/api/v1/admin/login-options").json() == {"mfa_enabled": True}
        code = _totp_code(secret, time.time())
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        login = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password, "totp_code": code},
            headers={"X-CSRF-Token": csrf},
        )
        assert login.status_code == 200
        result = client.put(
            "/api/v1/admin/security-settings/mfa",
            json={"enabled": False, "current_password": password, "totp_code": "123456"},
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert result.status_code == 403
        assert result.json()["detail"] == "admin_mfa_locked_by_server"

    app.state.engine.dispose()


def test_admin_login_stays_password_only_until_mfa_is_enabled_in_settings(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(security, "settings", replace(security.settings, mfa_encryption_key=key, app_env="development", redis_url=None))
    # The persisted OFF choice keeps login password-only until the owner opts in.
    monkeypatch.setattr(admin_mfa, "settings", replace(admin_mfa.settings, lock_admin_mfa=False))
    security._rate_buckets.clear()

    app = _new_app(tmp_path)
    password = "a-very-strong-test-password"
    with app.state.session_factory() as db:
        db.add(AdminUser(username="owner", password_hash=hash_password(password), is_active=True))
        db.add(AdminSecuritySettings(id=1, mfa_enabled=False))
        db.commit()

    with TestClient(app) as client:
        assert client.get("/api/v1/admin/login-options").json() == {"mfa_enabled": False}
        csrf = client.get("/api/v1/session").json()["csrf_token"]
        login = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password},
            headers={"X-CSRF-Token": csrf},
        )
        assert login.status_code == 200
        assert login.json()["authenticated"] is True
        assert client.get("/api/v1/admin/session").json()["authenticated"] is True
        with app.state.session_factory() as db:
            admin = db.query(AdminUser).filter_by(username="owner").one()
            assert admin.totp_enabled is False
            assert admin.totp_pending_secret_encrypted is None

    app.state.engine.dispose()

def test_admin_can_enroll_mfa_from_settings_and_use_one_time_recovery_codes(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(security, "settings", replace(security.settings, mfa_encryption_key=key, app_env="development", redis_url=None))
    monkeypatch.setattr(admin_mfa, "settings", replace(admin_mfa.settings, lock_admin_mfa=False))
    monkeypatch.setattr(admin_auth, "verify_totp", lambda _secret, _code: None)
    monkeypatch.setattr(admin_mfa_enrollment, "verify_totp", lambda _secret, code: 777 if code == "123456" else None)
    security._rate_buckets.clear()

    app = _new_app(tmp_path)
    password = "a-very-strong-test-password"
    with app.state.session_factory() as db:
        db.add(AdminUser(username="owner", password_hash=hash_password(password), is_active=True))
        db.add(AdminSecuritySettings(id=1, mfa_enabled=False))
        db.commit()

    with TestClient(app) as client:
        csrf = client.get("/api/v1/session").json()["csrf_token"]
        login = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password},
            headers={"X-CSRF-Token": csrf},
        )
        assert login.status_code == 200
        csrf = login.json()["csrf_token"]

        started = client.post(
            "/api/v1/admin/security-settings/mfa/enrollment/start",
            json={"current_password": password},
            headers={"X-CSRF-Token": csrf},
        )
        assert started.status_code == 200
        assert started.json()["qr_data_url"].startswith("data:image/png;base64,")
        assert started.json()["manual_secret"]

        confirmed = client.post(
            "/api/v1/admin/security-settings/mfa/enrollment/confirm",
            json={"totp_code": "123456"},
            headers={"X-CSRF-Token": started.json()["csrf_token"]},
        )
        assert confirmed.status_code == 200
        body = confirmed.json()
        assert body["totp_enrolled"] is True
        assert body["mfa_enabled"] is True
        assert body["recovery_codes_remaining"] == 10
        recovery_codes = body["recovery_codes"]
        assert len(recovery_codes) == 10
        assert all(len(code.replace("-", "")) == 32 for code in recovery_codes)

        settings_after = client.get("/api/v1/admin/security-settings").json()
        assert settings_after["recovery_codes_remaining"] == 10
        assert "recovery_codes" not in settings_after

        # A recovery code can replace a TOTP code once.
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        logout = client.post("/api/v1/admin/logout", headers={"X-CSRF-Token": csrf})
        assert logout.status_code == 200
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        recovery_login = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password, "recovery_code": recovery_codes[0]},
            headers={"X-CSRF-Token": csrf},
        )
        assert recovery_login.status_code == 200
        assert client.get("/api/v1/admin/security-settings").json()["recovery_codes_remaining"] == 9

        # A consumed recovery code is rejected on replay.
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        client.post("/api/v1/admin/logout", headers={"X-CSRF-Token": csrf})
        csrf = client.get("/api/v1/admin/session").json()["csrf_token"]
        replay = client.post(
            "/api/v1/admin/login",
            json={"username": "owner", "password": password, "recovery_code": recovery_codes[0]},
            headers={"X-CSRF-Token": csrf},
        )
        assert replay.status_code == 401

    app.state.engine.dispose()

