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

def test_stored_true_when_db_write_succeeds_but_ndjson_off(
    monkeypatch: MonkeyPatch,
) -> None:
    client = _build_client()

    class _FakeSession:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def __enter__(self) -> "_FakeSession":
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

        def add(self, *args: object, **kwargs: object) -> None:
            return None

        def commit(self) -> None:
            return None

    monkeypatch.setattr(lead_mod, "Session", _FakeSession)
    monkeypatch.setattr(
        lead_mod, "_lead_storage_available", lambda *args, **kwargs: False
    )
    monkeypatch.setattr(
        lead_mod, "redis_rate_limit", lambda *args, **kwargs: (True, None)
    )

    client.app.state.db_engine = object()
    client.app.state.settings.database_url = "mysql+pymysql://example"

    response = client.post("/api/lead", json={"type": "event", "event": "page_view"})

    assert response.status_code == 200
    data = response.json()
    assert data["db_stored"] is True
    assert data["ndjson_stored"] is False
    assert data["stored"] is True
    assert data["ok"] is True
