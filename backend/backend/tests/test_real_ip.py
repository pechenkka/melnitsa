import pytest

from app.security.real_ip import get_real_ip

@pytest.mark.parametrize(
    ("client_host", "x_forwarded_for", "trusted_proxies", "expected"),
    [
        ("203.0.113.10", None, [], "203.0.113.10"),
        ("203.0.113.10", "198.51.100.5", [], "203.0.113.10"),
        ("10.0.0.1", "198.51.100.5", ["10.0.0.0/8"], "198.51.100.5"),
        (
            "10.0.0.1",
            "198.51.100.5, 10.0.0.2",
            ["10.0.0.0/8"],
            "198.51.100.5",
        ),
        (
            "10.0.0.1",
            "198.51.100.5, 10.0.0.2",
            ["10.0.0.0/8", "198.51.100.0/24"],
            "198.51.100.5",
        ),
        (
            "proxy.internal",
            "203.0.113.8, proxy.internal",
            ["proxy.internal"],
            "203.0.113.8",
        ),
    ],
)
def test_get_real_ip(client_host, x_forwarded_for, trusted_proxies, expected) -> None:
    assert (
        get_real_ip(
            client_host=client_host,
            x_forwarded_for=x_forwarded_for,
            trusted_proxies=trusted_proxies,
        )
        == expected
    )

def test_get_real_ip_ignores_xff_without_trusted_proxy() -> None:
    assert (
        get_real_ip(
            client_host="203.0.113.10",
            x_forwarded_for="198.51.100.5",
            trusted_proxies=[],
        )
        == "203.0.113.10"
    )
