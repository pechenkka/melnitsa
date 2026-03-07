from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from typing import cast
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.admin.auth import get_current_admin
from app.api.dependencies import get_session
from app.cache.redis import get_redis_client
from app.db.models.admin_user import AdminUser
from app.security.real_ip import get_client_ip
from app.security.totp import (
    generate_totp_secret,
    build_totp_uri,
    verify_totp_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin-totp"], prefix="/admin")

def _check_totp_rate_limit(request: Request) -> None:
    settings = request.app.state.settings
    ip = get_client_ip(request)
    if not ip or not settings.redis_url:
        return
    client = get_redis_client(settings.redis_url, socket_timeout=1.0)
    if not client:
        return
    key = f"totp:attempts:{ip}"
    try:
        count = cast(int, client.incr(key))
        if count == 1:
            client.expire(key, 60)
        if count > 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many TOTP attempts. Try again later.",
            )
    except HTTPException:
        raise
    except Exception:
        pass

class TotpSetupResponse(BaseModel):
    secret: str
    provisioning_uri: str

class TotpConfirmRequest(BaseModel):
    totp_code: str = Field(..., min_length=6, max_length=8)

class TotpDisableRequest(BaseModel):
    totp_code: str = Field(..., min_length=6, max_length=8)

@router.post("/api/totp/setup", response_model=TotpSetupResponse)
async def totp_setup(
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_current_admin),
) -> TotpSetupResponse:
    if admin_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="TOTP is already enabled. Disable it first to re-setup.",
        )

    secret = generate_totp_secret()
    uri = build_totp_uri(name=admin_user.username, secret=secret)


    admin_user.totp_secret = secret
    admin_user.totp_enabled = False
    admin_user.totp_confirmed_at = None
    db.commit()

    logger.info("TOTP setup initiated for admin user %s", admin_user.id)

    return TotpSetupResponse(secret=secret, provisioning_uri=uri)

@router.post("/api/totp/confirm")
async def totp_confirm(
    request: Request,
    body: TotpConfirmRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_current_admin),
) -> dict:
    if admin_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="TOTP is already enabled.",
        )

    if not admin_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Call /api/totp/setup first.",
        )

    _check_totp_rate_limit(request)

    if not verify_totp_token(admin_user.totp_secret, body.totp_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code.",
        )

    admin_user.totp_enabled = True
    admin_user.totp_confirmed_at = datetime.now(timezone.utc)
    db.commit()

    logger.info("TOTP confirmed and enabled for admin user %s", admin_user.id)

    return {"ok": True, "message": "TOTP enabled successfully."}

@router.post("/api/totp/disable")
async def totp_disable(
    request: Request,
    body: TotpDisableRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(get_current_admin),
) -> dict:
    if not admin_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TOTP is not enabled.",
        )

    if not admin_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TOTP secret not found.",
        )

    _check_totp_rate_limit(request)

    if not verify_totp_token(admin_user.totp_secret, body.totp_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code.",
        )

    admin_user.totp_secret = None
    admin_user.totp_enabled = False
    admin_user.totp_confirmed_at = None
    db.commit()

    logger.info("TOTP disabled for admin user %s", admin_user.id)

    return {"ok": True, "message": "TOTP disabled."}
