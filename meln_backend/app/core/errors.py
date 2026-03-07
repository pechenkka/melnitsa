from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

logger = logging.getLogger(__name__)

def _is_production(request: Request) -> bool:
    settings = getattr(request.app.state, "settings", None)
    if settings is None:

        return True
    return settings.app_env == "prod"

async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception", exc_info=exc)
    if _is_production(request):
        payload = {"detail": "Internal Server Error"}
    else:
        payload = {"detail": str(exc), "error": exc.__class__.__name__}
    return JSONResponse(status_code=HTTP_500_INTERNAL_SERVER_ERROR, content=payload)

def add_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(Exception, unhandled_exception_handler)
