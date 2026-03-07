from app.security import pii

def test_hash_pii_uses_pepper() -> None:
    value = "user@example.com"
    salt = "salt123"
    first = pii.hash_pii(value, salt, "pepper-a")
    second = pii.hash_pii(value, salt, "pepper-b")
    assert first != second

def test_hash_pii_is_deterministic() -> None:
    value = "user@example.com"
    salt = "salt123"
    pepper = "pepper-a"
    first = pii.hash_pii(value, salt, pepper)
    second = pii.hash_pii(value, salt, pepper)
    assert first == second

def test_encrypt_pii_plaintext_mode_returns_normalized() -> None:
    settings = pii.PiiSettings(mode="plaintext")
    assert pii.encrypt_pii("  Test User  ", settings) == "Test User"

def test_encrypt_pii_encrypt_mode_encrypts() -> None:
    settings = pii.PiiSettings(mode="encrypt", encryption_key="secret-key")
    encrypted = pii.encrypt_pii("Test User", settings)
    assert encrypted
    assert encrypted != "Test User"
