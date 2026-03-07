import pytest

from app.security.pii import PiiSettings, encrypt_pii, hash_pii

def test_hash_pii_changes_with_pepper() -> None:
    value = "user@example.com"
    salt = "salt"
    assert hash_pii(value, salt, "pepper-a") != hash_pii(value, salt, "pepper-b")

def test_encrypt_pii_requires_key_in_encrypt_mode() -> None:
    settings = PiiSettings(encryption_key=None, mode="encrypt")
    with pytest.raises(ValueError):
        encrypt_pii("secret", settings)
