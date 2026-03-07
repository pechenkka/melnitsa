from app.logging.redact import _redact_text, _scrub_value, REDACTED, BODY_REDACTED

def test_redact_email():
    assert REDACTED in _redact_text("user is admin@example.com ok")
    assert "admin@example.com" not in _redact_text("admin@example.com")

def test_redact_phone():
    assert REDACTED in _redact_text("call +7 999 123 45 67")

def test_redact_api_key():
    text = "api_key=sk_live_abc123xyz"
    result = _redact_text(text)
    assert "sk_live_abc123xyz" not in result
    assert REDACTED in result

def test_redact_bearer_token():
    text = "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def"
    result = _redact_text(text)
    assert "eyJhbGciOiJIUzI1NiJ9" not in result

def test_redact_basic_auth():
    text = "Authorization: Basic dXNlcjpwYXNz"
    result = _redact_text(text)
    assert "dXNlcjpwYXNz" not in result

def test_redact_url_credentials():
    text = "connecting to mysql://admin:password123@db.example.com"
    result = _redact_text(text)
    assert "admin:password123" not in result

def test_scrub_body_key():
    assert _scrub_value("request_body", "sensitive data") == BODY_REDACTED

def test_scrub_nested_dict():
    data = {"user": {"email": "test@test.com"}}
    result = _scrub_value("info", data)
    assert "test@test.com" not in str(result)

def test_scrub_list():
    data = ["admin@foo.com", "other"]
    result = _scrub_value("emails", data)
    assert "admin@foo.com" not in str(result)

def test_plain_text_unchanged():
    text = "Just a normal log message"
    assert _redact_text(text) == text
