from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from argon2.low_level import Type

@dataclass(frozen=True)
class PasswordHasherConfig:
    argon2_time_cost: int = 3
    argon2_memory_cost: int = 65536
    argon2_parallelism: int = 4
    argon2_hash_len: int = 32
    argon2_salt_len: int = 16
    bcrypt_rounds: int = 12
    preferred_algorithm: Literal["argon2id", "bcrypt"] = "argon2id"

    def argon2_hasher(self) -> PasswordHasher:
        return PasswordHasher(
            time_cost=self.argon2_time_cost,
            memory_cost=self.argon2_memory_cost,
            parallelism=self.argon2_parallelism,
            hash_len=self.argon2_hash_len,
            salt_len=self.argon2_salt_len,
            type=Type.ID,
        )

DEFAULT_HASHER_CONFIG = PasswordHasherConfig()

def _detect_algorithm(hashed_password: str) -> str:
    if hashed_password.startswith("$argon2id$"):
        return "argon2id"
    if hashed_password.startswith("$2a$") or hashed_password.startswith("$2b$"):
        return "bcrypt"
    return "unknown"

def hash_password(
    password: str,
    config: PasswordHasherConfig = DEFAULT_HASHER_CONFIG,
    algorithm: Literal["argon2id", "bcrypt"] | None = None,
) -> tuple[str, str]:
    selected = algorithm or config.preferred_algorithm
    if selected == "argon2id":
        hashed = config.argon2_hasher().hash(password)
        return hashed, "argon2id"
    if selected == "bcrypt":

        import hashlib
        import base64

        pre_hashed = base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())
        hashed_bytes = bcrypt.hashpw(pre_hashed, bcrypt.gensalt(config.bcrypt_rounds))
        return hashed_bytes.decode("utf-8"), "bcrypt"
    raise ValueError("Unsupported password hashing algorithm")

def verify_password(
    password: str,
    hashed_password: str,
    algorithm: Literal["argon2id", "bcrypt"] | None = None,
    config: PasswordHasherConfig = DEFAULT_HASHER_CONFIG,
) -> bool:
    selected = algorithm or _detect_algorithm(hashed_password)
    if selected == "argon2id":
        try:
            return config.argon2_hasher().verify(hashed_password, password)
        except VerifyMismatchError:
            return False
    if selected == "bcrypt":
        import hashlib
        import base64

        pre_hashed = base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())
        return bcrypt.checkpw(pre_hashed, hashed_password.encode("utf-8"))
    raise ValueError("Unsupported password hashing algorithm")

def needs_rehash(
    hashed_password: str,
    algorithm: Literal["argon2id", "bcrypt"] | None = None,
    config: PasswordHasherConfig = DEFAULT_HASHER_CONFIG,
) -> bool:
    selected = algorithm or _detect_algorithm(hashed_password)
    if selected == "argon2id":
        return config.argon2_hasher().check_needs_rehash(hashed_password)
    if selected == "bcrypt":

        return config.preferred_algorithm == "argon2id"
    raise ValueError("Unsupported password hashing algorithm")
