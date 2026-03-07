from unittest.mock import patch, MagicMock

from app.cache.redis import get_redis_client, _pool_cache

def test_get_redis_client_none_url():
    result = get_redis_client(None, socket_timeout=1.0)
    assert result is None

def test_pool_cache_reuses_pool():
    _pool_cache.clear()
    fake_pool = MagicMock()
    with patch("app.cache.redis.redis.ConnectionPool") as mock_cls:
        mock_cls.from_url.return_value = fake_pool
        get_redis_client("redis://localhost:6379", socket_timeout=1.0)
        get_redis_client("redis://localhost:6379", socket_timeout=1.0)
        assert mock_cls.from_url.call_count == 1
    _pool_cache.clear()

def test_pool_cache_different_urls():
    _pool_cache.clear()
    with patch("app.cache.redis.redis.ConnectionPool") as mock_cls:
        mock_cls.from_url.return_value = MagicMock()
        get_redis_client("redis://host1:6379", socket_timeout=1.0)
        get_redis_client("redis://host2:6379", socket_timeout=1.0)
        assert mock_cls.from_url.call_count == 2
    _pool_cache.clear()
