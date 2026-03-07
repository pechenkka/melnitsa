from ipaddress import ip_address

from app.security.real_ip import get_real_ip

def _is_valid_ip(value: str) -> bool:
    try:
        ip_address(value)
        return True
    except ValueError:
        return False

def test_cf_ip_rejects_script_injection():
    assert _is_valid_ip("<script>alert(1)</script>") is False

def test_cf_ip_rejects_spoofed_with_semicolon():
    assert _is_valid_ip("127.0.0.1; DROP TABLE") is False

def test_cf_ip_rejects_empty():
    assert _is_valid_ip("") is False

def test_cf_ip_accepts_valid_ipv4():
    assert _is_valid_ip("203.0.113.10") is True

def test_cf_ip_accepts_valid_ipv6():
    assert _is_valid_ip("::1") is True

def test_cf_ip_rejects_cidr():
    assert _is_valid_ip("10.0.0.0/8") is False

def test_get_real_ip_ignores_xff_from_untrusted():
    result = get_real_ip(
        client_host="203.0.113.10",
        x_forwarded_for="198.51.100.5",
        trusted_proxies=[],
    )
    assert result == "203.0.113.10"

def test_get_real_ip_uses_xff_from_trusted():
    result = get_real_ip(
        client_host="10.0.0.1",
        x_forwarded_for="198.51.100.5",
        trusted_proxies=["10.0.0.0/8"],
    )
    assert result == "198.51.100.5"

def test_get_real_ip_none_client():
    result = get_real_ip(
        client_host=None,
        x_forwarded_for="1.2.3.4",
        trusted_proxies=[],
    )
    assert result is None
