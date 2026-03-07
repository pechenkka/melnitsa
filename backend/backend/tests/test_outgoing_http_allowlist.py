import httpx
import pytest

from app.security.http_client import AllowlistSyncTransport, OutgoingRequestBlocked

def _mock_response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True})

def test_outgoing_http_allowlist_blocks_non_allowed_host() -> None:
    transport = AllowlistSyncTransport(
        allowed_hosts=["localhost"],
        wrapped=httpx.MockTransport(_mock_response),
    )
    with httpx.Client(transport=transport) as client:
        with pytest.raises(OutgoingRequestBlocked):
            client.get("https://example.com")

def test_outgoing_http_allowlist_allows_localhost() -> None:
    transport = AllowlistSyncTransport(
        allowed_hosts=["localhost"],
        wrapped=httpx.MockTransport(_mock_response),
    )
    with httpx.Client(transport=transport) as client:
        response = client.get("http://localhost/healthz")
    assert response.status_code == 200
