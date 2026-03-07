import importlib
import os

from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url
from pytest import MonkeyPatch

import app.api.routers.leads as lead_mod
import app.main as main

import app.settings as settings

def _build_client() -> TestClient:
    previous = {"ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS")}
    os.environ["ALLOWED_HOSTS"] = "localhost"
    importlib.reload(settings)
    importlib.reload(lead_mod)
    importlib.reload(main)
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    return TestClient(main.app, base_url=allowed_base_url(main.app))

def test_lead_rate_limited_does_not_persist(monkeypatch: MonkeyPatch) -> None:
    client = _build_client()
    monkeypatch.setattr(
        lead_mod, "cooldown_allowed", lambda *_args, **_kwargs: (True, None)
    )
    monkeypatch.setattr(
        lead_mod, "redis_rate_limit", lambda *_args, **_kwargs: (False, "rate_limited")
    )

    called = {"ndjson": False}

    def fake_append(*_args, **_kwargs) -> bool:
        called["ndjson"] = True
        return True

    monkeypatch.setattr(lead_mod, "append_ndjson_record", fake_append)
    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *_args, **_kwargs: True
    )

    main.app.state.settings = settings.AppSettings(
        app_env="dev",
        allowed_hosts=["localhost"],
        require_redis=False,
        mail_enabled=False,
    )
    response = client.post(
        "/api/lead",
        json={
            "type": "contact",
            "form_token": "token",
            "form_started": "0",
        },
    )

    assert response.status_code == 200
    assert response.json()["stored"] is False
    assert called["ndjson"] is False
