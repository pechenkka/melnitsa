from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.admin.context import get_current_admin_id
from app.core.middleware import (
    get_request_id,
    get_request_ip,
    get_request_path,
    get_request_user_agent,
)
from app.db.models.audit import AuditLog

_AUDIT_LISTENERS_CONFIGURED = False

@dataclass(slots=True)
class _AuditEntry:
    action: str
    instance: object
    changed_fields: list[str] | None

def setup_audit_listeners() -> None:
    global _AUDIT_LISTENERS_CONFIGURED
    if _AUDIT_LISTENERS_CONFIGURED:
        return
    event.listen(Session, "before_flush", _before_flush)
    event.listen(Session, "after_flush_postexec", _after_flush_postexec)
    _AUDIT_LISTENERS_CONFIGURED = True

def _before_flush(
    session: Session,
    flush_context,
    instances,
) -> None:
    if get_current_admin_id() is None:
        return
    pending: list[_AuditEntry] = []
    for instance in session.new:
        if _should_audit(instance):
            pending.append(_AuditEntry("create", instance, None))
    for instance in session.deleted:
        if _should_audit(instance):
            pending.append(_AuditEntry("delete", instance, None))
    for instance in session.dirty:
        if not _should_audit(instance):
            continue
        if not session.is_modified(instance, include_collections=False):
            continue
        pending.append(
            _AuditEntry("update", instance, _changed_columns(instance)),
        )
    if pending:
        session.info.setdefault("audit_entries", []).extend(pending)

def _after_flush_postexec(
    session: Session,
    flush_context,
) -> None:
    entries: list[_AuditEntry] = session.info.pop("audit_entries", [])
    if not entries:
        return
    admin_id = get_current_admin_id()
    if admin_id is None:
        return

    request_id = get_request_id()
    request_path = get_request_path()
    ip_address = get_request_ip()
    user_agent = get_request_user_agent()

    logs: list[AuditLog] = []
    for entry in entries:
        instance = entry.instance
        entity = _entity_name(instance)
        entity_id = _entity_identity(instance)
        meta_json = _build_meta(request_id, request_path, entry.changed_fields)
        logs.append(
            AuditLog(
                admin_id=admin_id,
                action=entry.action,
                entity=entity,
                entity_id=entity_id,
                description=_describe_action(entry.action, entity, entity_id),
                ip_address=ip_address or None,
                user_agent=user_agent or None,
                meta_json=meta_json,
            )
        )
    if logs:
        session.add_all(logs)

def _should_audit(instance: object) -> bool:
    return not isinstance(instance, AuditLog)

def _entity_name(instance: object) -> str:
    return getattr(instance, "__tablename__", instance.__class__.__name__)

def _entity_identity(instance: object) -> str | None:
    state = inspect(instance)
    identity = getattr(state, "identity", None)
    if not identity:
        return None
    if len(identity) == 1:
        return str(identity[0])
    return ":".join(str(item) for item in identity)

def _changed_columns(instance: object) -> list[str]:
    state = inspect(instance)
    attrs = getattr(state, "attrs", [])
    fields: list[str] = []
    for attr in attrs:
        if attr.history.has_changes():
            fields.append(attr.key)
    return fields

def _build_meta(
    request_id: str | None,
    request_path: str | None,
    changed_fields: Iterable[str] | None,
) -> dict[str, object] | None:
    meta: dict[str, object] = {}
    if request_id:
        meta["request_id"] = request_id
    if request_path:
        meta["path"] = request_path
    if changed_fields:
        meta["changed_fields"] = list(changed_fields)
    return meta or None

def _describe_action(action: str, entity: str, entity_id: str | None) -> str:
    if entity_id:
        return f"{action}:{entity}:{entity_id}"
    return f"{action}:{entity}"
