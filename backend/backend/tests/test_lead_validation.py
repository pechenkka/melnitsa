import importlib
import os

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

import app.api.routers.leads as lead_mod
import app.main as main
import app.settings as settings

def _build_client() -> TestClient:
    previous = {
        "ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS"),
        "APP_ENV": os.environ.get("APP_ENV"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["ALLOWED_HOSTS"] = "example.com"
    os.environ["APP_ENV"] = "dev"
    os.environ.pop("MCAPTCHA_VERIFY_URL", None)
    os.environ.pop("MCAPTCHA_SECRET", None)
    importlib.reload(settings)
    importlib.reload(lead_mod)
    importlib.reload(main)
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    return TestClient(main.app, base_url="http://example.com")

def test_json_too_deep_rejected() -> None:
    client = _build_client()

    payload: dict = {"type": "event", "deep": {}}
    current = payload["deep"]
    for _ in range(25):
        current["nested"] = {}
        current = current["nested"]

    response = client.post("/api/lead", json=payload)
    assert response.status_code == 400
    data = response.json()
    assert data.get("error") == "json_too_deep"

def test_json_too_many_keys_rejected() -> None:
    client = _build_client()

    payload: dict = {"type": "event"}
    for i in range(1005):
        payload[f"k{i}"] = "x"

    response = client.post("/api/lead", json=payload)
    assert response.status_code == 400
    data = response.json()
    assert data.get("error") == "json_too_many_keys"

def test_invalid_json_rejected() -> None:
    client = _build_client()
    response = client.post(
        "/api/lead",
        content=b"{invalid json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    data = response.json()
    assert data.get("error") == "invalid_json"

def test_non_dict_json_rejected() -> None:
    client = _build_client()
    response = client.post(
        "/api/lead",
        content=b'["array", "not", "object"]',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    data = response.json()
    assert data.get("error") == "invalid_payload"

def test_honeypot_rejected() -> None:
    client = _build_client()
    payload = {
        "type": "contact",
        "form_token": "token",
        "website": "http://spam.com",
    }
    response = client.post("/api/lead", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data.get("stored") is False

def test_no_form_token_rejected() -> None:
    client = _build_client()
    payload = {"type": "contact"}
    response = client.post("/api/lead", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data.get("stored") is False

def test_contact_without_captcha_config_allows_submission(
    monkeypatch: MonkeyPatch,
) -> None:
    client = _build_client()
    monkeypatch.setattr(lead_mod, "cooldown_allowed", lambda *a, **k: (True, None))
    monkeypatch.setattr(lead_mod, "redis_rate_limit", lambda *a, **k: (True, None))

    def _append(*_args, **_kwargs):
        return True

    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)
    payload = {"type": "contact", "form_token": "token"}
    response = client.post("/api/lead", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data.get("stored") is True

def test_contact_with_captcha_token_without_config_still_allows_submission(
    monkeypatch: MonkeyPatch,
) -> None:
    client = _build_client()
    monkeypatch.setattr(lead_mod, "cooldown_allowed", lambda *a, **k: (True, None))
    monkeypatch.setattr(lead_mod, "redis_rate_limit", lambda *a, **k: (True, None))

    def _append(*_args, **_kwargs):
        return True

    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)
    payload = {"type": "contact", "form_token": "token", "captcha_token": "token"}
    response = client.post("/api/lead", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data.get("stored") is True

def test_event_type_bypasses_token_check(monkeypatch: MonkeyPatch) -> None:
    client = _build_client()

    def _append(*args, **kwargs):
        return True

    monkeypatch.setattr(lead_mod, "_lead_storage_available", lambda *a, **k: True)
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    payload = {"type": "event", "event": "page_view"}
    response = client.post("/api/lead", json=payload)
    assert response.status_code == 200

def test_forbidden_host() -> None:
    client = _build_client()
    response = client.post(
        "/api/lead",
        json={"type": "contact"},
        headers={"Host": "evil.com"},
    )

    assert response.status_code == 400
