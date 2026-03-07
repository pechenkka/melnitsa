from email.message import EmailMessage
from typing import Literal

from pytest import MonkeyPatch

import app.api.routers.leads as lead_mod
from app.settings import AppSettings

class DummySMTP:
    instances: list["DummySMTP"] = []

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self.sent_messages: list[EmailMessage] = []
        DummySMTP.instances.append(self)

    def __enter__(self) -> "DummySMTP":
        return self

    def __exit__(self, exc_type, exc, tb) -> Literal[False]:
        return False

    def send_message(self, message: EmailMessage) -> None:
        self.sent_messages.append(message)

class FailingSMTP:
    def __init__(self, host: str, port: int) -> None:
        raise AssertionError("SMTP should not be initialized")

def test_lead_send_email_skips_when_disabled(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr(lead_mod.smtplib, "SMTP", FailingSMTP)
    settings = AppSettings(app_env="dev", mail_enabled=False)
    result = lead_mod._lead_send_email(
        payload={},
        record={"type": "contact"},
        page="",
        href="",
        ref="",
        settings=settings,
    )
    assert result is False

def test_lead_send_email_skips_when_missing_addresses(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr(lead_mod.smtplib, "SMTP", FailingSMTP)
    settings = AppSettings(
        app_env="dev", mail_enabled=True, mail_from=None, mail_to=None
    )
    result = lead_mod._lead_send_email(
        payload={},
        record={"type": "contact"},
        page="",
        href="",
        ref="",
        settings=settings,
    )
    assert result is False

def test_lead_send_email_uses_settings(monkeypatch: MonkeyPatch) -> None:
    DummySMTP.instances.clear()
    monkeypatch.setattr(lead_mod.smtplib, "SMTP", DummySMTP)
    settings = AppSettings(
        app_env="dev",
        mail_enabled=True,
        mail_from="from@example.com",
        mail_to="to@example.com",
        smtp_host="smtp.example.com",
        smtp_port=2525,
    )
    result = lead_mod._lead_send_email(
        payload={"name": "Test"},
        record={"type": "contact"},
        page="page",
        href="href",
        ref="ref",
        settings=settings,
    )
    assert result is True
    assert len(DummySMTP.instances) == 1
    instance = DummySMTP.instances[0]
    assert instance.host == "smtp.example.com"
    assert instance.port == 2525
    assert instance.sent_messages
    message = instance.sent_messages[0]
    assert message["To"] == "to@example.com"
    assert message["From"] == "from@example.com"
    assert message["Reply-To"] == "from@example.com"
