from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

from app.main import app

from app.settings import AppSettings

def test_readyz_ok_when_dependencies_disabled() -> None:
    original_settings = app.state.settings
    try:
        app.state.settings = AppSettings(
            app_env="dev",
            require_database=False,
            require_redis=False,
            database_url=None,
            redis_url=None,
        )
        client = TestClient(app, base_url=allowed_base_url(app))
        response = client.get("/readyz")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
    finally:
        app.state.settings = original_settings

def test_readyz_not_ready_when_dependencies_required() -> None:
    original_settings = app.state.settings
    try:
        app.state.settings = AppSettings(
            app_env="prod",
            require_database=True,
            require_redis=True,
            database_url=None,
            redis_url=None,
            pii_encryption_key="enc",
            pii_hash_salt="salt",
            pii_hash_pepper="pepper",
            session_hmac_secret="session-secret",
            mcaptcha_verify_url="http://localhost/verify",
            mcaptcha_secret="captcha-secret",
        )
        client = TestClient(app, base_url=allowed_base_url(app))
        response = client.get("/readyz")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
    finally:
        app.state.settings = original_settings
