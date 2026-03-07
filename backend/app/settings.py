from __future__ import annotations

import json
import os
from typing import Iterable, Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.sources import (
    DotEnvSettingsSource,
    EnvSettingsSource,
    PydanticBaseSettingsSource,
)

def _split_csv(value: str | None, default: Iterable[str] | None = None) -> list[str]:
    if value is None:
        return list(default or [])
    items = [item.strip() for item in value.split(",")]
    return [item for item in items if item]

def _get_prefixed_env(prefix: str, exclude: set[str] | None = None) -> dict[str, str]:
    values: dict[str, str] = {}
    for key, env_value in os.environ.items():
        if not key.startswith(prefix):
            continue
        suffix = key[len(prefix) :]
        if exclude and suffix in exclude:
            continue
        cleaned = env_value.strip()
        if not cleaned:
            continue
        values[suffix.lower()] = cleaned
    return values

_BOOL_TRUE = {"1", "true", "yes", "on"}
_BOOL_FALSE = {"0", "false", "no", "off"}
_DEFAULT_OUTGOING_ALLOWLIST = ("localhost", "127.0.0.1", "::1")
_LIST_ENV_FIELDS = {
    "allowed_hosts",
    "trusted_proxies",
    "cors_allow_origins",
    "cors_allow_methods",
    "cors_allow_headers",
    "outgoing_http_allowlist",
}

def _build_alias_to_field_map(settings_cls: type[BaseSettings]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for field_name, field_info in settings_cls.model_fields.items():
        if field_info.alias and isinstance(field_info.alias, str):
            mapping[field_info.alias] = field_name
        va = field_info.validation_alias
        if isinstance(va, str):
            mapping[va] = field_name
        elif isinstance(va, AliasChoices):
            for choice in va.choices:
                if isinstance(choice, str):
                    mapping[choice] = field_name
    return mapping

def _normalize_source_keys(
    data: dict[str, object], settings_cls: type[BaseSettings]
) -> dict[str, object]:
    if not data:
        return data
    alias_map = _build_alias_to_field_map(settings_cls)
    return {alias_map.get(k, k): v for k, v in data.items()}

class _RawListEnvSettingsSource(EnvSettingsSource):
    def prepare_field_value(
        self, field_name: str, field: FieldInfo, value: object, value_is_complex: bool
    ) -> object:
        if field_name in _LIST_ENV_FIELDS and isinstance(value, str):
            return value
        return super().prepare_field_value(field_name, field, value, value_is_complex)

    def __call__(self) -> dict[str, object]:
        return _normalize_source_keys(super().__call__(), self.settings_cls)

class _RawListDotEnvSettingsSource(DotEnvSettingsSource):
    def prepare_field_value(
        self, field_name: str, field: FieldInfo, value: object, value_is_complex: bool
    ) -> object:
        if field_name in _LIST_ENV_FIELDS and isinstance(value, str):
            return value
        return super().prepare_field_value(field_name, field, value, value_is_complex)

    def __call__(self) -> dict[str, object]:
        return _normalize_source_keys(super().__call__(), self.settings_cls)

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="",
        extra="ignore",
        env_file=".env",
        env_ignore_empty=True,
        populate_by_name=True,
    )

    app_env: Literal["dev", "stage", "prod"] = Field(
        default="dev", validation_alias="APP_ENV"
    )
    allowed_hosts: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1"],
        validation_alias="ALLOWED_HOSTS",
    )
    trusted_proxies: list[str] = Field(
        default_factory=list, validation_alias="TRUSTED_PROXIES"
    )
    cors_allow_origins: list[str] = Field(
        default_factory=list, validation_alias="CORS_ALLOW_ORIGINS"
    )
    cors_allow_methods: list[str] = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        validation_alias="CORS_ALLOW_METHODS",
    )
    cors_allow_headers: list[str] = Field(
        default_factory=lambda: ["*"], validation_alias="CORS_ALLOW_HEADERS"
    )
    max_body_bytes: int = Field(default=25_000, validation_alias="MAX_BODY_BYTES")
    ndjson_dir: str = Field(
        default="/var/lib/alphater/leads", validation_alias="NDJSON_DIR"
    )
    request_body_limit_bytes: int = Field(
        default=1_048_576, validation_alias="REQUEST_BODY_LIMIT_BYTES"
    )
    max_json_depth: int = Field(default=20, validation_alias="MAX_JSON_DEPTH")
    max_json_keys: int = Field(default=1000, validation_alias="MAX_JSON_KEYS")
    rate_limit_per_minute: int = Field(
        default=60, validation_alias="RATE_LIMIT_PER_MINUTE"
    )
    rate_limit_burst: int = Field(default=10, validation_alias="RATE_LIMIT_BURST")
    event_rate_limit_per_minute: int = Field(
        default=60, validation_alias="EVENT_RATE_LIMIT_PER_MINUTE"
    )
    event_rate_limit_burst: int = Field(
        default=10, validation_alias="EVENT_RATE_LIMIT_BURST"
    )
    rate_limit_cooldown_ms: int = Field(
        default=4000, validation_alias="RATE_LIMIT_COOLDOWN_MS"
    )
    too_fast_ms: int = Field(default=1800, validation_alias="TOO_FAST_MS")
    max_str_len: int = Field(default=500, validation_alias="MAX_STR_LEN")
    retention_days: int = Field(default=90, validation_alias="RETENTION_DAYS")
    admin_path: str = Field(default="/admin", validation_alias="ADMIN_PATH")
    bind_host: str = Field(default="127.0.0.1", validation_alias="BIND_HOST")
    bind_port: int = Field(default=8000, validation_alias="BIND_PORT")
    public_url: str | None = Field(default=None, validation_alias="PUBLIC_URL")
    frontend_static_dir: str | None = Field(
        default=None, validation_alias="FRONTEND_STATIC_DIR"
    )
    database_url: str | None = Field(default=None, validation_alias="DATABASE_URL")
    database_pool_size: int = Field(default=5, validation_alias="DATABASE_POOL_SIZE")
    database_max_overflow: int = Field(
        default=10, validation_alias="DATABASE_MAX_OVERFLOW"
    )
    database_pool_timeout_seconds: int = Field(
        default=30, validation_alias="DATABASE_POOL_TIMEOUT_SECONDS"
    )
    database_pool_recycle_seconds: int = Field(
        default=1800, validation_alias="DATABASE_POOL_RECYCLE_SECONDS"
    )
    database_connect_timeout_seconds: int = Field(
        default=10, validation_alias="DATABASE_CONNECT_TIMEOUT_SECONDS"
    )
    require_database: bool | None = Field(
        default=None, validation_alias="REQUIRE_DATABASE"
    )
    redis_url: str | None = Field(default=None, validation_alias="REDIS_URL")
    require_redis: bool | None = Field(default=None, validation_alias="REQUIRE_REDIS")
    admin_local_only: bool = Field(default=True, validation_alias="ADMIN_LOCAL_ONLY")
    lead_pii_encryption_key: str | None = Field(
        default=None, validation_alias="LEAD_PII_ENCRYPTION_KEY"
    )
    lead_pii_hash_salt: str | None = Field(
        default=None, validation_alias="LEAD_PII_HASH_SALT"
    )
    pii_encryption_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("PII_ENC_KEY", "LEAD_PII_ENCRYPTION_KEY"),
    )
    pii_mode: Literal["encrypt", "plaintext", "reject"] | None = Field(
        default=None, validation_alias="PII_MODE"
    )
    pii_hash_salt: str | None = Field(
        default=None,
        validation_alias=AliasChoices("PII_HASH_SALT", "LEAD_PII_HASH_SALT"),
    )
    pii_hash_pepper: str | None = Field(
        default=None, validation_alias="PII_HASH_PEPPER"
    )
    pii_hash_salts: dict[str, str] = Field(default_factory=dict)


    mail_enabled: bool = Field(default=False, validation_alias="MAIL_ENABLED")
    mail_to: str | None = Field(default=None, validation_alias="MAIL_TO")
    mail_from: str | None = Field(default=None, validation_alias="MAIL_FROM")
    smtp_host: str = Field(default="localhost", validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=25, validation_alias="SMTP_PORT")
    allow_cf_connecting_ip: bool = Field(
        default=False, validation_alias="ALLOW_CF_CONNECTING_IP"
    )
    mcaptcha_verify_url: str | None = Field(
        default=None, validation_alias="MCAPTCHA_VERIFY_URL"
    )
    mcaptcha_secret: str | None = Field(
        default=None, validation_alias="MCAPTCHA_SECRET"
    )
    mcaptcha_timeout_seconds: int = Field(
        default=5, validation_alias="MCAPTCHA_TIMEOUT_SECONDS"
    )
    outgoing_http_allowlist: list[str] = Field(
        default_factory=lambda: list(_DEFAULT_OUTGOING_ALLOWLIST),
        validation_alias="OUTGOING_HTTP_ALLOWLIST",
    )

    pii_fernet_salt: str | None = Field(
        default=None, validation_alias="PII_FERNET_SALT"
    )

    session_hmac_secret: str | None = Field(
        default=None, validation_alias="SESSION_HMAC_SECRET"
    )

    ndjson_retention_days: int = Field(
        default=30, validation_alias="NDJSON_RETENTION_DAYS"
    )
    ndjson_rotate_bytes: int = Field(default=0, validation_alias="NDJSON_ROTATE_BYTES")
    lead_reject_status_code: int = Field(
        default=200, validation_alias="LEAD_REJECT_STATUS_CODE"
    )
    lead_reject_ok: bool = Field(default=False, validation_alias="LEAD_REJECT_OK")

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "prod"

    @field_validator("app_env", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: object) -> str:
        if value is None:
            return "dev"
        normalized = str(value).strip().lower()
        if normalized in {"dev", "development"}:
            return "dev"
        if normalized in {"stage", "staging"}:
            return "stage"
        if normalized in {"prod", "production"}:
            return "prod"
        raise ValueError("APP_ENV must be one of dev, stage, prod")

    @field_validator(
        "allowed_hosts",
        "trusted_proxies",
        "cors_allow_origins",
        "cors_allow_methods",
        "cors_allow_headers",
        "outgoing_http_allowlist",
        mode="before",
    )
    @classmethod
    def _parse_list_fields(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return []
            if cleaned[0] in {"[", "{"}:
                try:
                    parsed = json.loads(cleaned)
                except json.JSONDecodeError:
                    parsed = None
                if isinstance(parsed, list):
                    items = [str(item).strip() for item in parsed if str(item).strip()]
                    return items
                if isinstance(parsed, str):
                    cleaned = parsed.strip()
                if cleaned.startswith("[") and cleaned.endswith("]"):
                    cleaned = cleaned[1:-1]
            return _split_csv(cleaned, [])
        if isinstance(value, Iterable):
            items = [str(item).strip() for item in value if str(item).strip()]
            return items
        raise ValueError("Expected a JSON array or comma-separated list")

    @field_validator(
        "max_body_bytes",
        "request_body_limit_bytes",
        "max_json_depth",
        "max_json_keys",
        "rate_limit_per_minute",
        "rate_limit_burst",
        "event_rate_limit_per_minute",
        "event_rate_limit_burst",
        "rate_limit_cooldown_ms",
        "too_fast_ms",
        "max_str_len",
        "retention_days",
        "bind_port",
        "database_pool_size",
        "database_max_overflow",
        "database_pool_timeout_seconds",
        "database_pool_recycle_seconds",
        "database_connect_timeout_seconds",
        "mcaptcha_timeout_seconds",
        "ndjson_retention_days",
        "ndjson_rotate_bytes",
        "lead_reject_status_code",
        "smtp_port",
        mode="before",
    )
    @classmethod
    def _parse_int_fields(cls, value: object) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("Invalid integer value")
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Invalid integer value")
            return int(cleaned)
        raise ValueError("Invalid integer value")

    @field_validator(
        "admin_local_only",
        "allow_cf_connecting_ip",
        "lead_reject_ok",
        "mail_enabled",
        "require_database",
        "require_redis",
        mode="before",
    )
    @classmethod
    def _parse_bool_fields(cls, value: object) -> bool | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in {0, 1}:
            return bool(value)
        if isinstance(value, str):
            cleaned = value.strip().lower()
            if cleaned in _BOOL_TRUE:
                return True
            if cleaned in _BOOL_FALSE:
                return False
        raise ValueError("Invalid boolean value")

    @field_validator("pii_hash_salts", mode="before")
    @classmethod
    def _parse_pii_hash_salts(cls, value: object) -> dict[str, str]:
        if isinstance(value, dict) and value:
            return value
        return _get_prefixed_env("PII_HASH_", {"SALT"})

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            _RawListEnvSettingsSource(settings_cls),
            _RawListDotEnvSettingsSource(settings_cls),
            file_secret_settings,
        )

    @classmethod
    def from_env(cls) -> "AppSettings":
        return cls()

    @staticmethod
    def _is_allowed_outgoing_host(host: str, allowed_hosts: Iterable[str]) -> bool:
        host_lower = host.lower()
        for allowed in allowed_hosts:
            allowed_lower = allowed.lower()
            if host_lower == allowed_lower:
                return True
            if host_lower.endswith(f".{allowed_lower}"):
                return True
        return False

    @model_validator(mode="after")
    def _validate_prod_secrets(self) -> "AppSettings":
        if self.require_database is None:
            self.require_database = self.app_env == "prod"
        if self.require_redis is None:
            self.require_redis = self.app_env in {"stage", "prod"}
        if self.pii_mode is None:
            self.pii_mode = "encrypt" if self.app_env == "prod" else "plaintext"
        if self.pii_mode == "encrypt" and not self.pii_encryption_key:
            raise ValueError("PII_ENC_KEY is required when PII_MODE=encrypt")
        if self.app_env == "prod":
            missing: list[str] = []
            if self.pii_mode == "plaintext":
                raise ValueError("PII_MODE=plaintext is not allowed in prod")
            if self.pii_mode != "reject":
                if self.pii_mode == "encrypt" and not self.pii_encryption_key:
                    missing.append("PII_ENC_KEY")
                if not (self.pii_hash_salt or self.pii_hash_salts):
                    missing.append("PII_HASH_SALT")
                if not self.pii_hash_pepper:
                    missing.append("PII_HASH_PEPPER")
            if self.mail_enabled:
                if not (self.mail_from or "").strip():
                    missing.append("MAIL_FROM")
                if not (self.mail_to or "").strip():
                    missing.append("MAIL_TO")
                smtp_host = (self.smtp_host or "").strip().lower()
                if smtp_host not in {"localhost", "127.0.0.1", "::1"}:
                    raise ValueError("SMTP_HOST must be local-only in prod")
            if not self.session_hmac_secret:
                missing.append("SESSION_HMAC_SECRET")
            if not (self.mcaptcha_verify_url or "").strip():
                missing.append("MCAPTCHA_VERIFY_URL")
            if not (self.mcaptcha_secret or "").strip():
                missing.append("MCAPTCHA_SECRET")
            if missing:
                raise ValueError(
                    "Missing required secrets for prod: " + ", ".join(missing)
                )
        if self.mcaptcha_verify_url:
            parsed = urlsplit(self.mcaptcha_verify_url)
            host = parsed.hostname
            if not host:
                raise ValueError("MCAPTCHA_VERIFY_URL must include a hostname.")
            if not self._is_allowed_outgoing_host(host, self.outgoing_http_allowlist):
                raise ValueError(
                    "MCAPTCHA_VERIFY_URL host must be in OUTGOING_HTTP_ALLOWLIST."
                )
            if self.app_env == "prod" and not self._is_allowed_outgoing_host(
                host, _DEFAULT_OUTGOING_ALLOWLIST
            ):
                raise ValueError("MCAPTCHA_VERIFY_URL must be self-hosted in prod.")
        return self

app_settings = AppSettings()
