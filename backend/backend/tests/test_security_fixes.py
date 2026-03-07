import secrets

from app.security.passwords import hash_password, verify_password


def test_dummy_hash_is_valid_argon2id() -> None:
    from app.admin.auth import _DUMMY_HASH

    assert _DUMMY_HASH.startswith("$argon2id$")

    assert verify_password(secrets.token_urlsafe(16), _DUMMY_HASH) is False

def test_dummy_hash_is_not_hardcoded() -> None:
    from app.admin.auth import _DUMMY_HASH

    old_hardcoded = (
        "$argon2id$v=19$m=65536,t=3,p=4$"
        "dW5rbm93bg$aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    )
    assert _DUMMY_HASH != old_hardcoded


def test_pii_settings_includes_fernet_salt() -> None:
    from app.security.pii import PiiSettings

    settings = PiiSettings(
        encryption_key="test-key",
        fernet_salt="my-custom-salt",
    )
    assert settings.fernet_salt == "my-custom-salt"

def test_pii_settings_default_fernet_salt_is_none() -> None:
    from app.security.pii import PiiSettings

    settings = PiiSettings()
    assert settings.fernet_salt is None


def test_hash_session_token_returns_hex() -> None:
    from app.admin.sessions import hash_session_token

    result = hash_session_token("test-token-123")
    assert isinstance(result, str)
    assert len(result) == 64

def test_hash_session_token_deterministic() -> None:
    from app.admin.sessions import hash_session_token

    h1 = hash_session_token("consistent-token")
    h2 = hash_session_token("consistent-token")
    assert h1 == h2

def test_hash_session_token_different_inputs_differ() -> None:
    from app.admin.sessions import hash_session_token

    h1 = hash_session_token("token-a")
    h2 = hash_session_token("token-b")
    assert h1 != h2


def test_fallback_limiter_singleton() -> None:
    from app.security.memory_ratelimit import get_fallback_limiter

    l1 = get_fallback_limiter()
    l2 = get_fallback_limiter()
    assert l1 is l2

def test_fallback_limiter_rate_limits() -> None:
    from app.security.memory_ratelimit import InMemoryRateLimiter

    limiter = InMemoryRateLimiter()
    key = "test:s5:rl"
    for _ in range(3):
        assert limiter.is_allowed(key, 3) is True
    assert limiter.is_allowed(key, 3) is False

def test_fallback_limiter_cooldown() -> None:
    from app.security.memory_ratelimit import InMemoryRateLimiter

    limiter = InMemoryRateLimiter()
    key = "test:s5:cd"
    assert limiter.cooldown_check(key, 60000) is True
    assert limiter.cooldown_check(key, 60000) is False


def test_hash_password_returns_argon2id() -> None:
    hashed, algo = hash_password("test-password-123")
    assert algo == "argon2id"
    assert hashed.startswith("$argon2id$")

def test_verify_password_correct() -> None:
    hashed, algo = hash_password("correct-password")
    assert verify_password("correct-password", hashed) is True

def test_verify_password_incorrect() -> None:
    hashed, _ = hash_password("correct-password")
    assert verify_password("wrong-password", hashed) is False
