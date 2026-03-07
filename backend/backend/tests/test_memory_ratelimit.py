import time

from app.security.memory_ratelimit import InMemoryRateLimiter

def test_is_allowed_within_limit() -> None:
    limiter = InMemoryRateLimiter()
    for i in range(5):
        assert limiter.is_allowed("test:key", 5) is True

def test_is_allowed_blocks_after_limit() -> None:
    limiter = InMemoryRateLimiter()
    for _ in range(3):
        limiter.is_allowed("test:block", 3)
    assert limiter.is_allowed("test:block", 3) is False

def test_is_allowed_different_keys_independent() -> None:
    limiter = InMemoryRateLimiter()
    for _ in range(3):
        limiter.is_allowed("key:a", 3)

    assert limiter.is_allowed("key:a", 3) is False

    assert limiter.is_allowed("key:b", 3) is True

def test_cooldown_check_allows_first_then_blocks() -> None:
    limiter = InMemoryRateLimiter()
    assert limiter.cooldown_check("cooldown:ip1", 5000) is True
    assert limiter.cooldown_check("cooldown:ip1", 5000) is False

def test_cooldown_check_different_keys_independent() -> None:
    limiter = InMemoryRateLimiter()
    assert limiter.cooldown_check("cooldown:ip1", 5000) is True
    assert limiter.cooldown_check("cooldown:ip2", 5000) is True

def test_cleanup_removes_stale_entries() -> None:
    limiter = InMemoryRateLimiter()
    limiter.is_allowed("old:key", 10)

    with limiter._lock:
        limiter._counters["old:key"] = [time.monotonic() - 300]
        limiter._last_cleanup = time.monotonic() - 200

    limiter.is_allowed("new:key", 10)
    with limiter._lock:
        assert "old:key" not in limiter._counters

def test_window_expiration() -> None:
    limiter = InMemoryRateLimiter()

    with limiter._lock:
        limiter._counters["test:window"] = [time.monotonic() - 120]

    assert limiter.is_allowed("test:window", 1, window_seconds=60) is True
