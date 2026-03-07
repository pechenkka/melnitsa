from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

from app.main import app

client = TestClient(app, base_url=allowed_base_url(app))

def test_lead_rejects_malformed_json():
    resp = client.post(
        "/api/lead",
        content=b"not-json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["ok"] is False
    assert data["error"] == "invalid_json"

def test_lead_rejects_non_dict_json():
    resp = client.post(
        "/api/lead",
        content=b"[1,2,3]",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["ok"] is False

def test_lead_honeypot_silently_rejects():
    resp = client.post(
        "/api/lead",
        json={"name": "test", "_hp": "filled-by-bot"},
    )
    data = resp.json()
    assert data.get("stored") is False

def test_lead_event_also_checks_honeypot():
    resp = client.post(
        "/api/lead",
        json={"type": "event", "event": "click", "_hp": "bot"},
    )
    data = resp.json()
    assert data.get("stored") is False
