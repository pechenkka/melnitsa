import hashlib
import os

from pytest import MonkeyPatch

from app.security import ratelimit
from app.settings import AppSettings

class FakeRedis:
    def __init__(self, results: list[bool | None]) -> None:
        self._results = list(results)
        self.calls: list[tuple[str, str, bool, int | None]] = []

    def set(
        self, key: str, value: str, *, nx: bool = False, px: int | None = None
    ) -> bool | None:
        self.calls.append((key, value, nx, px))
        if self._results:
            return self._results.pop(0)
        return None

def _build_settings() -> AppSettings:
    previous = {
        "REDIS_URL": os.environ.get("REDIS_URL"),
        "RATE_LIMIT_COOLDOWN_MS": os.environ.get("RATE_LIMIT_COOLDOWN_MS"),
    }
    os.environ["REDIS_URL"] = "redis://example"
    os.environ["RATE_LIMIT_COOLDOWN_MS"] = "4000"
    try:
        return AppSettings.from_env()
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

def test_cooldown_allows_then_blocks(monkeypatch: MonkeyPatch) -> None:
    settings = _build_settings()
    fake = FakeRedis([True, None])
    monkeypatch.setattr(ratelimit, "get_redis_client", lambda *args, **kwargs: fake)

    ip = "192.0.2.1"
    allowed, error = ratelimit.cooldown_allowed(settings, ip, is_event=False)
    assert allowed is True
    assert error is None

    allowed, error = ratelimit.cooldown_allowed(settings, ip, is_event=False)
    assert allowed is False
    assert error == "cooldown"

    expected_key = f"cooldown:{hashlib.sha256(ip.encode('utf-8')).hexdigest()}"
    assert fake.calls == [
        (expected_key, "1", True, settings.rate_limit_cooldown_ms),
        (expected_key, "1", True, settings.rate_limit_cooldown_ms),
    ]

def test_cooldown_bypassed_for_event(monkeypatch: MonkeyPatch) -> None:
    settings = _build_settings()
    called = {"value": False}

    def _fake_get_client(*args: object, **kwargs: object) -> FakeRedis:
        called["value"] = True
        return FakeRedis([True])

    monkeypatch.setattr(ratelimit, "get_redis_client", _fake_get_client)

    allowed, error = ratelimit.cooldown_allowed(settings, "192.0.2.1", is_event=True)
    assert allowed is True
    assert error is None
    assert called["value"] is False
