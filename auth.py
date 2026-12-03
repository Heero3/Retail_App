"""Hashing dan validasi kata sandi admin Algomart."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

ALGORITHM = "sha256"
ITERATIONS = 260_000
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    """Mengubah kata sandi menjadi hash PBKDF2 yang aman disimpan di database."""
    if not isinstance(password, str) or not password:
        raise ValueError("Kata sandi tidak boleh kosong.")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        ALGORITHM,
        password.encode("utf-8"),
        bytes.fromhex(salt),
        ITERATIONS,
    )
    return f"pbkdf2_{ALGORITHM}${ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Membandingkan kata sandi dengan hash yang tersimpan di database."""
    try:
        prefix, iterations, salt, expected = stored_hash.split("$")
        if prefix != f"pbkdf2_{ALGORITHM}":
            return False
        digest = hashlib.pbkdf2_hmac(
            ALGORITHM,
            password.encode("utf-8"),
            bytes.fromhex(salt),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), expected)
    except (AttributeError, ValueError):
        return False


def is_valid_email(email: str) -> bool:
    return bool(email) and EMAIL_PATTERN.match(email.strip()) is not None


def validate_new_password(password: str, konfirmasi: str | None = None) -> None:
    if not password or len(password) < 8:
        raise ValueError("Kata sandi minimal 8 karakter.")
    if konfirmasi is not None and password != konfirmasi:
        raise ValueError("Konfirmasi kata sandi tidak sama.")


def validate_passcode(passcode: str) -> None:
    if not passcode or len(passcode) < 6:
        raise ValueError("Passcode minimal 6 karakter.")
