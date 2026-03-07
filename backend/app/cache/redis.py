from __future__ import annotations

import logging
import threading

import redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


_pool_lock = threading.Lock()
_pool_cache: dict[str, redis.ConnectionPool] = {}

def _get_pool(redis_url: str, socket_timeout: float) -> redis.ConnectionPool:
    key = f"{redis_url}:{socket_timeout}"
    pool = _pool_cache.get(key)
    if pool is not None:
        return pool
    with _pool_lock:
        pool = _pool_cache.get(key)
        if pool is not None:
            return pool
        pool = redis.ConnectionPool.from_url(
            redis_url,
            socket_timeout=socket_timeout,
            socket_connect_timeout=socket_timeout,
            max_connections=20,
            retry_on_timeout=False,
        )
        _pool_cache[key] = pool
        return pool

def get_redis_client(
    redis_url: str | None,
    *,
    socket_timeout: float = 1.0,
) -> redis.Redis | None:
    if not redis_url:
        return None
    try:
        pool = _get_pool(redis_url, socket_timeout)
        return redis.Redis(connection_pool=pool)
    except (RedisError, ValueError) as exc:
        logger.debug("Failed to configure Redis client: %s", exc)
        return None

def check_redis(redis_url: str | None, *, socket_timeout: float = 1.0) -> bool:
    client = get_redis_client(redis_url, socket_timeout=socket_timeout)
    if client is None:
        return False
    try:
        return bool(client.ping())
    except RedisError:
        return False
