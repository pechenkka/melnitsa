import html as html_module
from http import HTTPStatus

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from app.cache.redis import check_redis
from app.db.session import create_db_engine
from app.security.real_ip import get_client_ip
from app.settings import AppSettings

router = APIRouter(tags=["health"])

def _is_loopback_ip(value: str | None) -> bool:
    import ipaddress

    if not value:
        return False
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False

def _admin_access_allowed(request: Request) -> bool:
    settings: AppSettings = request.app.state.settings
    if not settings.admin_local_only:
        return True
    client_ip = get_client_ip(request)
    return _is_loopback_ip(client_ip)

@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}

@router.get("/readyz")
def readyz(request: Request, response: Response) -> dict[str, str]:
    engine = getattr(request.app.state, "db_engine", None)
    settings: AppSettings = request.app.state.settings

    if not settings.database_url and not settings.require_database:
        database_ready = True
    else:
        database_ready = _check_database_engine(settings, engine)

    if not settings.redis_url and not settings.require_redis:
        redis_ready = True
    else:
        redis_ready = check_redis(settings.redis_url)

    if database_ready and redis_ready:
        return {"status": "ok"}

    response.status_code = HTTPStatus.SERVICE_UNAVAILABLE
    return {"status": "not_ready"}

@router.get("/admin/health", response_class=HTMLResponse)
def admin_health(request: Request) -> HTMLResponse:
    if not _admin_access_allowed(request):
        return HTMLResponse(status_code=HTTPStatus.NOT_FOUND, content="Not Found")

    settings: AppSettings = request.app.state.settings
    engine = getattr(request.app.state, "db_engine", None)

    if settings.require_database:
        database_ready = _check_database_engine(settings, engine)
        database_status = "OK" if database_ready else "Unavailable"
    else:
        database_ready = True
        database_status = "Disabled"

    if settings.require_redis:
        redis_ready = check_redis(settings.redis_url)
        redis_status = "OK" if redis_ready else "Unavailable"
    else:
        redis_ready = True
        redis_status = "Disabled"

    html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Alpha-Term Admin</title>
    <style>
      body {{ font-family: "Segoe UI", sans-serif; margin: 32px; background: #0f172a; color: #e2e8f0; }}
      h1 {{ font-size: 28px; margin-bottom: 8px; }}
      .panel {{ background: #111827; border-radius: 12px; padding: 24px; max-width: 720px; }}
      .status {{ display: flex; gap: 16px; flex-wrap: wrap; }}
      .badge {{ padding: 8px 12px; border-radius: 999px; font-weight: 600; }}
      .ok {{ background: #14532d; color: #dcfce7; }}
      .warn {{ background: #7c2d12; color: #ffedd5; }}
      .disabled {{ background: #1f2937; color: #cbd5f5; }}
      .meta {{ margin-top: 16px; font-size: 14px; color: #94a3b8; }}
      .meta code {{ color: #e2e8f0; }}
    </style>
  </head>
  <body>
    <div class="panel">
      <h1>Alpha-Term Admin</h1>
      <p>Access restricted to localhost. Use SSH tunnel if remote.</p>
      <div class="status">
        <span class="badge {"disabled" if database_status == "Disabled" else "ok" if database_ready else "warn"}">Database: {database_status}</span>
        <span class="badge {"disabled" if redis_status == "Disabled" else "ok" if redis_ready else "warn"}">Redis: {redis_status}</span>
      </div>
      <div class="meta">
        <div>Environment: <code>{html_module.escape(settings.app_env)}</code></div>
        <div>Client IP: <code>{html_module.escape(get_client_ip(request) or "unknown")}</code></div>
      </div>
    </div>
  </body>
</html>"""
    return HTMLResponse(content=html)

def _check_database_engine(settings: AppSettings, engine) -> bool:
    if engine is None:
        if not settings.database_url:
            return False
        engine = create_db_engine(settings)
        owns_engine = True
    else:
        owns_engine = False

    try:
        with engine.connect() as connection:
            connection.execute(select(1))
        return True
    except Exception:
        return False
    finally:
        if owns_engine:
            engine.dispose()
