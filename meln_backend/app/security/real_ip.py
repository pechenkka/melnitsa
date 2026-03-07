from __future__ import annotations

from collections.abc import Iterable
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network
from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

if TYPE_CHECKING:
    from app.settings import AppSettings

X_FORWARDED_FOR_HEADER = "X-Forwarded-For"

def _compile_trusted_proxies(trusted_proxies: Iterable[str]) -> list[object]:
    compiled: list[object] = []
    for proxy in trusted_proxies:
        if not proxy:
            continue
        try:
            compiled.append(ip_network(proxy, strict=False))
        except ValueError:
            compiled.append(proxy.lower())
    return compiled

def _is_trusted_proxy(host: str, compiled_proxies: Iterable[object]) -> bool:
    try:
        host_ip = ip_address(host)
    except ValueError:
        host_ip = None
    host_lower = host.lower()
    for proxy in compiled_proxies:
        if isinstance(proxy, (IPv4Network, IPv6Network)):
            if host_ip and host_ip in proxy:
                return True
        elif host_lower == proxy:
            return True
    return False

def _parse_x_forwarded_for(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]

def is_trusted_proxy(host: str | None, trusted_proxies: Iterable[str]) -> bool:
    if not host:
        return False
    compiled_proxies = _compile_trusted_proxies(trusted_proxies)
    return _is_trusted_proxy(host, compiled_proxies)

def get_real_ip(
    *,
    client_host: str | None,
    x_forwarded_for: str | None,
    trusted_proxies: Iterable[str],
) -> str | None:
    if not client_host:
        return None
    compiled_proxies = _compile_trusted_proxies(trusted_proxies)
    if not x_forwarded_for or not _is_trusted_proxy(client_host, compiled_proxies):
        return client_host

    chain = _parse_x_forwarded_for(x_forwarded_for)
    if not chain:
        return client_host
    chain.append(client_host)
    for ip_address_value in reversed(chain):
        if not _is_trusted_proxy(ip_address_value, compiled_proxies):
            return ip_address_value
    return chain[0]

def get_client_ip(request: Request) -> str:
    settings: AppSettings = request.app.state.settings
    trusted_proxies = settings.trusted_proxies
    client_host = request.client.host if request.client else None

    cf_ip = request.headers.get("cf-connecting-ip", "").strip()
    if (
        settings.allow_cf_connecting_ip
        and cf_ip
        and is_trusted_proxy(client_host, trusted_proxies)
    ):

        try:
            ip_address(cf_ip)
            return cf_ip
        except ValueError:
            pass

    real_ip = get_real_ip(
        client_host=client_host,
        x_forwarded_for=request.headers.get("x-forwarded-for"),
        trusted_proxies=trusted_proxies,
    )
    return real_ip or (client_host or "")

class RealIPMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, trusted_proxies: Iterable[str]) -> None:
        super().__init__(app)
        self._trusted_proxies = list(trusted_proxies)

    async def dispatch(self, request: Request, call_next) -> Response:
        client_host = request.client.host if request.client else None
        real_ip = get_real_ip(
            client_host=client_host,
            x_forwarded_for=request.headers.get(X_FORWARDED_FOR_HEADER),
            trusted_proxies=self._trusted_proxies,
        )
        request.state.real_ip = real_ip
        return await call_next(request)
