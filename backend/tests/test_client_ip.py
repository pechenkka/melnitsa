from starlette.requests import Request

from app.main import app
from app.security.real_ip import get_client_ip
from app.settings import AppSettings

def test_get_client_ip_ignores_cf_connecting_ip_by_default() -> None:
    original_settings = app.state.settings
    try:
        app.state.settings = AppSettings(
            app_env="dev",
            trusted_proxies=["10.0.0.0/8"],
        )
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"cf-connecting-ip", b"203.0.113.5")],
            "client": ("10.0.0.1", 1234),
            "server": ("testserver", 80),
            "scheme": "http",
            "app": app,
        }
        request = Request(scope)
        assert get_client_ip(request) == "10.0.0.1"
    finally:
        app.state.settings = original_settings
