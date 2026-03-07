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
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
        "REQUIRE_REDIS": os.environ.get("REQUIRE_REDIS"),
    }
    os.environ["ALLOWED_HOSTS"] = "example.com"
    os.environ["MCAPTCHA_VERIFY_URL"] = "http://localhost/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    os.environ["REQUIRE_REDIS"] = "0"
    importlib.reload(settings)
    importlib.reload(lead_mod)
    importlib.reload(main)
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    return TestClient(main.app, base_url="http://example.com")

def test_invalid_captcha_returns_reject_response(monkeypatch: MonkeyPatch) -> None:
    client = _build_client()
    written = {"value": False}

    async def _verify(*args: object, **kwargs: object) -> tuple[bool, str | None]:
        return False, "captcha_invalid"

    def _append(*args: object, **kwargs: object) -> bool:
        written["value"] = True
        return True

    monkeypatch.setattr(lead_mod, "_verify_mcaptcha", _verify)
    monkeypatch.setattr(lead_mod, "append_ndjson_record", _append)

    payload = {"type": "contact", "form_token": "token", "captcha_token": "bad"}
    response = client.post("/api/lead", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert data["stored"] is False
    assert data["ok"] is False
    assert data["reason"] == "captcha_invalid"
    assert written["value"] is False
