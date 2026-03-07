import importlib
import os
from pathlib import Path

from fastapi.testclient import TestClient

from tests.helpers import allowed_base_url

import app.main as main

import app.settings as settings

def _build_client() -> TestClient:
    previous = {
        "ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS"),
        "ADMIN_LOCAL_ONLY": os.environ.get("ADMIN_LOCAL_ONLY"),
    }
    os.environ["ALLOWED_HOSTS"] = "localhost"
    os.environ["ADMIN_LOCAL_ONLY"] = "false"
    importlib.reload(settings)
    importlib.reload(main)
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    return TestClient(main.app, base_url=allowed_base_url(main.app))

def test_admin_spa_static_file_exists() -> None:
    static_path = (
        Path(__file__).resolve().parent.parent
        / "app"
        / "admin"
        / "static"
        / "admin.html"
    )
    assert static_path.exists()
    content = static_path.read_text(encoding="utf-8")
    assert "Alpha Terminal" in content
    assert len(content) > 1000

def test_admin_panel_serves_html() -> None:
    client = _build_client()
    response = client.get("/admin")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")
    assert "Alpha Terminal" in response.text

def test_admin_panel_has_csp_header() -> None:
    client = _build_client()
    response = client.get("/admin")
    csp = response.headers.get("content-security-policy")
    assert csp is not None
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp

def test_admin_panel_has_hsts_header() -> None:
    client = _build_client()
    response = client.get("/admin")
    hsts = response.headers.get("strict-transport-security")
    assert hsts is not None
    assert "max-age=31536000" in hsts

def test_admin_panel_has_referrer_policy() -> None:
    client = _build_client()
    response = client.get("/admin")
    rp = response.headers.get("referrer-policy")
    assert rp == "strict-origin-when-cross-origin"

def test_admin_panel_has_permissions_policy() -> None:
    client = _build_client()
    response = client.get("/admin")
    pp = response.headers.get("permissions-policy")
    assert pp is not None
    assert "camera=()" in pp
    assert "microphone=()" in pp
    assert "geolocation=()" in pp

def test_admin_panel_has_cache_control() -> None:
    client = _build_client()
    response = client.get("/admin")
    cc = response.headers.get("cache-control")
    assert cc is not None
    assert "no-store" in cc

def test_admin_panel_has_x_frame_options() -> None:
    client = _build_client()
    response = client.get("/admin")
    xfo = response.headers.get("x-frame-options")
    assert xfo == "DENY"

def test_admin_panel_has_nosniff() -> None:
    client = _build_client()
    response = client.get("/admin")
    xcto = response.headers.get("x-content-type-options")
    assert xcto == "nosniff"

def test_admin_panel_trailing_slash_serves_html() -> None:
    client = _build_client()
    response = client.get("/admin/")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")
    assert "Alpha Terminal" in response.text
