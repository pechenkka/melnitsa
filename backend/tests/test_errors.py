from unittest.mock import MagicMock

from app.core.errors import _is_production

def test_is_production_defaults_true_when_no_settings():
    request = MagicMock()
    request.app.state = MagicMock(spec=[])
    assert _is_production(request) is True

def test_is_production_false_for_dev():
    from app.settings import AppSettings

    request = MagicMock()
    request.app.state.settings = AppSettings(app_env="dev")
    assert _is_production(request) is False

def test_is_production_true_for_prod():
    from app.settings import AppSettings

    request = MagicMock()
    request.app.state.settings = AppSettings(
        app_env="prod",
        pii_encryption_key="key",
        pii_hash_salt="salt",
        pii_hash_pepper="pepper",
        session_hmac_secret="session-secret",
        mcaptcha_verify_url="http://localhost/verify",
        mcaptcha_secret="captcha-secret",
    )
    assert _is_production(request) is True
