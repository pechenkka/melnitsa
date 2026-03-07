from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlsplit

import httpx

from app.settings import AppSettings


class OutgoingRequestBlocked(httpx.RequestError):
    pass


def _is_loopback_host(host: str) -> bool:
    return host in {"localhost", "127.0.0.1", "::1"}


def _is_allowed_host(host: str, allowed_hosts: Iterable[str]) -> bool:
    host_lower = host.lower()
    for allowed in allowed_hosts:
        allowed_lower = allowed.lower()
        if host_lower == allowed_lower:
            return True
        if host_lower.endswith(f".{allowed_lower}"):
            return True
    return False


def _ensure_url_allowed(url: str, allowed_hosts: Iterable[str]) -> None:
    parsed = urlsplit(url)
    host = parsed.hostname
    if not host:
        raise OutgoingRequestBlocked("Outgoing request missing hostname.")
    if _is_loopback_host(host):
        return
    if not _is_allowed_host(host, allowed_hosts):
        raise OutgoingRequestBlocked(
            f"Outgoing request to '{host}' is not in the allowlist."
        )


def _resolve_allowed_hosts(
    allowed_hosts: Iterable[str] | None,
    settings: AppSettings | None,
) -> list[str]:
    if allowed_hosts is not None:
        return list(allowed_hosts)
    if settings is not None:
        return list(settings.outgoing_http_allowlist)
    raise ValueError("allowed_hosts or settings must be provided")


@dataclass
class AllowlistAsyncTransport(httpx.AsyncBaseTransport):
    allowed_hosts: Iterable[str]
    wrapped: httpx.AsyncBaseTransport | None = None

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        _ensure_url_allowed(str(request.url), self.allowed_hosts)
        transport = self.wrapped or httpx.AsyncHTTPTransport()
        return await transport.handle_async_request(request)


@dataclass
class AllowlistSyncTransport(httpx.BaseTransport):
    allowed_hosts: Iterable[str]
    wrapped: httpx.BaseTransport | None = None

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        _ensure_url_allowed(str(request.url), self.allowed_hosts)
        transport = self.wrapped or httpx.HTTPTransport()
        return transport.handle_request(request)


def create_async_http_client(
    *,
    allowed_hosts: Iterable[str] | None = None,
    settings: AppSettings | None = None,
    **kwargs,
) -> httpx.AsyncClient:
    allowlist = _resolve_allowed_hosts(allowed_hosts, settings)
    transport = AllowlistAsyncTransport(allowed_hosts=allowlist)
    return httpx.AsyncClient(transport=transport, **kwargs)


def create_http_client(
    *,
    allowed_hosts: Iterable[str] | None = None,
    settings: AppSettings | None = None,
    **kwargs,
) -> httpx.Client:
    allowlist = _resolve_allowed_hosts(allowed_hosts, settings)
    transport = AllowlistSyncTransport(allowed_hosts=allowlist)
    return httpx.Client(transport=transport, **kwargs)
