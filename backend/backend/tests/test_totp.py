import pyotp

from app.security.totp import (
    generate_totp_secret,
    build_totp_uri,
    verify_totp_token,
    _used_totp_codes,
)

def test_generate_totp_secret_is_base32():
    secret = generate_totp_secret()
    assert len(secret) >= 16

    assert all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567=" for c in secret)

def test_build_totp_uri_contains_issuer():
    secret = generate_totp_secret()
    uri = build_totp_uri("admin@example.com", secret)
    assert "otpauth://totp/" in uri
    assert "Alpha%20Term" in uri or "Alpha+Term" in uri
    assert secret in uri

def test_verify_valid_totp():
    secret = generate_totp_secret()
    totp = pyotp.TOTP(secret)
    code = totp.now()
    _used_totp_codes.clear()
    assert verify_totp_token(secret, code) is True

def test_verify_invalid_totp():
    secret = generate_totp_secret()
    assert verify_totp_token(secret, "000000") is False

def test_verify_empty_token():
    secret = generate_totp_secret()
    assert verify_totp_token(secret, "") is False

def test_replay_protection():
    secret = generate_totp_secret()
    totp = pyotp.TOTP(secret)
    code = totp.now()
    _used_totp_codes.clear()

    assert verify_totp_token(secret, code) is True
    assert verify_totp_token(secret, code) is False

def test_verify_strips_spaces():
    secret = generate_totp_secret()
    totp = pyotp.TOTP(secret)
    code = totp.now()
    _used_totp_codes.clear()
    assert verify_totp_token(secret, f" {code} ") is True
