"""Security, Argon2 password hashing, and session token utilities."""
import secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Argon2id password hasher instance
_ph = PasswordHasher()

SESSION_COOKIE_NAME = "ri_session_id"
SESSION_MAX_AGE_SECONDS = 86400 * 7  # 7-day session validity


def hash_password(password: str) -> str:
    """Hash password using Argon2id."""
    return _ph.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Verify password against Argon2id hash."""
    try:
        return _ph.verify(hashed_password, password)
    except (VerifyMismatchError, Exception):
        return False


def generate_session_token() -> str:
    """Generate high-entropy cryptographically secure session token."""
    return secrets.token_urlsafe(48)
