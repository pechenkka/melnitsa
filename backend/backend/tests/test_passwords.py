from app.security.passwords import (
    hash_password,
    verify_password,
    needs_rehash,
    _detect_algorithm,
)

def test_argon2id_hash_and_verify():
    hashed, algo = hash_password("StrongPass123!")
    assert algo == "argon2id"
    assert hashed.startswith("$argon2id$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False

def test_bcrypt_hash_and_verify():
    hashed, algo = hash_password("StrongPass123!", algorithm="bcrypt")
    assert algo == "bcrypt"
    assert hashed.startswith("$2")
    assert verify_password("StrongPass123!", hashed, algorithm="bcrypt") is True
    assert verify_password("WrongPass", hashed, algorithm="bcrypt") is False

def test_bcrypt_handles_long_password():
    long_pw = "A" * 200
    hashed, _ = hash_password(long_pw, algorithm="bcrypt")
    assert verify_password(long_pw, hashed, algorithm="bcrypt") is True
    assert verify_password("A" * 72, hashed, algorithm="bcrypt") is False

def test_detect_algorithm():
    assert _detect_algorithm("$argon2id$v=19$...") == "argon2id"
    assert _detect_algorithm("$2b$12$abc") == "bcrypt"
    assert _detect_algorithm("$2a$12$abc") == "bcrypt"
    assert _detect_algorithm("plain") == "unknown"

def test_needs_rehash_bcrypt_to_argon2id():
    hashed, _ = hash_password("Test123!", algorithm="bcrypt")
    assert needs_rehash(hashed) is True

def test_needs_rehash_argon2id_current():
    hashed, _ = hash_password("Test123!")
    assert needs_rehash(hashed) is False
