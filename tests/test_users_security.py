
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for user database integrity and authentication security."""

import sqlite3

from contextlib import closing

import pytest

from frameo.users.database import (
    SCHEMA_VERSION,
    initialize_database,
    get_connection,
    resolve_database_path,
)

from frameo.users.security import (
    validate_password,
    hash_password,
    verify_password,
    generate_session_token,
    validate_session_token,
    hash_session_token,
    get_session_expiration,
    is_session_expired,
    SESSION_DURATION,
)


# ============================================================
# 01. DATABASE INITIALIZATION
# ============================================================

def test_database_initialization(users_database_path):
    initialize_database(users_database_path)

    assert users_database_path.is_file()


def test_database_schema(users_database_path):
    initialize_database(users_database_path)

    with closing(get_connection(users_database_path)) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'
                """
            )
        }

        assert tables == {
            "users",
            "sessions",
            "preferences",
            "ratings",
            "favorites",
            "watchlist",
        }

        assert connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0] == SCHEMA_VERSION


def test_database_initialization_is_idempotent(users_database_path):
    initialize_database(users_database_path)
    initialize_database(users_database_path)

    assert users_database_path.is_file()


def test_database_foreign_keys_enabled(users_database_path):
    initialize_database(users_database_path)

    with closing(get_connection(users_database_path)) as connection:
        assert connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0] == 1


def test_database_wal_enabled(users_database_path):
    initialize_database(users_database_path)

    with closing(get_connection(users_database_path)) as connection:
        assert connection.execute(
            "PRAGMA journal_mode"
        ).fetchone()[0].lower() == "wal"


def test_missing_database_rejected(users_database_path):
    with pytest.raises(FileNotFoundError):
        get_connection(users_database_path)


def test_invalid_database_extension(tmp_path):
    with pytest.raises(ValueError):
        resolve_database_path(tmp_path / "users.txt")


def test_catalog_database_rejected(api_database_path):
    with pytest.raises(RuntimeError):
        initialize_database(api_database_path)


def test_unsupported_schema_version(users_database_path):
    initialize_database(users_database_path)

    with closing(sqlite3.connect(users_database_path)) as connection:
        connection.execute("PRAGMA user_version = 999")
        connection.commit()

    with pytest.raises(RuntimeError):
        initialize_database(users_database_path)


# ============================================================
# 02. PASSWORD SECURITY
# ============================================================

@pytest.mark.parametrize(
    "password",
    [
        "",
        "short",
        " " * 12,
        "a" * 129,
        None,
        123456789012,
    ],
)
def test_invalid_password_rejected(password):
    with pytest.raises(ValueError):
        validate_password(password)


def test_valid_password():
    validate_password("Frameo-Test-Password-2026!")


def test_password_hash_and_verification():
    password = "Frameo-Test-Password-2026!"

    encoded = hash_password(password)

    assert encoded != password
    assert encoded.startswith("scrypt$1$")
    assert verify_password(password, encoded)
    assert not verify_password(
        "Incorrect-Password-2026!",
        encoded,
    )


def test_password_hash_uses_random_salt():
    password = "Frameo-Test-Password-2026!"

    first = hash_password(password)
    second = hash_password(password)

    assert first != second


def test_password_whitespace_preserved():
    password = " Frameo-Test-Password-2026! "

    encoded = hash_password(password)

    assert verify_password(password, encoded)
    assert not verify_password(password.strip(), encoded)


def test_malformed_password_hash_rejected():
    assert not verify_password(
        "Frameo-Test-Password-2026!",
        "invalid-hash",
    )


# ============================================================
# 03. SESSION TOKEN SECURITY
# ============================================================

def test_session_token_generation():
    token = generate_session_token()

    assert len(token) == 43

    validate_session_token(token)


def test_session_tokens_are_unique():
    tokens = {
        generate_session_token()
        for _ in range(100)
    }

    assert len(tokens) == 100


@pytest.mark.parametrize(
    "token",
    [
        "",
        "invalid-token",
        "a" * 42,
        "a" * 44,
        "!" * 43,
        None,
    ],
)
def test_invalid_session_token_rejected(token):
    with pytest.raises(ValueError):
        validate_session_token(token)


def test_session_token_hash():
    token = generate_session_token()
    digest = hash_session_token(token)

    assert len(digest) == 64
    assert digest != token
    assert digest == hash_session_token(token)
    assert digest != hash_session_token(
        generate_session_token()
    )

    assert all(
        character in "0123456789abcdef"
        for character in digest
    )


# ============================================================
# 04. SESSION EXPIRATION
# ============================================================

def test_session_expiration_timestamp():
    created_at = 1000

    assert get_session_expiration(created_at) == (
        created_at + SESSION_DURATION
    )


@pytest.mark.parametrize(
    "current_time, expected",
    [
        (1999, False),
        (2000, True),
        (2001, True),
    ],
)
def test_session_expiration_boundary(
    current_time,
    expected,
):
    assert is_session_expired(
        expires_at=2000,
        current_time=current_time,
    ) is expected
