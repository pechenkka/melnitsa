import importlib
import os
from pathlib import Path

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

import app.api.routers.leads as lead_mod
import app.main as main
import app.settings as settings

def _build_client(*, lead_reject_ok: str | None) -> TestClient:
    previous = {
        "ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS"),
        "LEAD_REJECT_OK": os.environ.get("LEAD_REJECT_OK"),
    }
    os.environ["ALLOWED_HOSTS"] = "example.com"
    if lead_reject_ok is None:
        os.environ.pop("LEAD_REJECT_OK", None)
    else:
        os.environ["LEAD_REJECT_OK"] = lead_reject_ok
    try:
        importlib.reload(settings)
        importlib.reload(lead_mod)
        importlib.reload(main)
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return TestClient(main.app, base_url="http://example.com")

def _build_client_with_env(env: dict[str, str | None]) -> TestClient:
    previous = {key: os.environ.get(key) for key in env}
    for key, value in env.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


    env_file = Path(".env")
    env_backup = env_file.read_bytes() if env_file.exists() else None
    env_file.write_bytes(b"")
    try:
        importlib.reload(settings)
        importlib.reload(lead_mod)
        importlib.reload(main)
    finally:
        if env_backup is not None:
            env_file.write_bytes(env_backup)
        elif env_file.exists():
            env_file.unlink()
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return TestClient(main.app, base_url="http://example.com")

def _post_lead(client: TestClient) -> dict:
    payload = {"type": "contact", "form_token": "token"}
    response = client.post("/api/lead", json=payload)
    return {"response": response, "data": response.json()}

def _post_event(client: TestClient) -> dict:
    payload = {"type": "event"}
    response = client.post("/api/lead", json=payload)
    return {"response": response, "data": response.json()}

def test_rate_limit_rejects_with_ok_false_by_default(monkeypatch: MonkeyPatch) -> None:
    client = _build_client(lead_reject_ok=None)
    called = {"written": False}

    def _cooldown(*args: object, **kwargs: object) -> tuple[bool, str]:
        return False, "cooldown"

    def _append(*args: object, **kwargs: object) -> bool:
        called["written"] = True
        return True

    monkeypatch.setattr(lead_mod, "cooldown_allowed", _cooldown)
    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: True
    )
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    result = _post_lead(client)

    assert result["response"].status_code == 200
    assert result["data"]["ok"] is False
    assert result["data"]["stored"] is False
    assert result["data"]["reason"] == "cooldown"
    assert result["data"]["rate_limited"] is True
    assert called["written"] is False

def test_rate_limit_rejects_with_ok_false_even_if_env_true(
    monkeypatch: MonkeyPatch,
) -> None:
    client = _build_client(lead_reject_ok="true")

    def _cooldown(*args: object, **kwargs: object) -> tuple[bool, str]:
        return False, "cooldown"

    monkeypatch.setattr(lead_mod, "cooldown_allowed", _cooldown)

    result = _post_lead(client)

    assert result["response"].status_code == 200
    assert result["data"]["ok"] is False
    assert result["data"]["stored"] is False
    assert result["data"]["reason"] == "cooldown"

def test_prod_missing_redis_url_rejects(monkeypatch: MonkeyPatch) -> None:
    client = _build_client_with_env(
        {
            "ALLOWED_HOSTS": "example.com",
            "APP_ENV": "prod",
            "PII_ENC_KEY": "enc-key",
            "PII_HASH_SALT": "hash-salt",
            "PII_HASH_PEPPER": "hash-pepper",
            "SESSION_HMAC_SECRET": "session-secret",
            "MCAPTCHA_VERIFY_URL": "http://localhost/verify",
            "MCAPTCHA_SECRET": "captcha-secret",
            "REDIS_URL": None,
            "REQUIRE_REDIS": None,
        }
    )
    called = {"written": False}

    def _append(*args: object, **kwargs: object) -> bool:
        called["written"] = True
        return True

    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: True
    )
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    result = _post_event(client)

    assert result["response"].status_code == 200
    assert result["data"]["ok"] is False
    assert result["data"]["stored"] is False
    assert result["data"]["reason"] == "redis_unavailable"
    assert called["written"] is False

def test_dev_missing_redis_url_allows(monkeypatch: MonkeyPatch) -> None:
    client = _build_client_with_env(
        {
            "ALLOWED_HOSTS": "example.com",
            "APP_ENV": "dev",
            "REDIS_URL": None,
            "REQUIRE_REDIS": None,
        }
    )
    called = {"written": False}

    def _append(*args: object, **kwargs: object) -> bool:
        called["written"] = True
        return True

    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: True
    )
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    result = _post_event(client)

    assert result["response"].status_code == 200
    assert result["data"]["ok"] is True
    assert result["data"]["stored"] is True
    assert called["written"] is True

def test_pii_reject_mode_has_explicit_error(monkeypatch: MonkeyPatch) -> None:
    client = _build_client_with_env(
        {
            "ALLOWED_HOSTS": "example.com",
            "APP_ENV": "dev",
            "PII_MODE": "reject",
        }
    )
    called = {"written": False}

    def _append(*args: object, **kwargs: object) -> bool:
        called["written"] = True
        return True

    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: True
    )
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    result = _post_lead(client)

    assert result["response"].status_code == 200
    assert result["data"]["stored"] is False
    assert result["data"]["ok"] is False
    assert result["data"]["reason"] == "pii_not_configured"
    assert called["written"] is False
