from app.admin.sessions import (
    DEFAULT_SESSION_CONFIG,
    hash_session_token,
    generate_session_token,
)

def test_default_session_config():
    assert DEFAULT_SESSION_CONFIG.session_lifetime_minutes > 0
    assert DEFAULT_SESSION_CONFIG.session_cookie_httponly is True
    assert DEFAULT_SESSION_CONFIG.session_cookie_samesite == "Strict"

def test_generate_session_token_unique():
    t1 = generate_session_token()
    t2 = generate_session_token()
    assert t1 != t2
    assert len(t1) >= 32

def test_hash_session_token_deterministic():
    token = "test-token-123"
    h1 = hash_session_token(token)
    h2 = hash_session_token(token)
    assert h1 == h2

def test_hash_session_token_different_input():
    h1 = hash_session_token("token-a")
    h2 = hash_session_token("token-b")
    assert h1 != h2

def test_session_max_per_user():
    from app.admin.sessions import _MAX_SESSIONS_PER_USER

    assert _MAX_SESSIONS_PER_USER >= 1
    assert _MAX_SESSIONS_PER_USER <= 50
