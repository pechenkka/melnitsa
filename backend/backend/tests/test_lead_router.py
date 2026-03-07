from pathlib import Path

from app.api.routers.leads import (
    _clean_header_value,
    _limit_str,
    _validate_json_payload,
    _sanitize_extra_payload,
    _lead_host_allowed,
    _lead_storage_available,
)
from app.settings import AppSettings

def test_clean_header_value_strips_newlines() -> None:
    assert _clean_header_value("test\r\nvalue") == "test  value"

def test_clean_header_value_strips_null_bytes() -> None:
    assert _clean_header_value("test\x00value") == "testvalue"

def test_clean_header_value_strips_whitespace() -> None:
    assert _clean_header_value("  test  ") == "test"

def test_limit_str_truncates() -> None:
    result = _limit_str("hello world", 5)
    assert len(result.encode("utf-8")) <= 5

def test_limit_str_preserves_short_strings() -> None:
    assert _limit_str("hi", 10) == "hi"

def test_limit_str_handles_unicode() -> None:

    result = _limit_str("привет", 6)
    assert len(result.encode("utf-8")) <= 6

def test_validate_json_payload_valid() -> None:
    settings = AppSettings()
    valid, error = _validate_json_payload({"key": "value"}, settings)
    assert valid is True
    assert error is None

def test_validate_json_payload_too_deep() -> None:
    settings = AppSettings(max_json_depth=3)
    deep: dict = {"a": {"b": {"c": {"d": "too deep"}}}}
    valid, error = _validate_json_payload(deep, settings)
    assert valid is False
    assert error == "json_too_deep"

def test_validate_json_payload_too_many_keys() -> None:
    settings = AppSettings(max_json_keys=5)
    payload = {f"key{i}": i for i in range(10)}
    valid, error = _validate_json_payload(payload, settings)
    assert valid is False
    assert error == "json_too_many_keys"

def test_sanitize_extra_payload_truncates_strings() -> None:
    settings = AppSettings(max_str_len=10)
    extra = {"long": "a" * 100}
    result = _sanitize_extra_payload(extra, settings)
    assert len(result["long"]) <= 10

def test_sanitize_extra_payload_respects_depth() -> None:
    settings = AppSettings(max_json_depth=2)
    extra = {"a": {"b": {"c": "too deep"}}}
    result = _sanitize_extra_payload(extra, settings)
    assert result.get("a", {}).get("b") is None

def test_lead_host_allowed_matches() -> None:
    settings = AppSettings(allowed_hosts=["example.com", "www.example.com"])
    assert _lead_host_allowed("example.com", settings) is True
    assert _lead_host_allowed("www.example.com", settings) is True

def test_lead_host_allowed_rejects_unknown() -> None:
    settings = AppSettings(allowed_hosts=["example.com"])
    assert _lead_host_allowed("evil.com", settings) is False

def test_lead_host_allowed_strips_port() -> None:
    settings = AppSettings(allowed_hosts=["example.com"])
    assert _lead_host_allowed("example.com:8080", settings) is True

def test_lead_host_allowed_case_insensitive() -> None:
    settings = AppSettings(allowed_hosts=["Example.COM"])
    assert _lead_host_allowed("example.com", settings) is True

def test_lead_storage_available_creates_missing_directory(tmp_path: Path) -> None:
    settings = AppSettings(ndjson_dir=str(tmp_path / "leads"))
    assert _lead_storage_available(settings) is True
    assert (tmp_path / "leads").exists()
