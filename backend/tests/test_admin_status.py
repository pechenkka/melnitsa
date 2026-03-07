from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url
from unittest.mock import MagicMock

from app.main import app

from app.api.dependencies import get_session

def _mock_session():
    mock = MagicMock()
    mock.query.return_value.filter_by.return_value.first.return_value = None
    yield mock

app.dependency_overrides[get_session] = _mock_session
client = TestClient(app, base_url=allowed_base_url(app))

def test_admin_status_unauthenticated_minimal():
    resp = client.get("/admin/api/status")
    data = resp.json()
    assert data.get("authenticated") is False
    assert "admin_available" not in data
    assert "client_ip" not in data
    assert "user" not in data

def teardown_module():
    app.dependency_overrides.pop(get_session, None)
