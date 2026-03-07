from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

from app.main import app

client = TestClient(app, base_url=allowed_base_url(app), raise_server_exceptions=False)

def test_login_requires_username():
    resp = client.post("/admin/api/login", json={"password": "test"})
    assert resp.status_code == 422

def test_login_requires_password():
    resp = client.post("/admin/api/login", json={"username": "admin"})
    assert resp.status_code == 422

def test_login_rejects_empty_body():
    resp = client.post("/admin/api/login", json={})
    assert resp.status_code == 422

def test_login_rejects_empty_username():
    resp = client.post(
        "/admin/api/login",
        json={
            "username": "",
            "password": "test",
        },
    )
    assert resp.status_code == 422
