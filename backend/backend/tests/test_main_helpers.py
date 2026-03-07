from app.api.routers.leads import (
    _clean_header_value,
    _limit_str,
    _validate_json_payload,
    _sanitize_extra_payload,
)
from app.settings import AppSettings

def test_clean_header_strips_crlf():
    assert "\r" not in _clean_header_value("val\r\nue")
    assert "\n" not in _clean_header_value("val\r\nue")

def test_clean_header_strips_null_bytes():
    assert "\x00" not in _clean_header_value("val\x00ue")
    assert "\x01" not in _clean_header_value("val\x01ue")
    assert "\x1f" not in _clean_header_value("val\x1fue")

def test_clean_header_keeps_tab():
    assert "\t" in _clean_header_value("val\tue")

def test_clean_header_strips_whitespace():
    assert _clean_header_value("  hello  ") == "hello"

def test_limit_str_no_truncation():
    assert _limit_str("hello", 100) == "hello"

def test_limit_str_truncates_by_bytes():
    emoji = "\U0001f600" * 10
    result = _limit_str(emoji, 8)
    assert len(result.encode("utf-8")) <= 8

def test_limit_str_zero_max():
    assert _limit_str("hello", 0) == ""

def test_json_validation_passes_simple():
    settings = AppSettings(max_json_depth=5, max_json_keys=10)
    ok, reason = _validate_json_payload({"key": "value"}, settings)
    assert ok is True

def test_json_validation_too_deep():
    settings = AppSettings(max_json_depth=2, max_json_keys=1000)
    nested = {"a": {"b": {"c": "deep"}}}
    ok, reason = _validate_json_payload(nested, settings)
    assert ok is False
    assert reason == "json_too_deep"

def test_json_validation_too_many_keys():
    settings = AppSettings(max_json_depth=20, max_json_keys=2)
    payload = {"a": 1, "b": 2, "c": 3}
    ok, reason = _validate_json_payload(payload, settings)
    assert ok is False
    assert reason == "json_too_many_keys"

def test_json_validation_array_too_large():
    settings = AppSettings(max_json_depth=20, max_json_keys=2)
    payload = {"items": [1, 2, 3, 4, 5]}
    ok, reason = _validate_json_payload(payload, settings)
    assert ok is False
    assert reason == "json_array_too_large"

def test_sanitize_extra_payload_limits_utm():
    settings = AppSettings(max_str_len=10)
    payload = {"utm": {"source": "A" * 200, "medium": "B" * 200}}
    result = _sanitize_extra_payload(payload, settings)
    assert len(result.get("utm", {}).get("source", "")) <= 10
