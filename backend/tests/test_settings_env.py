import os

import pytest
from pydantic import ValidationError

import app.settings as settings

def _restore_env(values: dict[str, str | None]) -> None:
    for key, value in values.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value

def test_settings_from_env_reads_limits_and_paths() -> None:
    previous = {
        "MAX_BODY_BYTES": os.environ.get("MAX_BODY_BYTES"),
        "NDJSON_DIR": os.environ.get("NDJSON_DIR"),
        "ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS"),
    }
    os.environ["MAX_BODY_BYTES"] = "12345"
    os.environ["NDJSON_DIR"] = "/tmp/lead-storage"
    os.environ["ALLOWED_HOSTS"] = "example.com,api.example.com"
    try:
        result = settings.AppSettings()
        assert result.max_body_bytes == 12345
        assert result.ndjson_dir == "/tmp/lead-storage"
        assert result.allowed_hosts == ["example.com", "api.example.com"]
    finally:
        _restore_env(previous)

def test_settings_parses_allowed_hosts_json_array() -> None:
    previous = {"ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS")}
    os.environ["ALLOWED_HOSTS"] = '["example.com","api.example.com"]'
    try:
        result = settings.AppSettings()
        assert result.allowed_hosts == ["example.com", "api.example.com"]
    finally:
        _restore_env(previous)

def test_settings_parses_allowed_hosts_bracketed_csv() -> None:
    previous = {"ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS")}
    os.environ["ALLOWED_HOSTS"] = "[example.com,api.example.com]"
    try:
        result = settings.AppSettings()
        assert result.allowed_hosts == ["example.com", "api.example.com"]
    finally:
        _restore_env(previous)

def test_settings_parses_trusted_proxies_csv() -> None:
    previous = {"TRUSTED_PROXIES": os.environ.get("TRUSTED_PROXIES")}
    os.environ["TRUSTED_PROXIES"] = "127.0.0.1,::1"
    try:
        result = settings.AppSettings()
        assert result.trusted_proxies == ["127.0.0.1", "::1"]
    finally:
        _restore_env(previous)

def test_settings_empty_outgoing_allowlist_is_list() -> None:
    previous = {"OUTGOING_HTTP_ALLOWLIST": os.environ.get("OUTGOING_HTTP_ALLOWLIST")}
    os.environ["OUTGOING_HTTP_ALLOWLIST"] = ""
    try:
        result = settings.AppSettings()
        assert isinstance(result.outgoing_http_allowlist, list)
    finally:
        _restore_env(previous)

def test_settings_invalid_int_raises_validation_error() -> None:
    previous = {"MAX_BODY_BYTES": os.environ.get("MAX_BODY_BYTES")}
    os.environ["MAX_BODY_BYTES"] = "not-a-number"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_settings_invalid_bool_raises_validation_error() -> None:
    previous = {"ALLOW_CF_CONNECTING_IP": os.environ.get("ALLOW_CF_CONNECTING_IP")}
    os.environ["ALLOW_CF_CONNECTING_IP"] = "maybe"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_prod_missing_pii_secrets_raises_validation_error() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ.pop("PII_ENC_KEY", None)
    os.environ.pop("PII_HASH_SALT", None)
    os.environ.pop("PII_HASH_PEPPER", None)
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_pii_mode_encrypt_requires_key() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "PII_MODE": os.environ.get("PII_MODE"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
    }
    os.environ["APP_ENV"] = "dev"
    os.environ["PII_MODE"] = "encrypt"
    os.environ.pop("PII_ENC_KEY", None)
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_pii_mode_defaults_to_encrypt_in_prod() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "PII_MODE": os.environ.get("PII_MODE"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ.pop("PII_MODE", None)
    os.environ["PII_ENC_KEY"] = "enc"
    os.environ["PII_HASH_SALT"] = "salt"
    os.environ["PII_HASH_PEPPER"] = "pepper"
    os.environ["SESSION_HMAC_SECRET"] = "session-secret"
    os.environ["MCAPTCHA_VERIFY_URL"] = "http://localhost/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    try:
        result = settings.AppSettings()
        assert result.pii_mode == "encrypt"
    finally:
        _restore_env(previous)

def test_mcaptcha_verify_url_requires_allowlist() -> None:
    previous = {
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
        "OUTGOING_HTTP_ALLOWLIST": os.environ.get("OUTGOING_HTTP_ALLOWLIST"),
    }
    os.environ["MCAPTCHA_VERIFY_URL"] = "https://captcha.example.com/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    os.environ["OUTGOING_HTTP_ALLOWLIST"] = "localhost"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_mcaptcha_verify_url_self_hosted_in_prod() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
        "OUTGOING_HTTP_ALLOWLIST": os.environ.get("OUTGOING_HTTP_ALLOWLIST"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ["PII_ENC_KEY"] = "enc"
    os.environ["PII_HASH_SALT"] = "salt"
    os.environ["PII_HASH_PEPPER"] = "pepper"
    os.environ["MCAPTCHA_VERIFY_URL"] = "https://captcha.example.com/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    os.environ["OUTGOING_HTTP_ALLOWLIST"] = "captcha.example.com"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_mcaptcha_verify_url_self_hosted_localhost_in_prod() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ["PII_ENC_KEY"] = "enc"
    os.environ["PII_HASH_SALT"] = "salt"
    os.environ["PII_HASH_PEPPER"] = "pepper"
    os.environ["MCAPTCHA_VERIFY_URL"] = "http://localhost/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    os.environ["SESSION_HMAC_SECRET"] = "session-secret"
    try:
        result = settings.AppSettings()
        assert result.mcaptcha_verify_url == "http://localhost/verify"
    finally:
        _restore_env(previous)

def test_prod_mail_enabled_requires_addresses() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "MAIL_ENABLED": os.environ.get("MAIL_ENABLED"),
        "MAIL_FROM": os.environ.get("MAIL_FROM"),
        "MAIL_TO": os.environ.get("MAIL_TO"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ["MAIL_ENABLED"] = "true"
    os.environ.pop("MAIL_FROM", None)
    os.environ.pop("MAIL_TO", None)
    os.environ["PII_ENC_KEY"] = "enc"
    os.environ["PII_HASH_SALT"] = "salt"
    os.environ["PII_HASH_PEPPER"] = "pepper"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_prod_mail_enabled_accepts_addresses() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "MAIL_ENABLED": os.environ.get("MAIL_ENABLED"),
        "MAIL_FROM": os.environ.get("MAIL_FROM"),
        "MAIL_TO": os.environ.get("MAIL_TO"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ["MAIL_ENABLED"] = "true"
    os.environ["MAIL_FROM"] = "from@example.com"
    os.environ["MAIL_TO"] = "to@example.com"
    os.environ["PII_ENC_KEY"] = "enc"
    os.environ["PII_HASH_SALT"] = "salt"
    os.environ["PII_HASH_PEPPER"] = "pepper"
    os.environ["SESSION_HMAC_SECRET"] = "session-secret"
    os.environ["MCAPTCHA_VERIFY_URL"] = "http://localhost/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    try:
        result = settings.AppSettings()
        assert result.mail_from == "from@example.com"
        assert result.mail_to == "to@example.com"
    finally:
        _restore_env(previous)

def test_prod_plaintext_pii_mode_is_rejected() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "PII_MODE": os.environ.get("PII_MODE"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ["PII_MODE"] = "plaintext"
    os.environ["SESSION_HMAC_SECRET"] = "session-secret"
    os.environ["MCAPTCHA_VERIFY_URL"] = "http://localhost/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_prod_mail_enabled_requires_local_smtp_host() -> None:
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "MAIL_ENABLED": os.environ.get("MAIL_ENABLED"),
        "MAIL_FROM": os.environ.get("MAIL_FROM"),
        "MAIL_TO": os.environ.get("MAIL_TO"),
        "SMTP_HOST": os.environ.get("SMTP_HOST"),
        "PII_ENC_KEY": os.environ.get("PII_ENC_KEY"),
        "PII_HASH_SALT": os.environ.get("PII_HASH_SALT"),
        "PII_HASH_PEPPER": os.environ.get("PII_HASH_PEPPER"),
        "SESSION_HMAC_SECRET": os.environ.get("SESSION_HMAC_SECRET"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
    }
    os.environ["APP_ENV"] = "prod"
    os.environ["MAIL_ENABLED"] = "true"
    os.environ["MAIL_FROM"] = "from@example.com"
    os.environ["MAIL_TO"] = "to@example.com"
    os.environ["SMTP_HOST"] = "smtp.example.com"
    os.environ["PII_ENC_KEY"] = "enc"
    os.environ["PII_HASH_SALT"] = "salt"
    os.environ["PII_HASH_PEPPER"] = "pepper"
    os.environ["SESSION_HMAC_SECRET"] = "session-secret"
    os.environ["MCAPTCHA_VERIFY_URL"] = "http://localhost/verify"
    os.environ["MCAPTCHA_SECRET"] = "secret"
    try:
        with pytest.raises(ValidationError):
            settings.AppSettings()
    finally:
        _restore_env(previous)

def test_default_max_body_bytes_is_25000() -> None:
    assert settings.AppSettings().max_body_bytes == 25000
