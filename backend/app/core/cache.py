from __future__ import annotations

import json
import logging
import os
from typing import Any

try:
    from redis import Redis
    from redis.exceptions import RedisError
except ImportError:  # Redis is optional for local development and unit tests.
    Redis = None

    class RedisError(Exception):
        pass

logger = logging.getLogger(__name__)
_client: Redis | None = None
_disabled = False


def _redis() -> Redis | None:
    global _client, _disabled

    if _disabled or Redis is None:
        return None

    if _client is None:
        redis_url = os.getenv("REDIS_URL")
        if not redis_url:
            _disabled = True
            return None
        _client = Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=0.35,
            socket_timeout=0.35,
        )

    return _client


def cache_get(key: str) -> Any | None:
    client = _redis()
    if client is None:
        return None

    try:
        value = client.get(f"microstar:{key}")
        return json.loads(value) if value else None
    except (RedisError, ValueError, TypeError):
        logger.warning("Redis cache read failed", exc_info=True)
        return None


def cache_set(key: str, value: Any, ttl: int = 90) -> None:
    client = _redis()
    if client is None:
        return

    try:
        client.setex(
            f"microstar:{key}",
            max(1, ttl),
            json.dumps(value, ensure_ascii=False, separators=(",", ":")),
        )
    except (RedisError, TypeError, ValueError):
        logger.warning("Redis cache write failed", exc_info=True)


def cache_invalidate_catalog() -> None:
    """Expire cached storefront data after a catalog or order mutation."""
    client = _redis()
    if client is None:
        return

    try:
        for pattern in ("microstar:home:*", "microstar:suggestions:*"):
            for key in client.scan_iter(match=pattern, count=200):
                client.delete(key)
    except RedisError:
        logger.warning("Redis cache invalidation failed", exc_info=True)
