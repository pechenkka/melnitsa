from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

from app.main import app

def test_healthz_returns_ok() -> None:
    client = TestClient(app, base_url=allowed_base_url(app))

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
