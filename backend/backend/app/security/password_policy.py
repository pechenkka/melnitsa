from __future__ import annotations

from dataclasses import dataclass
import re

_DEFAULT_SPECIALS = "!@#$%^&*()_+-=[]{}|;:,.<>?/~`"

@dataclass(frozen=True)
class PasswordPolicy:
    min_length: int = 12
    max_length: int = 128
    min_uppercase: int = 1
    min_lowercase: int = 1
    min_digits: int = 1
    min_special: int = 1
    allowed_specials: str = _DEFAULT_SPECIALS

    def validate(self, password: str) -> list[str]:
        errors: list[str] = []
        if len(password) < self.min_length:
            errors.append(f"Minimum password length: {self.min_length}.")
        if len(password) > self.max_length:
            errors.append(f"Maximum password length: {self.max_length}.")
        if (
            self.min_uppercase > 0
            and len(re.findall(r"[A-Z]", password)) < self.min_uppercase
        ):
            errors.append("Password must contain uppercase letters.")
        if (
            self.min_lowercase > 0
            and len(re.findall(r"[a-z]", password)) < self.min_lowercase
        ):
            errors.append("Password must contain lowercase letters.")
        if self.min_digits > 0 and len(re.findall(r"\d", password)) < self.min_digits:
            errors.append("Password must contain digits.")
        if self.min_special > 0:
            specials_pattern = f"[{re.escape(self.allowed_specials)}]"
            if len(re.findall(specials_pattern, password)) < self.min_special:
                errors.append("Password must contain special characters.")
        return errors

DEFAULT_PASSWORD_POLICY = PasswordPolicy()

def enforce_password_policy(
    password: str, policy: PasswordPolicy = DEFAULT_PASSWORD_POLICY
) -> None:
    errors = policy.validate(password)
    if errors:
        raise ValueError(" ".join(errors))
