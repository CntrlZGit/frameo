
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Password hashing and secure session token utilities."""

import hashlib
import hmac
import re
import secrets

from time import time


# 01. SECURITY CONFIGURATION

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128

SCRYPT_N = 2**17
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAX_MEMORY = 256 * 1024 * 1024

SALT_LENGTH = 16
HASH_LENGTH = 32
TOKEN_LENGTH = 32

SESSION_DURATION = 7 * 24 * 60 * 60

PASSWORD_HASH_PATTERN = re.compile(
    r"^scrypt\$1\$([0-9a-f]{32})\$([0-9a-f]{64})$"
)

SESSION_TOKEN_PATTERN = re.compile(
    r"^[A-Za-z0-9_-]{43}$"
)


# 02. PASSWORD VALIDATION

def validate_password(password: str) -> None:
    """Validate password type and permitted length."""

    if not isinstance(password, str):
        raise ValueError("Password must be a string.")

    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError(
            "Password must contain between "
            f"{PASSWORD_MIN_LENGTH} and "
            f"{PASSWORD_MAX_LENGTH} characters."
        )

    if password.isspace():
        raise ValueError("Password cannot contain only whitespace.")

    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Password contains invalid characters.") from None


# 03. PASSWORD HASHING

def _derive_password_hash(
    password: str,
    salt: bytes,
) -> bytes:
    """Derive a password hash using scrypt."""

    return hashlib.scrypt(
        password=password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        maxmem=SCRYPT_MAX_MEMORY,
        dklen=HASH_LENGTH,
    )


def hash_password(password: str) -> str:
    """Create a versioned password hash with a random salt."""

    validate_password(password)

    salt = secrets.token_bytes(SALT_LENGTH)
    derived_hash = _derive_password_hash(password, salt)

    return f"scrypt$1${salt.hex()}${derived_hash.hex()}"


def verify_password(
    password: str,
    password_hash: str,
) -> bool:
    """Verify a password against its stored hash."""

    try:
        validate_password(password)
    except ValueError:
        return False

    if not isinstance(password_hash, str):
        return False

    match = PASSWORD_HASH_PATTERN.fullmatch(password_hash)

    if match is None:
        return False

    salt = bytes.fromhex(match.group(1))
    expected_hash = bytes.fromhex(match.group(2))

    actual_hash = _derive_password_hash(password, salt)

    return hmac.compare_digest(
        actual_hash,
        expected_hash,
    )


# 04. SESSION TOKEN SECURITY

def generate_session_token() -> str:
    """Generate a cryptographically secure session token."""

    return secrets.token_urlsafe(TOKEN_LENGTH)


def validate_session_token(token: str) -> None:
    """Validate the expected session token format."""

    if (
        not isinstance(token, str)
        or SESSION_TOKEN_PATTERN.fullmatch(token) is None
    ):
        raise ValueError("Invalid session token.")


def hash_session_token(token: str) -> str:
    """Create a SHA-256 digest for persistent session storage."""

    validate_session_token(token)

    return hashlib.sha256(
        token.encode("ascii")
    ).hexdigest()


# 05. SESSION EXPIRATION

def get_current_timestamp() -> int:
    """Return the current Unix timestamp in seconds."""

    return int(time())


def get_session_expiration(
    created_at: int | None = None,
) -> int:
    """Calculate the expiration timestamp for a new session."""

    if created_at is None:
        created_at = get_current_timestamp()

    if (
        type(created_at) is not int
        or created_at < 0
        or created_at > 2**63 - 1 - SESSION_DURATION
    ):
        raise ValueError("Invalid session creation timestamp.")

    return created_at + SESSION_DURATION


def is_session_expired(
    expires_at: int,
    current_time: int | None = None,
) -> bool:
    """Determine whether a session has expired."""

    if current_time is None:
        current_time = get_current_timestamp()

    for timestamp in (expires_at, current_time):
        if type(timestamp) is not int or timestamp < 0:
            raise ValueError("Invalid session timestamp.")

    return current_time >= expires_at
