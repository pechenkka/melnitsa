from app.security.password_policy import PasswordPolicy, enforce_password_policy

def test_valid_password_passes():
    policy = PasswordPolicy()
    errors = policy.validate("StrongPassword1!")
    assert errors == []

def test_too_short_password():
    policy = PasswordPolicy(min_length=12)
    errors = policy.validate("Short1!")
    assert any("Minimum" in e for e in errors)

def test_too_long_password():
    policy = PasswordPolicy(max_length=20)
    errors = policy.validate("A" * 21 + "a1!")
    assert any("Maximum" in e for e in errors)

def test_missing_uppercase():
    policy = PasswordPolicy(min_uppercase=1)
    errors = policy.validate("alllowercase1!")
    assert any("uppercase" in e for e in errors)

def test_missing_lowercase():
    policy = PasswordPolicy(min_lowercase=1)
    errors = policy.validate("ALLUPPERCASE1!")
    assert any("lowercase" in e for e in errors)

def test_missing_digits():
    policy = PasswordPolicy(min_digits=1)
    errors = policy.validate("NoDigitsHere!!")
    assert any("digits" in e for e in errors)

def test_missing_special():
    policy = PasswordPolicy(min_special=1)
    errors = policy.validate("NoSpecialChars1")
    assert any("special" in e for e in errors)

def test_enforce_password_policy_raises_on_bad():
    import pytest

    with pytest.raises(ValueError):
        enforce_password_policy("short")

def test_enforce_password_policy_passes_good_password():

    result = enforce_password_policy("GoodPassword123!")
    assert result is None

def test_messages_are_in_english():
    policy = PasswordPolicy(min_length=20)
    errors = policy.validate("Short1!")
    for err in errors:
        assert all(ord(c) < 128 for c in err), f"Non-ASCII in: {err}"
