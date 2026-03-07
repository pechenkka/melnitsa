import pytest

from app.security.pii import (
    PiiSettings,
    encrypt_pii,
    hash_pii,
    normalize_email,
    normalize_phone,
    normalize_text,
    build_pii_hashes,
    _get_fernet,
)

def test_normalize_email():
    assert normalize_email("  Admin@Example.COM  ") == "admin@example.com"

def test_normalize_phone():
    assert normalize_phone("+7 (999) 123-45-67") == "79991234567"
    assert normalize_phone("123") == "123"

def test_normalize_text():
    assert normalize_text("  hello  ") == "hello"

def test_encrypt_plaintext_mode():
    s = PiiSettings(mode="plaintext")
    assert encrypt_pii("  value  ", s) == "value"

def test_encrypt_reject_mode():
    s = PiiSettings(mode="reject")
    assert encrypt_pii("value", s) == ""

def test_encrypt_empty_value():
    s = PiiSettings(mode="encrypt", encryption_key="test-key-123")
    assert encrypt_pii("", s) == ""
    assert encrypt_pii("   ", s) == ""

def test_encrypt_decrypt_roundtrip():
    key = "my-secret-key-for-testing"
    s = PiiSettings(mode="encrypt", encryption_key=key)
    encrypted = encrypt_pii("hello@test.com", s)
    assert encrypted != "hello@test.com"
    fernet = _get_fernet(s)
    decrypted = fernet.decrypt(encrypted.encode()).decode()
    assert decrypted == "hello@test.com"

def test_encrypt_requires_key():
    s = PiiSettings(mode="encrypt", encryption_key=None)
    with pytest.raises(ValueError, match="PII_ENC_KEY"):
        encrypt_pii("value", s)

def test_hash_deterministic():
    h1 = hash_pii("test@test.com", "salt", "pepper")
    h2 = hash_pii("test@test.com", "salt", "pepper")
    assert h1 == h2

def test_hash_different_salt():
    h1 = hash_pii("test@test.com", "salt1", "pepper")
    h2 = hash_pii("test@test.com", "salt2", "pepper")
    assert h1 != h2

def test_hash_different_pepper():
    h1 = hash_pii("test@test.com", "salt", "pepper1")
    h2 = hash_pii("test@test.com", "salt", "pepper2")
    assert h1 != h2

def test_hash_uses_hmac():
    import hashlib

    plain_sha = hashlib.sha256("test@test.com".encode()).hexdigest()
    hmac_hash = hash_pii("test@test.com", "salt", "pepper")
    assert hmac_hash != plain_sha

def test_build_pii_hashes_with_email():
    s = PiiSettings(hash_salt="salt", hash_pepper="pepper")
    hashes = build_pii_hashes({"email": "test@Test.COM"}, s)
    assert "email" in hashes
    assert len(hashes["email"]) == 64

def test_build_pii_hashes_skip_without_salt():
    s = PiiSettings(hash_salt=None, hash_pepper="pepper")
    hashes = build_pii_hashes({"email": "test@test.com"}, s)
    assert hashes == {}

def test_build_pii_hashes_skip_without_pepper():
    s = PiiSettings(hash_salt="salt", hash_pepper=None)
    hashes = build_pii_hashes({"email": "test@test.com"}, s)
    assert hashes == {}

def test_build_pii_hashes_per_field_salts():
    s = PiiSettings(
        hash_salt="default",
        hash_pepper="pepper",
        hash_salts={"email": "email-salt"},
    )
    hashes = build_pii_hashes({"email": "test@test.com"}, s)
    h_default = hash_pii("test@test.com", "default", "pepper")
    h_field = hash_pii("test@test.com", "email-salt", "pepper")
    assert hashes["email"] == h_field
    assert hashes["email"] != h_default
