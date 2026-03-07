from __future__ import annotations

from dataclasses import dataclass, field
import base64
import hashlib
import logging
import re
from typing import Callable, Literal, Mapping, TYPE_CHECKING

from cryptography.fernet import Fernet

if TYPE_CHECKING:
    from app.settings import AppSettings

logger = logging.getLogger(__name__)

PiiNormalizer = Callable[[str], str]

def normalize_text(value: str) -> str:
    return value.strip()

def normalize_email(value: str) -> str:
    return value.strip().lower()

def normalize_phone(value: str) -> str:
    return re.sub(r"\D+", "", value)

DEFAULT_PII_NORMALIZERS: Mapping[str, PiiNormalizer] = {
    "name": normalize_text,
    "email": normalize_email,
    "phone": normalize_phone,
}

_DEFAULT_FERNET_SALT = "alpha-term-pii-fernet-v1"

@dataclass(frozen=True)
class PiiSettings:
    encryption_key: str | None = None
    mode: Literal["encrypt", "plaintext", "reject"] = "encrypt"
    hash_salt: str | None = None
    hash_pepper: str | None = None
    hash_salts: dict[str, str] = field(default_factory=dict)
    fernet_salt: str | None = None

    @classmethod
    def from_app_settings(cls, settings: "AppSettings") -> "PiiSettings":
        return cls(
            encryption_key=settings.pii_encryption_key,
            mode=settings.pii_mode or "encrypt",
            hash_salt=settings.pii_hash_salt,
            hash_pepper=settings.pii_hash_pepper,
            hash_salts=dict(settings.pii_hash_salts),
            fernet_salt=getattr(settings, "pii_fernet_salt", None),
        )

def _get_fernet(settings: PiiSettings) -> Fernet | None:
    raw_key = settings.encryption_key
    if not raw_key:
        return None


    salt_str = settings.fernet_salt or _DEFAULT_FERNET_SALT
    if salt_str == _DEFAULT_FERNET_SALT:
        logger.warning(
            "PII_FERNET_SALT is not set; using default value. "
            "Set PII_FERNET_SALT in environment for production."
        )
    key = hashlib.pbkdf2_hmac(
        "sha256",
        raw_key.encode("utf-8"),
        salt_str.encode("utf-8"),
        iterations=100_000,
    )
    return Fernet(base64.urlsafe_b64encode(key))

def encrypt_pii(value: str, settings: PiiSettings) -> str:
    normalized = normalize_text(value)
    if not normalized:
        return ""
    if settings.mode == "plaintext":
        return normalized
    if settings.mode == "reject":
        return ""
    fernet = _get_fernet(settings)
    if fernet is None:
        raise ValueError("PII_ENC_KEY is not set for encryption mode.")
    return fernet.encrypt(normalized.encode("utf-8")).decode("utf-8")

def hash_pii(value: str, salt: str, pepper: str) -> str:

    import hmac

    key = f"{salt}:{pepper}".encode("utf-8")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()

def build_pii_hashes(
    payload: Mapping[str, object],
    settings: PiiSettings,
    normalizers: Mapping[str, PiiNormalizer] = DEFAULT_PII_NORMALIZERS,
) -> dict[str, str]:
    if not settings.hash_salt and not settings.hash_salts:
        if any(payload.get(field) for field in normalizers):
            logger.warning("PII_HASH_SALT is not set; skipping PII hashes.")
        return {}
    if not settings.hash_pepper:
        if any(payload.get(field) for field in normalizers):
            logger.warning("PII_HASH_PEPPER is not set; skipping PII hashes.")
        return {}

    hashes: dict[str, str] = {}
    for field_name, normalizer in normalizers.items():
        raw = normalizer(str(payload.get(field_name, "")))
        if not raw:
            continue
        salt = settings.hash_salts.get(field_name) or settings.hash_salt
        if not salt:
            continue
        hashes[field_name] = hash_pii(raw, salt, settings.hash_pepper)
    return hashes
