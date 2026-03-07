from __future__ import annotations

import json
import logging
import re
import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.leads import Lead, LeadEvent, Subscriber
from app.db.models.notification_recipient import (
    NotificationDeliveryLog,
    NotificationRecipient,
)
from app.security.http_client import OutgoingRequestBlocked, create_async_http_client
from app.security.pii import PiiSettings, build_pii_hashes, encrypt_pii, hash_pii
from app.security.ratelimit import cooldown_allowed, redis_rate_limit
from app.security.real_ip import get_client_ip
from app.settings import AppSettings
from app.storage.ndjson import append_ndjson_record, ensure_ndjson_dir

logger = logging.getLogger(__name__)

router = APIRouter(tags=["leads"])

def _clean_header_value(value: str) -> str:
    cleaned = value.strip().replace("\r", " ").replace("\n", " ").replace("\x00", "")
    return "".join(c for c in cleaned if c == "\t" or (ord(c) >= 0x20))

def _limit_str(value: str, max_len: int) -> str:
    value = value.strip()
    if max_len <= 0:
        return ""
    encoded = value.encode("utf-8")
    if len(encoded) <= max_len:
        return value
    truncated = encoded[:max_len]
    return truncated.decode("utf-8", errors="ignore")

def _validate_json_payload(
    payload: object, settings: AppSettings
) -> tuple[bool, str | None]:
    max_depth = settings.max_json_depth
    max_keys = settings.max_json_keys
    if max_depth <= 0 and max_keys <= 0:
        return True, None

    total_keys = 0
    stack: list[tuple[object, int]] = [(payload, 1)]
    while stack:
        current, depth = stack.pop()
        if max_depth > 0 and depth > max_depth:
            return False, "json_too_deep"
        if isinstance(current, dict):
            if max_keys > 0:
                total_keys += len(current)
                if total_keys > max_keys:
                    return False, "json_too_many_keys"
            for value in current.values():
                if isinstance(value, (dict, list)):
                    stack.append((value, depth + 1))
        elif isinstance(current, list):
            if max_keys > 0 and len(current) > max_keys:
                return False, "json_array_too_large"
            for value in current:
                if isinstance(value, (dict, list)):
                    stack.append((value, depth + 1))
    return True, None

def _sanitize_extra_payload(
    extra: dict[str, object],
    settings: AppSettings,
) -> dict[str, object]:
    max_depth = settings.max_json_depth
    max_keys = settings.max_json_keys
    max_string_len = settings.max_str_len
    max_key_len = 120
    total_keys = 0

    def sanitize(value: object, depth: int) -> object:
        nonlocal total_keys
        if max_depth > 0 and depth > max_depth:
            return None
        if isinstance(value, str):
            return _limit_str(value, max_string_len)
        if value is None or isinstance(value, (int, float, bool)):
            return value
        if isinstance(value, dict):
            sanitized: dict[str, object] = {}
            for key, item in value.items():
                if max_keys > 0 and total_keys >= max_keys:
                    break
                total_keys += 1
                key_text = _limit_str(str(key), max_key_len)
                sanitized_value = sanitize(item, depth + 1)
                if sanitized_value is not None:
                    sanitized[key_text] = sanitized_value
            return sanitized
        if isinstance(value, list):
            sanitized_list: list[object] = []
            for item in value:
                sanitized_item = sanitize(item, depth + 1)
                if sanitized_item is not None:
                    sanitized_list.append(sanitized_item)
            return sanitized_list
        return _limit_str(str(value), max_string_len)

    sanitized_extra = sanitize(extra, 1)
    return sanitized_extra if isinstance(sanitized_extra, dict) else {}

def _lead_host_allowed(host: str, settings: AppSettings) -> bool:
    host = re.sub(r":\d+$", "", host.strip().lower())
    allowed_hosts = {
        re.sub(r":\d+$", "", item.strip().lower())
        for item in settings.allowed_hosts
        if item.strip()
    }
    return host in allowed_hosts

def _lead_storage_dir(settings: AppSettings) -> Path:
    return Path(settings.ndjson_dir)

def _lead_storage_available(settings: AppSettings) -> bool:
    data_dir = _lead_storage_dir(settings)
    return ensure_ndjson_dir(data_dir)

async def _verify_mcaptcha(
    token: str,
    ip: str,
    settings: AppSettings,
) -> tuple[bool, str | None]:
    verify_url = settings.mcaptcha_verify_url
    secret = settings.mcaptcha_secret

    if not verify_url or not secret:
        if settings.app_env != "prod":
            logger.info("mCaptcha is not configured; allowing non-prod submission.")
            return True, None
        logger.warning("mCaptcha is not configured; rejecting form submission in prod.")
        return False, "captcha_unavailable"

    if not token:
        return False, "captcha_required"

    payload: dict[str, str] = {"token": token, "secret": secret}
    if ip:
        payload["ip"] = ip

    timeout_seconds = settings.mcaptcha_timeout_seconds or 5
    try:
        async with create_async_http_client(
            timeout=httpx.Timeout(timeout_seconds),
            allowed_hosts=settings.outgoing_http_allowlist,
        ) as client:
            response = await client.post(verify_url, json=payload)
        if response.status_code != HTTPStatus.OK:
            logger.warning(
                "mCaptcha verification failed with status %s.", response.status_code
            )
            return False, "captcha_unavailable"
        data = response.json()
    except (httpx.RequestError, OutgoingRequestBlocked, ValueError) as exc:
        logger.warning("mCaptcha verification failed: %s", exc)
        return False, "captcha_unavailable"

    valid = data.get("valid")
    if valid is None:
        valid = data.get("success")
    if valid is None:
        valid = data.get("ok")
    if isinstance(valid, bool) and valid:
        return True, None
    return False, "captcha_invalid"

def _lead_send_email(
    payload: dict,
    record: dict,
    page: str,
    href: str,
    ref: str,
    settings: AppSettings,
    *,
    engine: object = None,
    lead_id: int | None = None,
) -> bool:
    if not settings.mail_enabled:
        return False
    send_type = record.get("type", "")
    from_address = (settings.mail_from or "").strip()
    if not from_address:
        logger.warning(
            "Email sending is enabled but MAIL_FROM is missing; skipping email."
        )
        return False

    to_list: list[str] = []
    cc_list: list[str] = []

    if engine is not None:
        try:
            with Session(engine) as rcp_session:
                active_recipients = (
                    rcp_session.query(NotificationRecipient)
                    .filter(NotificationRecipient.is_active.is_(True))
                    .order_by(NotificationRecipient.priority)
                    .all()
                )
                for rcp in active_recipients:


                    types_filter = rcp.lead_types
                    if not types_filter or send_type in types_filter:
                        if rcp.priority == 1:
                            to_list.append(rcp.email)
                        else:
                            cc_list.append(rcp.email)
        except Exception:
            logger.exception(
                "Failed to query notification recipients; falling back to MAIL_TO."
            )


    if not to_list and not cc_list:
        to_fallback = (settings.mail_to or "").strip()
        if to_fallback:
            to_list = [to_fallback]

    if not to_list:
        logger.warning(
            "No email recipients found and MAIL_TO is not set; skipping email."
        )
        return False

    subject = (
        "Подписка на новости"
        if send_type == "subscribe"
        else ("Заявка с сайта" if send_type == "contact" else "Запрос КП")
    )
    subject = _clean_header_value(subject)

    max_s = settings.max_str_len
    lines: list[str] = [f"Type: {send_type}"]
    if record.get("site"):
        lines.append(f"Site: {record['site']}")
    if page:
        lines.append(f"Page: {page}")
    if href:
        lines.append(f"URL: {href}")
    if ref:
        lines.append(f"Ref: {ref}")
    name = _limit_str(str(payload.get("name", "")), min(120, max_s))
    phone = _limit_str(str(payload.get("phone", "")), min(80, max_s))
    email = _limit_str(str(payload.get("email", "")), min(160, max_s))
    direction = _limit_str(str(payload.get("direction", "")), min(50, max_s))
    message_text = _limit_str(str(payload.get("message", "")), min(2000, max_s * 4))
    if name:
        lines.append(f"Name: {name}")
    if phone:
        lines.append(f"Phone: {phone}")
    if email:
        lines.append(f"Email: {email}")
    if direction:
        lines.append(f"Direction: {direction}")
    if message_text:
        lines.append(f"Message: {message_text}")

    message = EmailMessage()
    message["To"] = ", ".join(to_list)
    if cc_list:
        message["Cc"] = ", ".join(cc_list)
    message["From"] = from_address
    message["Reply-To"] = from_address
    message["Subject"] = subject
    message.set_content("\n".join(lines) + "\n")

    smtp_ok = False
    smtp_error: str | None = None
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
            if hasattr(smtp, "starttls"):
                try:
                    smtp.starttls()
                except Exception:
                    pass
            smtp.send_message(message)
        smtp_ok = True
    except (OSError, smtplib.SMTPException) as exc:
        smtp_error = str(exc)

    if engine is not None:
        try:
            with Session(engine) as log_session:
                log_entry = NotificationDeliveryLog(
                    lead_id=lead_id,
                    recipients_to=to_list,
                    recipients_cc=cc_list,
                    sent_at=datetime.now(tz=timezone.utc),
                    status="ok" if smtp_ok else "error",
                    error_message=smtp_error,
                )
                log_session.add(log_entry)
                log_session.commit()
        except Exception:
            logger.exception("Failed to write notification delivery log")

    return smtp_ok

def _lead_reject_response(
    settings: AppSettings,
    *,
    is_spam: bool,
    rate_limited: bool,
    reason: str,
    spam_reason: str = "",
    error: str | None = None,
) -> JSONResponse:
    status_code = settings.lead_reject_status_code or HTTPStatus.OK
    content: dict[str, object] = {
        "ok": False,
        "stored": False,
        "emailed": False,
        "reason": reason,
        "spam": is_spam,
        "rate_limited": rate_limited,
    }
    if spam_reason:
        content["spam_reason"] = spam_reason
    if error:
        content["error"] = error
    return JSONResponse(status_code=status_code, content=content)

def _save_subscriber(
    engine: object,
    record: dict,
    settings: AppSettings,
    original_payload: dict | None = None,
) -> bool:
    if not engine or not settings.database_url:
        return False
    email_val = str(record.get("email", "")).strip()
    if not email_val:
        return False

    raw_email = ""
    if original_payload:
        raw_email = str(original_payload.get("email", "")).strip().lower()

    pii_settings = PiiSettings.from_app_settings(settings)
    email_hash = ""
    if (
        raw_email
        and pii_settings.mode == "encrypt"
        and pii_settings.hash_salt
        and pii_settings.hash_pepper
    ):
        salt = pii_settings.hash_salts.get("email") or pii_settings.hash_salt
        email_hash = hash_pii(raw_email, salt, pii_settings.hash_pepper)

    try:
        with Session(engine) as session:
            existing = None
            if pii_settings.mode == "encrypt" and email_hash:
                existing = session.scalar(
                    select(Subscriber).where(Subscriber.pii_hash == email_hash)
                )
            elif pii_settings.mode == "plaintext":
                existing = session.scalar(
                    select(Subscriber).where(Subscriber.email == email_val)
                )

            if existing:
                if not existing.is_active:
                    existing.is_active = True
                    session.commit()
                return True

            subscriber = Subscriber(
                email=email_val,
                name=str(record.get("name", "")).strip()[:150] or None,
                is_active=True,
                pii_hash=email_hash or None,
            )
            session.add(subscriber)
            session.commit()
        return True
    except Exception:
        logger.exception("Failed to save subscriber")
        return False

@router.post("/api/lead")
async def lead(request: Request) -> JSONResponse:
    settings: AppSettings = request.app.state.settings
    max_body_bytes = settings.max_body_bytes


    if max_body_bytes > 0:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > max_body_bytes:
                    return JSONResponse(
                        status_code=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        content={"ok": False, "error": "payload_too_large"},
                    )
            except ValueError:
                pass


    if max_body_bytes > 0:
        chunks: list[bytes] = []
        total_size = 0
        async for chunk in request.stream():
            total_size += len(chunk)
            if total_size > max_body_bytes:
                return JSONResponse(
                    status_code=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    content={"ok": False, "error": "payload_too_large"},
                )
            chunks.append(chunk)
        raw_body = b"".join(chunks)
    else:
        raw_body = await request.body()

    content_type = request.headers.get("content-type", "")
    payload: dict = {}
    ct_lower = content_type.lower().split(";")[0].strip()
    if ct_lower == "application/json":
        try:
            decoded = json.loads(raw_body or b"{}")
            valid, error = _validate_json_payload(decoded, settings)
            if not valid:
                return JSONResponse(
                    status_code=HTTPStatus.BAD_REQUEST,
                    content={"ok": False, "error": error},
                )
            if isinstance(decoded, dict):
                payload = decoded
            else:
                return JSONResponse(
                    status_code=HTTPStatus.BAD_REQUEST,
                    content={"ok": False, "error": "invalid_payload"},
                )
        except json.JSONDecodeError:
            return JSONResponse(
                status_code=HTTPStatus.BAD_REQUEST,
                content={"ok": False, "error": "invalid_json"},
            )
    else:
        try:
            form = await request.form()
        except Exception:
            form = None
        if form:
            payload = dict(form)
        elif raw_body:
            parsed = parse_qs(raw_body.decode(errors="ignore"), keep_blank_values=True)
            payload = {key: value[0] if value else "" for key, value in parsed.items()}

    host = request.headers.get("host", "")
    if not _lead_host_allowed(host, settings):
        return JSONResponse(
            status_code=HTTPStatus.FORBIDDEN,
            content={"ok": False, "error": "forbidden"},
        )

    lead_type = str(payload.get("type", "")).strip().lower() or "unknown"
    is_event = lead_type == "event"
    is_subscribe = lead_type == "subscribe"
    send_email = lead_type in {"quick_quote", "subscribe", "contact"}

    honeypot = (
        str(payload.get("website", "")).strip() or str(payload.get("_hp", "")).strip()
    )
    form_token = str(payload.get("form_token", "")).strip()
    captcha_token = str(payload.get("captcha_token", "")).strip()
    form_started_raw = str(payload.get("form_started", ""))
    form_started_digits = re.sub(r"[^0-9]", "", form_started_raw)
    form_started = int(form_started_digits) if form_started_digits else 0

    now_ms = int(time.time() * 1000)
    elapsed = now_ms - form_started if form_started > 0 else 0
    too_fast = form_started > 0 and 0 <= elapsed < settings.too_fast_ms

    is_spam = False
    spam_reason = ""
    if honeypot:
        is_spam = True
        spam_reason = "honeypot"
    elif not is_event:
        if not form_token:
            is_spam = True
            spam_reason = "no_token"
        elif too_fast:
            is_spam = True
            spam_reason = "too_fast"

    if is_spam:
        return _lead_reject_response(
            settings,
            is_spam=True,
            rate_limited=False,
            reason=spam_reason or "spam",
            spam_reason=spam_reason,
        )

    if not is_event and settings.pii_mode == "reject":
        return _lead_reject_response(
            settings,
            is_spam=False,
            rate_limited=False,
            reason="pii_not_configured",
        )

    data_dir = _lead_storage_dir(settings)
    ip = get_client_ip(request)

    if not ip:
        return _lead_reject_response(
            settings,
            is_spam=False,
            rate_limited=True,
            reason="no_client_ip",
            error="no_client_ip",
        )


    if is_event:
        allowed, error = redis_rate_limit(settings, ip, is_event=True)
        if not allowed:
            return _lead_reject_response(
                settings,
                is_spam=False,
                rate_limited=True,
                reason=error or "rate_limited",
                error=error or "rate_limited",
            )
    else:
        cooldown_ok, cooldown_error = cooldown_allowed(settings, ip, is_event=is_event)
        if not cooldown_ok:
            return _lead_reject_response(
                settings,
                is_spam=False,
                rate_limited=True,
                reason=cooldown_error or "rate_limited",
                error=cooldown_error or "rate_limited",
            )

        allowed, error = redis_rate_limit(settings, ip, is_event=False)
        if not allowed:
            return _lead_reject_response(
                settings,
                is_spam=False,
                rate_limited=True,
                reason=error or "rate_limited",
                error=error or "rate_limited",
            )


    if not is_event:
        captcha_ok, captcha_error = await _verify_mcaptcha(captcha_token, ip, settings)
        if not captcha_ok:
            return _lead_reject_response(
                settings,
                is_spam=False,
                rate_limited=False,
                reason=captcha_error or "captcha_invalid",
                error=captcha_error,
            )

    max_s = settings.max_str_len
    ua = _limit_str(request.headers.get("user-agent", ""), 300)
    ref = _limit_str(request.headers.get("referer", ""), min(500, max_s))
    page = _limit_str(str(payload.get("page", "")), 200)
    href = _limit_str(str(payload.get("href", "")), min(800, max_s * 2))
    host_value = _limit_str(re.sub(r":\d+$", "", host.strip().lower()), 80)

    utm_payload = payload.get("utm")

    record: dict[str, object] = {
        "id": _limit_str(str(payload.get("id", "")), 80),
        "type": lead_type,
        "site": _limit_str(str(payload.get("site", "")), 80),
        "ts": _limit_str(str(payload.get("ts", "")), 80),
        "page": page,
        "href": href,
        "ref": ref,
        "ip": _limit_str(ip, 80),
        "ua": ua,
        "host": host_value,
        "spam": False,
        "spam_reason": "",
        "utm": (
            _sanitize_extra_payload(utm_payload, settings)
            if isinstance(utm_payload, dict)
            else None
        ),
    }

    if is_event:
        record["event"] = _limit_str(str(payload.get("event", "")), 80)
        extra = dict(payload)
        for key in (
            "id",
            "type",
            "site",
            "ts",
            "page",
            "href",
            "ref",
            "ip",
            "ua",
            "host",
            "utm",
            "event",
            "website",
            "form_started",
            "form_token",
            "captcha_token",
        ):
            extra.pop(key, None)
        if extra:
            sanitized_extra = _sanitize_extra_payload(extra, settings)
            if sanitized_extra:
                record["extra"] = sanitized_extra
    else:
        pii_settings = PiiSettings.from_app_settings(settings)
        record["name"] = encrypt_pii(
            _limit_str(str(payload.get("name", "")), min(120, max_s)), pii_settings
        )
        record["phone"] = encrypt_pii(
            _limit_str(str(payload.get("phone", "")), min(80, max_s)), pii_settings
        )
        record["email"] = encrypt_pii(
            _limit_str(str(payload.get("email", "")), min(160, max_s)), pii_settings
        )
        record["message"] = encrypt_pii(
            _limit_str(str(payload.get("message", "")), min(2000, max_s * 4)),
            pii_settings,
        )
        record["direction"] = _limit_str(
            str(payload.get("direction", "")), min(120, max_s)
        )
        pii_hashes = build_pii_hashes(payload, pii_settings)
        if pii_hashes:
            record["pii_hashes"] = pii_hashes


    if _lead_storage_available(settings):
        written = append_ndjson_record(data_dir, "leads", record, settings)
    else:
        written = False


    db_written = False
    db_error = None
    db_lead_id: int | None = None
    try:
        engine = getattr(request.app.state, "db_engine", None)
        if engine and settings.database_url:
            with Session(engine) as session:
                if is_event:
                    event_type = str(record.get("event", "")).strip()
                    if event_type:
                        event_extra: dict[str, object] = {}
                        for key in ("ip", "ua", "host", "ref", "page", "href"):
                            if key in record and record[key]:
                                event_extra[key] = record[key]
                        if "extra" in record and isinstance(record["extra"], dict):
                            event_extra.update(record["extra"])
                        db_event = LeadEvent(
                            lead_id=None,
                            event_type=event_type,
                            description=None,
                            extra_json=event_extra if event_extra else None,
                        )
                        session.add(db_event)
                else:
                    db_lead = Lead(
                        email=record.get("email") or None,
                        phone=record.get("phone") or None,
                        name=record.get("name") or None,
                        status="new",
                        source=str(record.get("site", "")).strip()[:120] or "web",
                        direction=str(record.get("direction", "")).strip()[:120]
                        or None,
                        notes=str(record.get("message", "")).strip()[:2000] or None,
                        extra_json=(
                            record.get("utm")
                            if isinstance(record.get("utm"), dict)
                            else {}
                        ),
                    )
                    session.add(db_lead)
                session.commit()
                db_written = True
                if not is_event:
                    db_lead_id = db_lead.id


            if is_subscribe:
                _save_subscriber(engine, record, settings, original_payload=payload)
    except Exception as exc:
        logger.exception("Failed to write to database: %s", exc)
        db_error = "database_write_failed"

    emailed = False
    email_status = "not_required"
    if send_email:
        if not settings.mail_enabled:
            email_status = "disabled"
        elif not (settings.mail_from or "").strip():
            email_status = "misconfigured"
        else:
            emailed = _lead_send_email(
                payload, record, page, href, ref, settings,
                engine=engine,
                lead_id=db_lead_id,
            )
            email_status = "sent" if emailed else "send_failed"

    if settings.database_url and settings.require_database:
        response_ok = db_written
    else:
        response_ok = written or db_written or emailed

    return JSONResponse(
        status_code=HTTPStatus.OK,
        content={
            "ok": response_ok,


            "stored": written or db_written,
            "ndjson_stored": written,
            "db_stored": db_written,
            "emailed": emailed,
            "manager_notified": emailed,
            "email_status": email_status,
            "spam": False,
            "db_error": db_error if not db_written else None,
        },
    )

@router.post("/api/lead.php")
async def lead_php(request: Request) -> JSONResponse:
    return await lead(request)
