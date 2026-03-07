import importlib
import os
import re

from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

import app.main as main

import app.settings as settings

def _build_client() -> TestClient:
    previous = {"ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS")}
    os.environ["ALLOWED_HOSTS"] = "localhost"
    importlib.reload(settings)
    importlib.reload(main)
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    return TestClient(main.app, base_url=allowed_base_url(main.app))

def test_request_id_generated() -> None:
    client = _build_client()
    response = client.get("/healthz")
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert len(request_id) > 0

def test_request_id_preserved_when_valid() -> None:
    client = _build_client()
    response = client.get("/healthz", headers={"X-Request-ID": "my-custom-id-123"})
    assert response.headers.get("X-Request-ID") == "my-custom-id-123"

def test_request_id_replaced_when_invalid() -> None:
    client = _build_client()
    response = client.get(
        "/healthz", headers={"X-Request-ID": "invalid header\ninjection"}
    )
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert "\n" not in request_id

    assert re.match(r"^[a-f0-9\-]{36}$", request_id)

def test_healthz_returns_200() -> None:
    client = _build_client()
    response = client.get("/healthz")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "ok"

def test_cors_headers_absent_without_origin() -> None:
    client = _build_client()
    response = client.get("/healthz")
    assert "access-control-allow-origin" not in response.headers
