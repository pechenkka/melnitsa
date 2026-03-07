from __future__ import annotations

import hashlib
import logging
from typing import cast

from redis.exceptions import RedisError

from app.cache.redis import get_redis_client
from app.security.memory_ratelimit import get_fallback_limiter
from app.settings import AppSettings

logger = logging.getLogger(__name__)

def _redis_unavailable(settings: AppSettings) -> tuple[bool, str | None]:
    if settings.require_redis:
        return False, "redis_unavailable"

    return True, "_use_fallback"

def _fallback_rate_limit(
    ip: str, limit: int, key_prefix: str
) -> tuple[bool, str | None]:
    limiter = get_fallback_limiter()
    key = f"{key_prefix}:{ip}"
    if not limiter.is_allowed(key, limit):
        return False, "rate_limited"
    logger.warning("Redis unavailable; using in-memory rate limiter fallback.")
    return True, None

def redis_rate_limit(
    settings: AppSettings,
    ip: str,
    *,
    is_event: bool = False,
) -> tuple[bool, str | None]:
    if is_event:
        limit_per_minute = max(0, settings.event_rate_limit_per_minute)
        burst = max(0, settings.event_rate_limit_burst)
        key_prefix = "rate:event"
    else:
        limit_per_minute = max(0, settings.rate_limit_per_minute)
        burst = max(0, settings.rate_limit_burst)
        key_prefix = "rate:lead"
    if not ip or limit_per_minute <= 0:
        return True, None
    limit = limit_per_minute + burst
    redis_url = settings.redis_url
    if not redis_url:
        allowed, error = _redis_unavailable(settings)
        if not allowed:
            return False, error
        return _fallback_rate_limit(ip, limit, key_prefix)
    client = get_redis_client(redis_url, socket_timeout=1.0)
    if client is None:
        allowed, error = _redis_unavailable(settings)
        if not allowed:
            return False, error
        return _fallback_rate_limit(ip, limit, key_prefix)

    key = f"{key_prefix}:{hashlib.sha256(ip.encode('utf-8')).hexdigest()}"
    try:
        count = cast(int, client.incr(key))
        if count == 1:
            client.expire(key, 60)
        if count > limit:
            return False, "rate_limited"
    except RedisError:
        allowed, error = _redis_unavailable(settings)
        if not allowed:
            return False, error
        return _fallback_rate_limit(ip, limit, key_prefix)
    return True, None

def _fallback_cooldown(ip: str, cooldown_ms: int) -> tuple[bool, str | None]:
    limiter = get_fallback_limiter()
    key = f"cooldown:{ip}"
    if not limiter.cooldown_check(key, cooldown_ms):
        return False, "cooldown"
    logger.warning("Redis unavailable; using in-memory cooldown fallback.")
    return True, None

def redis_cooldown_check(settings: AppSettings, ip: str) -> tuple[bool, str | None]:
    cooldown_ms = max(0, settings.rate_limit_cooldown_ms)
    if not ip or cooldown_ms <= 0:
        return True, None
    redis_url = settings.redis_url
    if not redis_url:
        allowed, error = _redis_unavailable(settings)
        if not allowed:
            return False, error
        return _fallback_cooldown(ip, cooldown_ms)
    client = get_redis_client(redis_url, socket_timeout=1.0)
    if client is None:
        allowed, error = _redis_unavailable(settings)
        if not allowed:
            return False, error
        return _fallback_cooldown(ip, cooldown_ms)

    key = f"cooldown:{hashlib.sha256(ip.encode('utf-8')).hexdigest()}"
    try:
        allowed_flag = client.set(key, "1", nx=True, px=cooldown_ms)
        if not allowed_flag:
            return False, "cooldown"
    except RedisError:
        allowed, error = _redis_unavailable(settings)
        if not allowed:
            return False, error
        return _fallback_cooldown(ip, cooldown_ms)
    return True, None

def cooldown_allowed(
    settings: AppSettings,
    ip: str,
    *,
    is_event: bool,
) -> tuple[bool, str | None]:
    if is_event:
        return True, None
    return redis_cooldown_check(settings, ip)
