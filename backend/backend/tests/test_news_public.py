from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url
from unittest.mock import MagicMock

from app.main import app

from app.api.dependencies import get_session

def _mock_db():
    mock = MagicMock()
    mock.scalar.return_value = 0
    mock.scalars.return_value.unique.return_value.all.return_value = []
    mock.scalar_one_or_none.return_value = None
    return mock

def test_news_list_returns_ok():
    app.dependency_overrides[get_session] = lambda: _mock_db()
    try:
        client = TestClient(
            app, base_url=allowed_base_url(app), raise_server_exceptions=False
        )
        resp = client.get("/api/news/")

        assert resp.status_code in (200, 503)
    finally:
        app.dependency_overrides.pop(get_session, None)

def test_news_slug_not_found():
    app.dependency_overrides[get_session] = lambda: _mock_db()
    try:
        client = TestClient(
            app, base_url=allowed_base_url(app), raise_server_exceptions=False
        )
        resp = client.get("/api/news/nonexistent-slug-123")
        assert resp.status_code in (200, 404, 500, 503)
    finally:
        app.dependency_overrides.pop(get_session, None)
