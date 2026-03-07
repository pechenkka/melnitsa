import pytest

from app.security.http_client import OutgoingRequestBlocked, _ensure_url_allowed

def test_outgoing_allowlist_blocks_external_host() -> None:
    with pytest.raises(OutgoingRequestBlocked):
        _ensure_url_allowed("https://example.com/verify", ["localhost"])

def test_outgoing_allowlist_allows_localhost() -> None:
    _ensure_url_allowed("http://localhost/verify", ["localhost"])
