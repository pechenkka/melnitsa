from __future__ import annotations

import logging
import re
from typing import Any

REDACTED = "[REDACTED]"
BODY_REDACTED = "[BODY REDACTED]"

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\w)"
)
KEY_VALUE_RE = re.compile(
    r"(?i)\b(api[_-]?key|token|secret|password|access[_-]?key|private[_-]?key)\b\s*[:=]\s*([^\s,;]+)"
)

BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-_=.+/]{10,}")
BASIC_AUTH_RE = re.compile(r"(?i)\bBasic\s+[A-Za-z0-9+/=]{8,}")
URL_CRED_RE = re.compile(r"://[^@\s]+@")

STANDARD_RECORD_ATTRS = {
    "args",
    "asctime",
    "created",
    "exc_info",
    "exc_text",
    "filename",
    "funcName",
    "levelname",
    "levelno",
    "lineno",
    "module",
    "msecs",
    "message",
    "msg",
    "name",
    "pathname",
    "process",
    "processName",
    "relativeCreated",
    "stack_info",
    "thread",
    "threadName",
}

def _redact_text(text: str) -> str:
    text = EMAIL_RE.sub(REDACTED, text)
    text = PHONE_RE.sub(REDACTED, text)
    text = BEARER_RE.sub(f"Bearer {REDACTED}", text)
    text = BASIC_AUTH_RE.sub(f"Basic {REDACTED}", text)
    text = URL_CRED_RE.sub(f"://{REDACTED}@", text)

    def _mask(match: re.Match[str]) -> str:
        return f"{match.group(1)}={REDACTED}"

    return KEY_VALUE_RE.sub(_mask, text)

def _scrub_value(key: str, value: Any) -> Any:
    if "body" in key.lower():
        return BODY_REDACTED
    if isinstance(value, str):
        return _redact_text(value)
    if isinstance(value, dict):
        return {k: _scrub_value(k, v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub_value(key, item) for item in value]
    return value

class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = _redact_text(message)
        record.args = ()
        for key, value in list(record.__dict__.items()):
            if key in STANDARD_RECORD_ATTRS:
                continue
            record.__dict__[key] = _scrub_value(key, value)
        return True
