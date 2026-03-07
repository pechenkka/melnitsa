from __future__ import annotations

import html
import logging
import re
import secrets
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.audit import AuditLog
from app.db.models.leads import Subscriber
from app.db.session import get_db
from app.security.pii import PiiSettings, encrypt_pii, hash_pii
from app.security.real_ip import get_client_ip
from app.settings import AppSettings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["subscriptions"])

SessionDep = Annotated[Session, Depends(get_db)]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

                                                                             
                                                       
                                                                             

_HTML_CONFIRMED = """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>Подписка подтверждена</title></head>
<body>
  <h1>Подписка подтверждена</h1>
  <p>Вы успешно подтвердили подписку на рассылку. Спасибо!</p>
</body>
</html>
"""

_HTML_ALREADY_CONFIRMED = """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>Подписка уже активна</title></head>
<body>
  <h1>Подписка уже активна</h1>
  <p>Ваша подписка уже была подтверждена ранее.</p>
</body>
</html>
"""

_HTML_UNSUBSCRIBED = """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>Вы отписаны</title></head>
<body>
  <h1>Вы отписаны</h1>
  <p>Вы успешно отписались от рассылки.</p>
</body>
</html>
"""

_HTML_ALREADY_UNSUBSCRIBED = """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>Вы уже отписаны</title></head>
<body>
  <h1>Вы уже отписаны</h1>
  <p>Вы уже были отписаны от рассылки ранее.</p>
</body>
</html>
"""

_HTML_NOT_FOUND = """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>Ссылка недействительна</title></head>
<body>
  <h1>Ссылка недействительна</h1>
  <p>Ссылка устарела или недействительна.</p>
</body>
</html>
"""


                                                                             
                
                                                                             


class SubscribeRequest(BaseModel):
    email: str
    name: str | None = None
    topics: list[str] | None = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if len(v) > 160 or not _EMAIL_RE.match(v):
            raise ValueError("Invalid email address")
        return v

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v[:150] if v else None

    @field_validator("topics")
    @classmethod
    def _validate_topics(cls, v: list[str] | None) -> list[str] | None:
        if not v:
            return None
        cleaned = [t.strip()[:50] for t in v if isinstance(t, str) and t.strip()]
        return cleaned or None


                                                                             
                  
                                                                             


def _send_confirmation_email(
    raw_email: str,
    opt_in_token: str,
    settings: AppSettings,
) -> bool:
    """Send double opt-in confirmation email via localhost SMTP."""
    if not settings.mail_enabled:
        logger.warning("Mail disabled; confirmation email not sent to %s", raw_email)
        return False

    from_address = (settings.mail_from or "").strip()
    if not from_address:
        logger.warning("MAIL_FROM not configured; skipping confirmation email")
        return False

    public_url = (settings.public_url or "").rstrip("/")
    confirm_url = f"{public_url}/api/confirm/{opt_in_token}"
    confirm_url_safe = html.escape(confirm_url)

    msg = MIMEMultipart("alternative")
    msg["From"] = from_address
    msg["To"] = raw_email
    msg["Subject"] = "Подтвердите подписку на рассылку"

    text_body = (
        "Вы запросили подписку на нашу рассылку.\n\n"
        f"Для подтверждения перейдите по ссылке:\n{confirm_url}\n\n"
        "Если вы не запрашивали подписку — просто проигнорируйте это письмо."
    )
    html_body = (
        "<p>Вы запросили подписку на нашу рассылку.</p>"
        "<p>Для подтверждения перейдите по ссылке:<br>"
        f'<a href="{confirm_url_safe}">{confirm_url_safe}</a></p>'
        "<p>Если вы не запрашивали подписку — просто проигнорируйте это письмо.</p>"
    )

    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
            try:
                smtp.starttls()
            except smtplib.SMTPNotSupportedError:
                                                                                
                pass
            smtp.send_message(msg)
        logger.info("Confirmation email sent to %s", raw_email)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        logger.error("Failed to send confirmation email to %s: %s", raw_email, exc)
        return False


def _write_audit(
    session: Session,
    action: str,
    entity_id: str | None,
    description: str,
    ip_address: str | None,
) -> None:
    """Write a manual audit log entry for public (non-admin) subscriber actions."""
    session.add(
        AuditLog(
            admin_id=None,
            action=action,
            entity="subscribers",
            entity_id=entity_id,
            description=description,
            ip_address=(ip_address or "")[:64] or None,
        )
    )


                                                                             
           
                                                                             


@router.post("/api/subscribe")
def subscribe(
    body: SubscribeRequest,
    request: Request,
    session: SessionDep,
) -> JSONResponse:
    """Public subscription — creates unconfirmed subscriber and sends opt-in email.

    Idempotent:
    - Already confirmed + active → silent 200 (no email, no enumeration leak).
    - Unconfirmed or previously unsubscribed → regenerate tokens, resend email.
    """
    settings: AppSettings = request.app.state.settings

    if settings.pii_mode == "reject":
        return JSONResponse(
            status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
            content={"ok": False, "error": "subscriptions_not_available"},
        )

    raw_email = body.email                                         
    pii = PiiSettings.from_app_settings(settings)

                                                            
    email_hash: str | None = None
    if pii.mode == "encrypt" and pii.hash_salt and pii.hash_pepper:
        salt = pii.hash_salts.get("email") or pii.hash_salt
        email_hash = hash_pii(raw_email, salt, pii.hash_pepper)

                           
    existing: Subscriber | None
    if pii.mode == "encrypt" and email_hash:
        existing = session.scalar(
            select(Subscriber).where(Subscriber.pii_hash == email_hash)
        )
    else:
        existing = session.scalar(
            select(Subscriber).where(Subscriber.email == raw_email)
        )

    if existing is not None:
        if existing.opt_in_confirmed and existing.unsubscribed_at is None:
                                                                                 
            return JSONResponse(content={"ok": True})

                                                                            
        existing.opt_in_token = secrets.token_urlsafe(32)
        existing.unsubscribe_token = secrets.token_urlsafe(32)
        existing.is_active = True
        existing.unsubscribed_at = None
        existing.opt_in_confirmed = False
        existing.opt_in_confirmed_at = None
        if body.topics is not None:
            existing.subscription_topics = body.topics
        session.commit()
        _send_confirmation_email(raw_email, existing.opt_in_token, settings)
        return JSONResponse(content={"ok": True})

                     
    stored_email = encrypt_pii(raw_email, pii)
    opt_in_token = secrets.token_urlsafe(32)
    unsubscribe_token = secrets.token_urlsafe(32)

    subscriber = Subscriber(
        email=stored_email,
        name=body.name,
        pii_hash=email_hash,
        is_active=True,
        opt_in_confirmed=False,
        opt_in_token=opt_in_token,
        unsubscribe_token=unsubscribe_token,
        subscription_topics=body.topics,
    )
    session.add(subscriber)
    session.commit()
    session.refresh(subscriber)

    _send_confirmation_email(raw_email, opt_in_token, settings)
    return JSONResponse(content={"ok": True})


@router.get("/api/confirm/{opt_in_token}", response_class=HTMLResponse)
def confirm_subscription(
    opt_in_token: str,
    request: Request,
    session: SessionDep,
) -> HTMLResponse:
    """Confirm email subscription via double opt-in link.

    Sets opt_in_confirmed=True and opt_in_confirmed_at, writes audit log entry.
    Idempotent: returns success page if already confirmed.
    """
    subscriber = session.scalar(
        select(Subscriber).where(Subscriber.opt_in_token == opt_in_token)
    )
    if subscriber is None:
        return HTMLResponse(content=_HTML_NOT_FOUND, status_code=HTTPStatus.NOT_FOUND)

    if subscriber.opt_in_confirmed:
        return HTMLResponse(content=_HTML_ALREADY_CONFIRMED)

    subscriber.opt_in_confirmed = True
    subscriber.opt_in_confirmed_at = datetime.utcnow()
    subscriber.is_active = True

    _write_audit(
        session,
        action="subscribe_confirmed",
        entity_id=str(subscriber.id),
        description=f"Double opt-in confirmed for subscriber {subscriber.id}",
        ip_address=get_client_ip(request),
    )
    session.commit()

    return HTMLResponse(content=_HTML_CONFIRMED)


@router.get("/api/unsubscribe/{unsubscribe_token}", response_class=HTMLResponse)
def unsubscribe(
    unsubscribe_token: str,
    request: Request,
    session: SessionDep,
) -> HTMLResponse:
    """Unsubscribe via one-click token link.

    Sets is_active=False and unsubscribed_at, writes audit log entry.
    Idempotent: returns success page if already unsubscribed.
    """
    subscriber = session.scalar(
        select(Subscriber).where(Subscriber.unsubscribe_token == unsubscribe_token)
    )
    if subscriber is None:
        return HTMLResponse(content=_HTML_NOT_FOUND, status_code=HTTPStatus.NOT_FOUND)

    if subscriber.unsubscribed_at is not None:
        return HTMLResponse(content=_HTML_ALREADY_UNSUBSCRIBED)

    subscriber.is_active = False
    subscriber.unsubscribed_at = datetime.utcnow()

    _write_audit(
        session,
        action="unsubscribed",
        entity_id=str(subscriber.id),
        description=f"Subscriber {subscriber.id} unsubscribed via token link",
        ip_address=get_client_ip(request),
    )
    session.commit()

    return HTMLResponse(content=_HTML_UNSUBSCRIBED)
