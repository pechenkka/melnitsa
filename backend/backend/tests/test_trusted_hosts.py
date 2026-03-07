import importlib
import os

from fastapi.testclient import TestClient

import app.main as main
import app.settings as settings

def _build_client(allowed_hosts: list[str], host: str) -> TestClient:
    previous = os.environ.get("ALLOWED_HOSTS")
    os.environ["ALLOWED_HOSTS"] = ",".join(allowed_hosts)
    importlib.reload(settings)
    importlib.reload(main)
    if previous is None:
        os.environ.pop("ALLOWED_HOSTS", None)
    else:
        os.environ["ALLOWED_HOSTS"] = previous
    return TestClient(main.app, base_url=f"http://{host}")

def test_trusted_host_allows_configured_host() -> None:
    client = _build_client(["example.com"], "example.com")

    response = client.get("/healthz")

    assert response.status_code == 200

def test_trusted_host_rejects_unconfigured_host() -> None:
    client = _build_client(["example.com"], "evil.com")

    response = client.get("/healthz")

    assert response.status_code == 400
