
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Persistent repository for Frameo application users."""

import json
import sqlite3

from contextlib import contextmanager
from datetime import datetime, UTC
from pathlib import Path

from frameo.users.database import (
    DEFAULT_USERS_DATABASE_PATH,
    initialize_database,
    get_connection,
)
from frameo.users.exceptions import (
    UserStorageError,
    UserNotFoundError,
    UsernameAlreadyExistsError,
    UserValidationError,
)
from frameo.users.schemas import (
    UserProfile,
    UserPreferences,
    UserRating,
    UserMovieEntry,
    validate_identifier,
    validate_rating,
    normalize_username,
    normalize_display_name,
)
from frameo.users.security import PASSWORD_HASH_PATTERN


# 01. SHARED UTILITIES

def _utc_now() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(UTC).isoformat()


def _build_profile(row: sqlite3.Row) -> UserProfile:
    """Convert a database row into a public user profile."""

    return UserProfile(
        user_id=row["user_id"],
        username=row["username"],
        display_name=row["display_name"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        is_active=bool(row["is_active"]),
    )


def _validate_token_hash(token_hash: str) -> None:
    """Validate a SHA-256 session token digest."""

    if (
        not isinstance(token_hash, str)
        or len(token_hash) != 64
        or any(character not in "0123456789abcdef" for character in token_hash)
    ):
        raise UserValidationError("Invalid session token hash.")


def _validate_timestamp(timestamp: int) -> None:
    """Validate a SQLite-compatible Unix timestamp."""

    if type(timestamp) is not int or not 0 <= timestamp <= 2**63 - 1:
        raise UserValidationError("Invalid timestamp.")


def _validate_password_hash(password_hash: str) -> None:
    """Validate the supported password hash format."""

    if (
        not isinstance(password_hash, str)
        or PASSWORD_HASH_PATTERN.fullmatch(password_hash) is None
    ):
        raise UserValidationError("Invalid password hash.")


# 02. REPOSITORY INITIALIZATION

class UserRepository:
    """Manage persistent user accounts and movie collections."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_USERS_DATABASE_PATH,
    ):
        self.database_path = initialize_database(database_path)

    @contextmanager
    def _connection(self):
        """Provide a managed transactional database connection."""

        connection = None

        try:
            connection = get_connection(self.database_path)

            with connection:
                yield connection

        except sqlite3.Error:
            raise UserStorageError(
                "Unable to complete the user database operation."
            ) from None

        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _require_user(connection, user_id: int) -> None:
        """Ensure that a user exists."""

        row = connection.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()

        if row is None:
            raise UserNotFoundError("User not found.")

    # 03. ACCOUNT MANAGEMENT

    def create_user(
        self,
        username: str,
        password_hash: str,
        display_name: str,
    ) -> UserProfile:
        """Create an account and its default preferences."""

        username = normalize_username(username)
        display_name = normalize_display_name(display_name)

        _validate_password_hash(password_hash)

        timestamp = _utc_now()

        with self._connection() as connection:
            try:
                cursor = connection.execute("""
                    INSERT INTO users (
                        username,
                        password_hash,
                        display_name,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    username,
                    password_hash,
                    display_name,
                    timestamp,
                    timestamp,
                ))

            except sqlite3.IntegrityError as error:
                if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                    raise UsernameAlreadyExistsError(
                        "Username is already registered."
                    ) from None

                raise

            user_id = cursor.lastrowid

            connection.execute("""
                INSERT INTO preferences (user_id, updated_at)
                VALUES (?, ?)
            """, (user_id, timestamp))

            row = connection.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

            return _build_profile(row)

    def get_user(self, user_id: int) -> UserProfile | None:
        """Retrieve public account information."""

        validate_identifier(user_id)

        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

            return _build_profile(row) if row else None

    def get_user_by_username(
        self,
        username: str,
    ) -> UserProfile | None:
        """Retrieve an account by its normalized username."""

        username = normalize_username(username)

        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,),
            ).fetchone()

            return _build_profile(row) if row else None

    def get_credentials(
        self,
        username: str,
    ) -> tuple[UserProfile, str] | None:
        """Retrieve internal credentials for authentication."""

        username = normalize_username(username)

        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,),
            ).fetchone()

            if row is None:
                return None

            return _build_profile(row), row["password_hash"]

    def update_display_name(
        self,
        user_id: int,
        display_name: str,
    ) -> UserProfile:
        """Update an account's display name."""

        validate_identifier(user_id)
        display_name = normalize_display_name(display_name)

        with self._connection() as connection:
            cursor = connection.execute("""
                UPDATE users
                SET display_name = ?, updated_at = ?
                WHERE user_id = ?
            """, (display_name, _utc_now(), user_id))

            if cursor.rowcount == 0:
                raise UserNotFoundError("User not found.")

            row = connection.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

            return _build_profile(row)

    def update_password_hash(
        self,
        user_id: int,
        password_hash: str,
    ) -> None:
        """Update credentials and revoke existing sessions."""

        validate_identifier(user_id)
        _validate_password_hash(password_hash)

        with self._connection() as connection:
            cursor = connection.execute("""
                UPDATE users
                SET password_hash = ?, updated_at = ?
                WHERE user_id = ?
            """, (password_hash, _utc_now(), user_id))

            if cursor.rowcount == 0:
                raise UserNotFoundError("User not found.")

            connection.execute(
                "DELETE FROM sessions WHERE user_id = ?",
                (user_id,),
            )

    def delete_user(self, user_id: int) -> bool:
        """Delete an account and its dependent records."""

        validate_identifier(user_id)

        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM users WHERE user_id = ?",
                (user_id,),
            )

            return cursor.rowcount > 0

    # 04. SESSION MANAGEMENT

    def create_session(
        self,
        user_id: int,
        token_hash: str,
        created_at: int,
        expires_at: int,
    ) -> None:
        """Persist a hashed session token."""

        validate_identifier(user_id)
        _validate_token_hash(token_hash)
        _validate_timestamp(created_at)
        _validate_timestamp(expires_at)

        if expires_at <= created_at:
            raise UserValidationError("Invalid session expiration.")

        with self._connection() as connection:
            self._require_user(connection, user_id)

            connection.execute("""
                INSERT INTO sessions (
                    token_hash, user_id, created_at, expires_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                token_hash,
                user_id,
                created_at,
                expires_at,
            ))

    def get_session(self, token_hash: str) -> dict | None:
        """Retrieve session information by its token digest."""

        _validate_token_hash(token_hash)

        with self._connection() as connection:
            row = connection.execute("""
                SELECT user_id, created_at, expires_at
                FROM sessions
                WHERE token_hash = ?
            """, (token_hash,)).fetchone()

            return dict(row) if row else None

    def delete_session(self, token_hash: str) -> bool:
        """Revoke an individual session."""

        _validate_token_hash(token_hash)

        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM sessions WHERE token_hash = ?",
                (token_hash,),
            )

            return cursor.rowcount > 0

    def delete_user_sessions(self, user_id: int) -> int:
        """Revoke all sessions belonging to an account."""

        validate_identifier(user_id)

        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM sessions WHERE user_id = ?",
                (user_id,),
            )

            return cursor.rowcount

    def delete_expired_sessions(self, current_time: int) -> int:
        """Remove expired sessions."""

        _validate_timestamp(current_time)

        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM sessions WHERE expires_at <= ?",
                (current_time,),
            )

            return cursor.rowcount

    # 05. PERSONAL PREFERENCES

    def get_preferences(self, user_id: int) -> UserPreferences:
        """Retrieve personal movie preferences."""

        validate_identifier(user_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            row = connection.execute(
                "SELECT * FROM preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()

            if row is None:
                return UserPreferences()

            return UserPreferences(
                favorite_genres=json.loads(row["favorite_genres"]),
                excluded_genres=json.loads(row["excluded_genres"]),
                year_from=row["year_from"],
                year_to=row["year_to"],
                min_rating=row["min_rating"],
            )

    def set_preferences(
        self,
        user_id: int,
        preferences: UserPreferences,
    ) -> UserPreferences:
        """Create or replace personal movie preferences."""

        validate_identifier(user_id)

        if not isinstance(preferences, UserPreferences):
            raise UserValidationError("Invalid user preferences.")

        with self._connection() as connection:
            self._require_user(connection, user_id)

            connection.execute("""
                INSERT INTO preferences (
                    user_id,
                    favorite_genres,
                    excluded_genres,
                    year_from,
                    year_to,
                    min_rating,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    favorite_genres = excluded.favorite_genres,
                    excluded_genres = excluded.excluded_genres,
                    year_from = excluded.year_from,
                    year_to = excluded.year_to,
                    min_rating = excluded.min_rating,
                    updated_at = excluded.updated_at
            """, (
                user_id,
                json.dumps(preferences.favorite_genres),
                json.dumps(preferences.excluded_genres),
                preferences.year_from,
                preferences.year_to,
                preferences.min_rating,
                _utc_now(),
            ))

        return preferences

    # 06. PERSONAL MOVIE RATINGS

    def set_rating(
        self,
        user_id: int,
        movie_id: int,
        rating: float,
    ) -> UserRating:
        """Create or update a personal movie rating."""

        validate_identifier(user_id)
        validate_identifier(movie_id)
        rating = validate_rating(rating)

        timestamp = _utc_now()

        with self._connection() as connection:
            self._require_user(connection, user_id)

            connection.execute("""
                INSERT INTO ratings (
                    user_id, movie_id, rating,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, movie_id) DO UPDATE SET
                    rating = excluded.rating,
                    updated_at = excluded.updated_at
            """, (
                user_id,
                movie_id,
                rating,
                timestamp,
                timestamp,
            ))

            row = connection.execute("""
                SELECT * FROM ratings
                WHERE user_id = ? AND movie_id = ?
            """, (user_id, movie_id)).fetchone()

            return UserRating(**dict(row))

    def get_rating(
        self,
        user_id: int,
        movie_id: int,
    ) -> UserRating | None:
        """Retrieve a personal movie rating."""

        validate_identifier(user_id)
        validate_identifier(movie_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            row = connection.execute("""
                SELECT * FROM ratings
                WHERE user_id = ? AND movie_id = ?
            """, (user_id, movie_id)).fetchone()

            return UserRating(**dict(row)) if row else None

    def get_ratings(self, user_id: int) -> list[UserRating]:
        """Retrieve all personal movie ratings."""

        validate_identifier(user_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            rows = connection.execute("""
                SELECT * FROM ratings
                WHERE user_id = ?
                ORDER BY updated_at DESC, movie_id ASC
            """, (user_id,)).fetchall()

            return [UserRating(**dict(row)) for row in rows]

    def delete_rating(
        self,
        user_id: int,
        movie_id: int,
    ) -> bool:
        """Remove a personal movie rating."""

        validate_identifier(user_id)
        validate_identifier(movie_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            cursor = connection.execute("""
                DELETE FROM ratings
                WHERE user_id = ? AND movie_id = ?
            """, (user_id, movie_id))

            return cursor.rowcount > 0

    # 07. PERSONAL MOVIE COLLECTIONS

    @staticmethod
    def _validate_collection(collection: str) -> None:
        """Restrict dynamic table names to supported collections."""

        if collection not in ("favorites", "watchlist"):
            raise UserValidationError("Invalid movie collection.")

    def _add_movie(
        self,
        collection: str,
        user_id: int,
        movie_id: int,
    ) -> UserMovieEntry:
        """Add a movie to a personal collection."""

        self._validate_collection(collection)
        validate_identifier(user_id)
        validate_identifier(movie_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            connection.execute(f"""
                INSERT INTO {collection} (
                    user_id, movie_id, created_at
                )
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, movie_id) DO NOTHING
            """, (user_id, movie_id, _utc_now()))

            row = connection.execute(f"""
                SELECT * FROM {collection}
                WHERE user_id = ? AND movie_id = ?
            """, (user_id, movie_id)).fetchone()

            return UserMovieEntry(**dict(row))

    def _get_movies(
        self,
        collection: str,
        user_id: int,
    ) -> list[UserMovieEntry]:
        """Retrieve a personal movie collection."""

        self._validate_collection(collection)
        validate_identifier(user_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            rows = connection.execute(f"""
                SELECT * FROM {collection}
                WHERE user_id = ?
                ORDER BY created_at DESC, movie_id ASC
            """, (user_id,)).fetchall()

            return [
                UserMovieEntry(**dict(row))
                for row in rows
            ]

    def _remove_movie(
        self,
        collection: str,
        user_id: int,
        movie_id: int,
    ) -> bool:
        """Remove a movie from a personal collection."""

        self._validate_collection(collection)
        validate_identifier(user_id)
        validate_identifier(movie_id)

        with self._connection() as connection:
            self._require_user(connection, user_id)

            cursor = connection.execute(f"""
                DELETE FROM {collection}
                WHERE user_id = ? AND movie_id = ?
            """, (user_id, movie_id))

            return cursor.rowcount > 0

    # 08. FAVORITES

    def add_favorite(
        self, user_id: int, movie_id: int
    ) -> UserMovieEntry:
        return self._add_movie("favorites", user_id, movie_id)

    def get_favorites(self, user_id: int) -> list[UserMovieEntry]:
        return self._get_movies("favorites", user_id)

    def remove_favorite(self, user_id: int, movie_id: int) -> bool:
        return self._remove_movie("favorites", user_id, movie_id)

    # 09. WATCHLIST

    def add_watchlist_movie(
        self, user_id: int, movie_id: int
    ) -> UserMovieEntry:
        return self._add_movie("watchlist", user_id, movie_id)

    def get_watchlist(self, user_id: int) -> list[UserMovieEntry]:
        return self._get_movies("watchlist", user_id)

    def remove_watchlist_movie(
        self, user_id: int, movie_id: int
    ) -> bool:
        return self._remove_movie("watchlist", user_id, movie_id)
