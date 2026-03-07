from __future__ import annotations

import contextvars
import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"

_REQUEST_ID_RE = re.compile(r"^[a-zA-Z0-9\-_.]{1,128}$")

request_id_ctx_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id",
    default=None,
)
request_ip_ctx_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_ip",
    default=None,
)
request_path_ctx_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_path",
    default=None,
)
request_status_ctx_var: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "request_status",
    default=None,
)
request_user_agent_ctx_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_user_agent",
    default=None,
)

def get_request_id() -> str | None:
    return request_id_ctx_var.get()

def get_request_ip() -> str | None:
    return request_ip_ctx_var.get()

def get_request_path() -> str | None:
    return request_path_ctx_var.get()

def get_request_status() -> int | None:
    return request_status_ctx_var.get()

def get_request_user_agent() -> str | None:
    return request_user_agent_ctx_var.get()

class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:

        raw_id = request.headers.get(REQUEST_ID_HEADER) or ""
        request_id = raw_id if _REQUEST_ID_RE.match(raw_id) else str(uuid.uuid4())
        token = request_id_ctx_var.set(request_id)
        ip_token = request_ip_ctx_var.set(getattr(request.state, "real_ip", None))
        path_token = request_path_ctx_var.set(request.url.path)
        status_token = request_status_ctx_var.set(None)
        user_agent_token = request_user_agent_ctx_var.set(
            request.headers.get("user-agent")
        )
        try:
            response = await call_next(request)
            request_status_ctx_var.set(response.status_code)
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            request_status_ctx_var.reset(status_token)
            request_path_ctx_var.reset(path_token)
            request_ip_ctx_var.reset(ip_token)
            request_id_ctx_var.reset(token)
            request_user_agent_ctx_var.reset(user_agent_token)
