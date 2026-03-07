from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

from app.main import app

client = TestClient(app, base_url=allowed_base_url(app))

def test_frontend_static_index_available() -> None:
    resp = client.get("/index.html")
    assert resp.status_code == 200
    assert "<!DOCTYPE html>" in resp.text

def test_chatbot_endpoint_returns_answer() -> None:
    resp = client.post("/api/chatbot", json={"question": "Какие у вас услуги?"})
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data.get("answer"), str)
    assert data["answer"]
