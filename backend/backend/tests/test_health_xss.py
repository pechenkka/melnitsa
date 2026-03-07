from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

from app.main import app

client = TestClient(app, base_url=allowed_base_url(app))

def test_health_page_escapes_ip():
    resp = client.get(
        "/admin/health",
        headers={"CF-Connecting-IP": "<script>alert(1)</script>"},
    )
    body = resp.text

    assert "<script>alert(1)</script>" not in body
