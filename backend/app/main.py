from __future__ import annotations

import logging
import uuid
import hashlib
import hmac
import json
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Request
from starlette.types import ASGIApp, Receive, Scope, Send
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.sessions import SessionMiddleware

from backend.app.api.v1 import admin, public
from database.models import AdminAuditLog
from backend.app.core.config import settings
from database.session import build_engine, build_session_factory, get_db
from backend.app.core.security import _trusted_client_ip, rate_limit

class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


_handler = logging.StreamHandler()
_handler.setFormatter(JsonLogFormatter())
_root_logger = logging.getLogger()
if not _root_logger.handlers:
    _root_logger.addHandler(_handler)
_root_logger.setLevel(logging.INFO)
logger = logging.getLogger("microstar.api")


class RequestBodyLimitMiddleware:
    """Enforce a streaming request body cap, including chunked uploads."""

    def __init__(self, app: ASGIApp, max_body_bytes: int):
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                if int(raw_length) > self.max_body_bytes:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send)
                return
        total = 0

        async def limited_receive():
            nonlocal total
            message = await receive()
            if message.get("type") == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_body_bytes:
                    raise BodyLimitExceeded
            return message

        try:
            await self.app(scope, limited_receive, send)
        except BodyLimitExceeded:
            await self._reject(send)

    async def _reject(self, send: Send) -> None:
        body = b'{"detail":"request_body_too_large"}'
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})


class RequestShapeLimitMiddleware:
    """Reject oversized request targets and header sets before FastAPI parses them."""

    def __init__(self, app: ASGIApp, *, max_target_bytes: int = 8192, max_header_bytes: int = 32768, max_header_count: int = 64):
        self.app = app
        self.max_target_bytes = max_target_bytes
        self.max_header_bytes = max_header_bytes
        self.max_header_count = max_header_count

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw_path = scope.get("raw_path") or str(scope.get("path", "/")).encode("utf-8", "replace")
        query = scope.get("query_string", b"")
        headers = scope.get("headers", [])
        header_size = sum(len(name) + len(value) + 4 for name, value in headers)

        if len(raw_path) + len(query) > self.max_target_bytes:
            await self._reject(send, 414, "request_target_too_large")
            return
        if len(headers) > self.max_header_count or header_size > self.max_header_bytes:
            await self._reject(send, 431, "request_headers_too_large")
            return

        await self.app(scope, receive, send)

    @staticmethod
    async def _reject(send: Send, status_code: int, detail: str) -> None:
        body = json.dumps({"detail": detail}, separators=(",", ":")).encode("utf-8")
        await send({"type": "http.response.start", "status": status_code, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})


class BodyLimitExceeded(Exception):
    pass


def create_app(database_url: str | None = None) -> FastAPI:
    engine = build_engine(database_url or settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="MICROSTAR INFORMATIQUE API",
        description="Storefront and administration API for MICROSTAR, Tiaret, Algeria.",
        version="1.0.0",
        docs_url="/api/docs" if not settings.is_production else None,
        redoc_url="/api/redoc" if not settings.is_production else None,
        openapi_url="/api/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.session_factory = build_session_factory(engine)
    app.state.settings = settings
    app.add_middleware(RequestBodyLimitMiddleware, max_body_bytes=(settings.max_upload_mb + 2) * 1024 * 1024)
    app.add_middleware(RequestShapeLimitMiddleware, max_target_bytes=8192, max_header_bytes=32768, max_header_count=64)

    settings.media_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=str(settings.media_dir), check_dir=False), name="media")

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
        session_cookie="microstar_session",
        max_age=60 * 60 * 8,
        same_site="lax",
        https_only=settings.is_production,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        try:
            if request.url.path.startswith("/api/v1/"):
                # Coarse per-client ceiling for every API route; sensitive routes apply
                # tighter additional buckets in their endpoint handlers.
                rate_limit(request, limit=1200, window_seconds=60, identity="__global__")
            response = await call_next(request)
        except HTTPException as exc:
            response = JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)
        except BodyLimitExceeded:
            raise
        except Exception:
            logger.exception("Unhandled API error request_id=%s path=%s", request.state.request_id, request.url.path)
            response = JSONResponse(
                {"detail": "internal_server_error", "request_id": request.state.request_id},
                status_code=500,
            )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Content-Security-Policy", "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data: blob: https:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; upgrade-insecure-requests" if settings.is_production else "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data: blob: https:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if settings.is_production:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        # API responses can contain cart contents, CSRF tokens, admin data or
        # personally identifiable order details. Never allow shared/browser
        # caches to retain them; media assets remain cacheable separately.
        if request.url.path.startswith(("/api/", "/admin")) or request.url.path == "/healthz":
            cache_policy = "no-store"
        elif request.url.path.startswith("/media/"):
            cache_policy = "public, max-age=31536000, immutable"
        else:
            cache_policy = "public, max-age=60, stale-while-revalidate=30"
        response.headers["Cache-Control"] = cache_policy
        response.headers["X-Request-ID"] = request.state.request_id

        # Audit admin mutations and authentication outcomes without storing request bodies,
        # passwords, TOTP codes, query strings, or raw client IP addresses.
        path = request.url.path
        if path.startswith("/api/v1/admin/") and (
            request.method in {"POST", "PUT", "PATCH", "DELETE"}
        ):
            try:
                actor_id = getattr(request.state, "admin_user_id", None)
                try:
                    actor_id = int(actor_id) if actor_id is not None else None
                except (TypeError, ValueError):
                    actor_id = None
                ip_digest = hmac.new(settings.session_secret.encode(), _trusted_client_ip(request).encode(), hashlib.sha256).hexdigest()
                audit_db = app.state.session_factory()
                try:
                    audit_db.add(AdminAuditLog(
                        admin_user_id=actor_id,
                        event="auth.login_attempt" if path.endswith("/login") else "auth.logout" if path.endswith("/logout") else "admin.mutation",
                        method=request.method,
                        path=path[:240],
                        status_code=response.status_code,
                        request_id=request.state.request_id,
                        client_ip_hash=ip_digest,
                    ))
                    audit_db.commit()
                finally:
                    audit_db.close()
            except (SQLAlchemyError, ValueError, TypeError):
                logger.exception("Unable to persist admin audit event request_id=%s", request.state.request_id)
        return response

    app.include_router(public.router)
    app.include_router(admin.router)

    @app.get("/healthz", tags=["Operations"])
    def health(db: Session = Depends(get_db)):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "reachable"}

    @app.get("/", include_in_schema=False)
    def api_root():
        return {"name": "MICROSTAR INFORMATIQUE API", "version": "1.0.0", "health": "/healthz"}

    return app


app = create_app()
