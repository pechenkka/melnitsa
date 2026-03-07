from __future__ import annotations

import logging
from dataclasses import dataclass

import pyotp

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class TotpConfig:
    interval: int = 30
    digits: int = 6
    issuer: str = "Alpha Term"
    valid_window: int = 1

DEFAULT_TOTP_CONFIG = TotpConfig()

_used_totp_codes: dict[str, float] = {}
_TOTP_CODE_TTL = 90

def _cleanup_used_codes() -> None:
    import time

    now = time.time()
    expired = [k for k, ts in _used_totp_codes.items() if now - ts > _TOTP_CODE_TTL]
    for k in expired:
        _used_totp_codes.pop(k, None)

def generate_totp_secret() -> str:
    return pyotp.random_base32()

def build_totp_uri(
    name: str,
    secret: str,
    config: TotpConfig = DEFAULT_TOTP_CONFIG,
) -> str:
    totp = pyotp.TOTP(secret, interval=config.interval, digits=config.digits)
    return totp.provisioning_uri(name=name, issuer_name=config.issuer)

def verify_totp_token(
    secret: str,
    token: str,
    config: TotpConfig = DEFAULT_TOTP_CONFIG,
) -> bool:
    if not token:
        return False
    totp = pyotp.TOTP(secret, interval=config.interval, digits=config.digits)
    normalized = token.strip().replace(" ", "")
    if not totp.verify(normalized, valid_window=config.valid_window):
        return False


    import hashlib
    import time

    _cleanup_used_codes()
    key = f"{hashlib.sha256(secret.encode()).hexdigest()[:16]}:{normalized}"
    if key in _used_totp_codes:
        logger.warning("TOTP code replay detected")
        return False
    _used_totp_codes[key] = time.time()
    return True
