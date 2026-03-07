import importlib
import os

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

import app.api.routers.leads as lead_mod
import app.main as main
import app.settings as settings

def _build_client() -> TestClient:
    previous = {"ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS")}
    os.environ["ALLOWED_HOSTS"] = "example.com"
    importlib.reload(settings)
    importlib.reload(lead_mod)
    importlib.reload(main)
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

def test_cooldown_blocks_before_minute_limit(monkeypatch: MonkeyPatch) -> None:
    client = _build_client()
    calls: list[str] = []
    written = {"value": False}

    def _cooldown(*args: object, **kwargs: object) -> tuple[bool, str]:
        calls.append("cooldown")
        return False, "cooldown"

    def _rate_limit(*args: object, **kwargs: object) -> tuple[bool, str]:
        calls.append("rate")
        return False, "rate_limited"

    def _append(*args: object, **kwargs: object) -> bool:
        written["value"] = True
        return True

    monkeypatch.setattr(lead_mod, "cooldown_allowed", _cooldown)
    monkeypatch.setattr(lead_mod, "redis_rate_limit", _rate_limit)
    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: True
    )
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    result = _post_lead(client)

    assert result["response"].status_code == 200
    assert result["data"]["ok"] is False
    assert result["data"]["stored"] is False
    assert calls == ["cooldown"]
    assert written["value"] is False

def test_minute_limit_triggers_after_cooldown(monkeypatch: MonkeyPatch) -> None:
    client = _build_client()
    calls: list[str] = []
    written = {"value": False}

    def _cooldown(*args: object, **kwargs: object) -> tuple[bool, str | None]:
        calls.append("cooldown")
        return True, None

    def _rate_limit(*args: object, **kwargs: object) -> tuple[bool, str]:
        calls.append("rate")
        return False, "rate_limited"

    def _append(*args: object, **kwargs: object) -> bool:
        written["value"] = True
        return True

    monkeypatch.setattr(lead_mod, "cooldown_allowed", _cooldown)
    monkeypatch.setattr(lead_mod, "redis_rate_limit", _rate_limit)
    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: True
    )
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    result = _post_lead(client)

    assert result["response"].status_code == 200
    assert result["data"]["ok"] is False
    assert result["data"]["stored"] is False
    assert calls == ["cooldown", "rate"]
    assert written["value"] is False
