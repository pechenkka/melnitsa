from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_role import AdminPermission
from app.db.models.admin_user import AdminUser
from app.db.models.site_settings import SiteSetting

router = APIRouter(tags=["admin_settings"], prefix="/admin/api/settings")


_ALLOWED_KEYS: set[str] = {
    "show_demo_data",
}

class SettingUpdate(BaseModel):
    value: str = Field(..., max_length=500)

@router.get("")
@router.get("/")
async def list_settings(
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.SETTINGS_READ)),
) -> dict:
    rows = db.scalars(select(SiteSetting)).all()
    result = {row.key: row.value for row in rows}

    defaults = {"show_demo_data": "false"}
    for key, default in defaults.items():
        result.setdefault(key, default)
    return {"ok": True, "settings": result}

@router.put("/{key}")
async def update_setting(
    key: str,
    body: SettingUpdate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.SETTINGS_UPDATE)),
) -> dict:
    if key not in _ALLOWED_KEYS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown setting key: {key}",
        )

    row = db.get(SiteSetting, key)
    if row is None:
        row = SiteSetting(key=key, value=body.value)
        db.add(row)
    else:
        row.value = body.value
    db.commit()

    return {"ok": True, "key": key, "value": body.value}
