from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse
from typing import Literal, cast
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.admin.auth import (
    login_admin_user,
    get_current_admin,
    get_admin_optional,
    AdminAuthError,
)
from app.admin.sessions import (
    revoke_session,
    DEFAULT_SESSION_CONFIG,
)
from app.api.dependencies import get_session
from app.security.real_ip import get_client_ip
from app.db.models.admin_user import AdminUser
from app.settings import AppSettings
import ipaddress

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


_STATIC_DIR = Path(__file__).resolve().parent / "static"
_HTML_TEMPLATE_PATH = _STATIC_DIR / "admin.html"
_HTML_TEMPLATE_CACHE: str | None = None

def _load_html_template() -> str:
    global _HTML_TEMPLATE_CACHE
    if _HTML_TEMPLATE_CACHE is not None:
        return _HTML_TEMPLATE_CACHE
    try:
        _HTML_TEMPLATE_CACHE = _HTML_TEMPLATE_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.error("Admin SPA template not found at %s", _HTML_TEMPLATE_PATH)
        _HTML_TEMPLATE_CACHE = (
            "<html><body><h1>Admin panel unavailable</h1></body></html>"
        )
    return _HTML_TEMPLATE_CACHE

router = APIRouter(tags=["admin"], prefix="/admin")

def _add_admin_security_headers(response: Response) -> None:
    response.headers.setdefault(
        "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
    )
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store, no-cache, must-revalidate")
    response.headers.setdefault("Pragma", "no-cache")


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1)
    totp_code: str | None = Field(None, min_length=6, max_length=8)

class LoginResponse(BaseModel):
    ok: bool
    message: str | None = None
    user: dict | None = None

class LogoutResponse(BaseModel):
    ok: bool

class AdminUserData(BaseModel):
    id: int
    username: str
    full_name: str | None
    is_superuser: bool
    last_login_at: datetime | None

def _is_loopback_ip(value: str | None) -> bool:
    if not value:
        return False
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False

def _check_localhost_only(request: Request, settings: AppSettings) -> bool:
    if not settings.admin_local_only:
        return True

    client_ip = get_client_ip(request)
    return _is_loopback_ip(client_ip)

@router.post("/api/login")
async def login(
    request: Request,
    body: LoginRequest,
    db: Session = Depends(get_session),
) -> JSONResponse:
    settings = request.app.state.settings


    if not _check_localhost_only(request, settings):
        logger.warning(
            "Non-localhost admin login attempt from %s", get_client_ip(request)
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access is restricted to localhost.",
        )

    ip_address = get_client_ip(request)
    user_agent = request.headers.get("user-agent")

    result = await login_admin_user(
        db,
        settings,
        body.username,
        body.password,
        ip_address=ip_address,
        user_agent=user_agent,
        totp_code=body.totp_code,
    )

    if not result:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    if result == "totp_required":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="TOTP code required.",
            headers={"X-Totp-Required": "true"},
        )

    if result == "totp_invalid":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid TOTP code.",
        )

    if not isinstance(result, tuple):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    admin_user, token = result

    response_data = LoginResponse(
        ok=True,
        message="Login successful",
        user=AdminUserData(
            id=admin_user.id,
            username=admin_user.username,
            full_name=admin_user.full_name,
            is_superuser=admin_user.is_superuser,
            last_login_at=admin_user.last_login_at,
        ).model_dump(),
    )

    response = JSONResponse(content=response_data.model_dump(mode="json"))


    response.set_cookie(
        key=DEFAULT_SESSION_CONFIG.session_cookie_name,
        value=token,
        max_age=DEFAULT_SESSION_CONFIG.session_lifetime_minutes * 60,
        secure=DEFAULT_SESSION_CONFIG.session_cookie_secure,
        httponly=DEFAULT_SESSION_CONFIG.session_cookie_httponly,
        samesite=cast(
            Literal["lax", "strict", "none"],
            DEFAULT_SESSION_CONFIG.session_cookie_samesite,
        ),
        path="/admin",
    )

    _add_admin_security_headers(response)
    return response

@router.post("/api/logout")
async def logout(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_current_admin),
) -> JSONResponse:
    token = request.cookies.get(DEFAULT_SESSION_CONFIG.session_cookie_name)
    if token:
        revoke_session(db, token)

    response_data = LogoutResponse(ok=True)
    response = JSONResponse(content=response_data.model_dump())


    response.delete_cookie(
        key=DEFAULT_SESSION_CONFIG.session_cookie_name,
        path="/admin",
    )

    logger.info("Admin logout: admin_id=%s", admin_user.id)

    _add_admin_security_headers(response)
    return response

@router.get("/api/me")
async def get_current_user(
    response: Response,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_admin_optional),
) -> dict:
    if not admin_user:
        raise AdminAuthError()

    from app.admin.auth import get_user_permissions

    permissions = get_user_permissions(db, admin_user)

    _add_admin_security_headers(response)
    return {
        "id": admin_user.id,
        "username": admin_user.username,
        "full_name": admin_user.full_name,
        "is_superuser": admin_user.is_superuser,
        "is_active": admin_user.is_active,
        "last_login_at": admin_user.last_login_at,
        "totp_enabled": admin_user.totp_enabled,
        "permissions": sorted(list(permissions)),
    }

class ProfileUpdateRequest(BaseModel):
    username: str | None = Field(None, min_length=1, max_length=255)
    current_password: str = Field(..., min_length=1)
    new_password: str | None = Field(None, min_length=12, max_length=128)

@router.put("/api/profile")
async def update_profile(
    request: Request,
    body: ProfileUpdateRequest,
    response: Response,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_current_admin),
) -> dict:
    from app.security.passwords import verify_password, hash_password
    from app.security.password_policy import enforce_password_policy
    from app.admin.sessions import revoke_all_user_sessions

    _add_admin_security_headers(response)


    if not verify_password(body.current_password, admin_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    changed = False


    if body.username and body.username != admin_user.username:
        existing = (
            db.query(AdminUser)
            .filter(
                AdminUser.username.ilike(body.username.strip()),
                AdminUser.id != admin_user.id,
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_CONFLICT,
                detail="Username already taken.",
            )
        admin_user.username = body.username.strip()
        changed = True


    if body.new_password:
        try:
            enforce_password_policy(body.new_password)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )
        hashed_pwd, algo = hash_password(body.new_password)
        admin_user.hashed_password = hashed_pwd
        admin_user.password_algo = algo
        from datetime import datetime as dt, timezone as tz

        admin_user.password_changed_at = dt.now(tz.utc)
        changed = True

    if not changed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No changes provided.",
        )

    db.commit()


    revoke_all_user_sessions(db, admin_user.id)

    logger.info("Admin profile updated: admin_id=%s", admin_user.id)

    return {
        "ok": True,
        "message": "Profile updated successfully. Please log in again.",
    }

@router.get("/api/status")
async def admin_status(
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_admin_optional),
) -> dict:
    _add_admin_security_headers(response)

    if not admin_user:

        return {"authenticated": False}

    settings = request.app.state.settings
    is_localhost = _check_localhost_only(request, settings)

    return {
        "admin_available": is_localhost,
        "authenticated": True,
        "user": {
            "username": admin_user.username,
            "full_name": admin_user.full_name,
        },
    }

@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
async def admin_panel(request: Request) -> HTMLResponse:
    settings = request.app.state.settings

    if not _check_localhost_only(request, settings):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access is restricted to localhost.",
        )

    html_content = _load_html_template()
    response = HTMLResponse(content=html_content)

    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"

    response.headers["Strict-Transport-Security"] = (
        "max-age=31536000; includeSubDomains"
    )

    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    return response
