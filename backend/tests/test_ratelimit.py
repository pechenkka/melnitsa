from pytest import MonkeyPatch

from app.security import ratelimit
from app.settings import AppSettings

class DummyRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.cooldowns: dict[str, int] = {}

    def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    def expire(self, key: str, ttl: int) -> None:
        self.cooldowns[key] = ttl

    def set(self, key: str, value: str, *, nx: bool, px: int) -> bool:
        if key in self.cooldowns:
            return False
        self.cooldowns[key] = px
        return True

def test_cooldown_blocks_second_call(monkeypatch: MonkeyPatch) -> None:
    dummy = DummyRedis()
    monkeypatch.setattr(ratelimit, "get_redis_client", lambda *_args, **_kwargs: dummy)
    settings = AppSettings(app_env="dev", redis_url="redis://localhost")

    allowed, _ = ratelimit.redis_cooldown_check(settings, "203.0.113.10")
    assert allowed is True
    allowed, reason = ratelimit.redis_cooldown_check(settings, "203.0.113.10")
    assert allowed is False
    assert reason == "cooldown"

def test_cooldown_bypasses_event() -> None:
    settings = AppSettings(app_env="dev")
    allowed, reason = ratelimit.cooldown_allowed(
        settings, "203.0.113.10", is_event=True
    )
    assert allowed is True
    assert reason is None

def test_rate_limit_blocks_after_limit(monkeypatch: MonkeyPatch) -> None:
    dummy = DummyRedis()
    monkeypatch.setattr(ratelimit, "get_redis_client", lambda *_args, **_kwargs: dummy)
    settings = AppSettings(
        app_env="dev",
        redis_url="redis://localhost",
        rate_limit_per_minute=1,
        rate_limit_burst=0,
    )

    allowed, _ = ratelimit.redis_rate_limit(settings, "203.0.113.10")
    assert allowed is True
    allowed, reason = ratelimit.redis_rate_limit(settings, "203.0.113.10")
    assert allowed is False
    assert reason == "rate_limited"

def test_redis_unavailable_blocks_when_required() -> None:
    settings = AppSettings(
        app_env="prod",
        require_redis=True,
        redis_url=None,
        pii_encryption_key="enc",
        pii_hash_salt="salt",
        pii_hash_pepper="pepper",
        session_hmac_secret="session-secret",
        mcaptcha_verify_url="http://localhost/verify",
        mcaptcha_secret="captcha-secret",
    )
    allowed, reason = ratelimit.redis_rate_limit(settings, "203.0.113.10")
    assert allowed is False
    assert reason == "redis_unavailable"

def test_redis_unavailable_allows_when_not_required(caplog) -> None:
    settings = AppSettings(app_env="dev", require_redis=False, redis_url=None)
    with caplog.at_level("WARNING"):
        allowed, reason = ratelimit.redis_rate_limit(settings, "203.0.113.10")
    assert allowed is True
    assert reason is None
    assert "Redis unavailable" in caplog.text
