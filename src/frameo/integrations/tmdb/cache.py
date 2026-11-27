
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Persistent SQLite cache for TMDB movie metadata."""

import json
import math
import sqlite3
import time

from contextlib import contextmanager
from pathlib import Path

from frameo.integrations.tmdb.normalization import (
    normalize_movie_metadata,
)

from frameo.integrations.tmdb.exceptions import (
    TMDBResponseError,
)

from frameo.integrations.tmdb.schemas import (
    TMDBMovieMetadata,
)


# ============================================================
# 01. CACHE CONFIGURATION
# ============================================================

DEFAULT_CACHE_PATH = Path(
    "data/processed/tmdb_cache.db"
)

DEFAULT_TTL_SECONDS = 7 * 24 * 60 * 60

DEFAULT_LANGUAGE = "en-US"

DEFAULT_DATABASE_TIMEOUT = 10.0


# ============================================================
# 02. CACHE DATABASE SCHEMA
# ============================================================

CACHE_SCHEMA = """
CREATE TABLE IF NOT EXISTS tmdb_movie_cache (
    tmdb_id INTEGER NOT NULL CHECK (tmdb_id > 0),
    language TEXT NOT NULL,
    payload TEXT NOT NULL,
    cached_at REAL NOT NULL,
    expires_at REAL NOT NULL,

    PRIMARY KEY (tmdb_id, language),

    CHECK (length(language) > 0),
    CHECK (expires_at > cached_at)
);

CREATE INDEX IF NOT EXISTS idx_tmdb_cache_expiration
ON tmdb_movie_cache (expires_at);
"""


# ============================================================
# 03. CACHE EXCEPTIONS
# ============================================================

class TMDBCacheError(Exception):
    """Represent a TMDB cache storage error."""


# ============================================================
# 04. SQLITE CACHE IMPLEMENTATION
# ============================================================

class TMDBCache:
    """Store and retrieve validated TMDB movie metadata."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_CACHE_PATH,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
    ):
        """Initialize a persistent metadata cache."""

        self._validate_ttl(ttl_seconds)

        if not isinstance(database_path, (str, Path)):
            raise ValueError(
                "Cache database path must be a string or Path."
            )

        if isinstance(database_path, str):
            if not database_path.strip():
                raise ValueError(
                    "Cache database path must not be empty."
                )

        if str(database_path) == ":memory:":
            raise ValueError(
                "The cache requires a persistent database path."
            )

        self.database_path = Path(database_path)
        self.ttl_seconds = ttl_seconds

        self._initialize_database()

    # ========================================================
    # 05. INPUT VALIDATION
    # ========================================================

    @staticmethod
    def _validate_ttl(
        ttl_seconds: int,
    ) -> None:
        """Validate the cache expiration interval."""

        if type(ttl_seconds) is not int or ttl_seconds <= 0:
            raise ValueError(
                "Cache TTL must be a positive integer."
            )

        try:
            finite = math.isfinite(float(ttl_seconds))

        except OverflowError:
            finite = False

        if not finite:
            raise ValueError(
                "Cache TTL must be finite."
            )

    @staticmethod
    def _validate_movie_id(
        tmdb_id: int,
    ) -> None:
        """Validate a SQLite-compatible TMDB identifier."""

        if (
            type(tmdb_id) is not int
            or tmdb_id <= 0
            or tmdb_id > 2**63 - 1
        ):
            raise ValueError(
                "TMDB ID must be a positive SQLite-compatible integer."
            )

    @staticmethod
    def _normalize_language(
        language: str,
    ) -> str:
        """Normalize the language used in cache keys."""

        if not isinstance(language, str):
            raise ValueError(
                "Language must be a nonempty string."
            )

        language = language.strip()

        if not language:
            raise ValueError(
                "Language must be a nonempty string."
            )

        return language

    # ========================================================
    # 06. DATABASE CONNECTION
    # ========================================================

    @contextmanager
    def _connection(self):
        """Provide a transactional SQLite connection."""

        connection = None

        try:
            connection = sqlite3.connect(
                self.database_path,
                timeout=DEFAULT_DATABASE_TIMEOUT,
            )

            connection.row_factory = sqlite3.Row

            with connection:
                yield connection

        except sqlite3.Error:
            raise TMDBCacheError(
                "A TMDB cache database operation failed."
            ) from None

        finally:
            if connection is not None:
                connection.close()

    def _initialize_database(self) -> None:
        """Create the cache database and required indexes."""

        try:
            self.database_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        except OSError:
            raise TMDBCacheError(
                "Unable to create the cache database directory."
            ) from None

        with self._connection() as connection:
            connection.execute(
                "PRAGMA journal_mode = WAL"
            )

            connection.executescript(
                CACHE_SCHEMA
            )

    # ========================================================
    # 07. CACHE STORAGE
    # ========================================================

    def set(
        self,
        tmdb_id: int,
        data: dict,
        language: str = DEFAULT_LANGUAGE,
        ttl_seconds: int | None = None,
    ) -> TMDBMovieMetadata:
        """Validate and store a raw TMDB movie response."""

        self._validate_movie_id(tmdb_id)

        language = self._normalize_language(
            language
        )

        ttl = (
            self.ttl_seconds
            if ttl_seconds is None
            else ttl_seconds
        )

        self._validate_ttl(ttl)

        # Validate the response before writing anything.
        metadata = normalize_movie_metadata(
            data,
            language=language,
            expected_tmdb_id=tmdb_id,
        )

        try:
            payload = json.dumps(
                data,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )

            # Validate UTF-8 compatibility before SQLite storage.
            payload.encode("utf-8")

        except (
            TypeError,
            ValueError,
            OverflowError,
            RecursionError,
            UnicodeError,
        ):
            raise TMDBCacheError(
                "TMDB metadata could not be serialized."
            ) from None

        cached_at = time.time()

        expires_at = cached_at + ttl

        if (
            not math.isfinite(expires_at)
            or expires_at <= cached_at
        ):
            raise ValueError(
                "Cache expiration timestamp is invalid."
            )

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO tmdb_movie_cache (
                    tmdb_id,
                    language,
                    payload,
                    cached_at,
                    expires_at
                )
                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT (tmdb_id, language)
                DO UPDATE SET
                    payload = excluded.payload,
                    cached_at = excluded.cached_at,
                    expires_at = excluded.expires_at
                """,
                (
                    tmdb_id,
                    language,
                    payload,
                    cached_at,
                    expires_at,
                ),
            )

        return metadata

    # ========================================================
    # 08. CACHE RETRIEVAL
    # ========================================================

    def get_raw(
        self,
        tmdb_id: int,
        language: str = DEFAULT_LANGUAGE,
        allow_expired: bool = False,
    ) -> dict | None:
        """Retrieve a cached raw TMDB response."""

        self._validate_movie_id(tmdb_id)

        language = self._normalize_language(
            language
        )

        if type(allow_expired) is not bool:
            raise ValueError(
                "Allow expired must be a boolean."
            )

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT
                    payload,
                    expires_at
                FROM tmdb_movie_cache
                WHERE tmdb_id = ?
                  AND language = ?
                """,
                (
                    tmdb_id,
                    language,
                ),
            ).fetchone()

        if row is None:
            return None

        if (
            not allow_expired
            and row["expires_at"] <= time.time()
        ):
            return None

        try:
            payload = json.loads(
                row["payload"]
            )

        except (
            ValueError,
            TypeError,
            RecursionError,
        ):
            raise TMDBCacheError(
                "Cached TMDB metadata contains invalid JSON."
            ) from None

        if not isinstance(payload, dict):
            raise TMDBCacheError(
                "Cached TMDB metadata must contain a JSON object."
            )

        return payload

    def get(
        self,
        tmdb_id: int,
        language: str = DEFAULT_LANGUAGE,
        allow_expired: bool = False,
    ) -> TMDBMovieMetadata | None:
        """Retrieve normalized movie metadata from the cache."""

        data = self.get_raw(
            tmdb_id=tmdb_id,
            language=language,
            allow_expired=allow_expired,
        )

        if data is None:
            return None

        try:
            return normalize_movie_metadata(
                data,
                language=language,
                expected_tmdb_id=tmdb_id,
            )

        except TMDBResponseError:
            raise TMDBCacheError(
                "Cached TMDB metadata failed validation."
            ) from None

    # ========================================================
    # 09. CACHE EXISTENCE
    # ========================================================

    def exists(
        self,
        tmdb_id: int,
        language: str = DEFAULT_LANGUAGE,
        allow_expired: bool = False,
    ) -> bool:
        """Check whether usable cached metadata exists."""

        return self.get(
            tmdb_id=tmdb_id,
            language=language,
            allow_expired=allow_expired,
        ) is not None

    # ========================================================
    # 10. CACHE INVALIDATION
    # ========================================================

    def delete(
        self,
        tmdb_id: int,
        language: str = DEFAULT_LANGUAGE,
    ) -> bool:
        """Remove one cached movie and language combination."""

        self._validate_movie_id(tmdb_id)

        language = self._normalize_language(
            language
        )

        with self._connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM tmdb_movie_cache
                WHERE tmdb_id = ?
                  AND language = ?
                """,
                (
                    tmdb_id,
                    language,
                ),
            )

            deleted = cursor.rowcount

        return deleted > 0

    def delete_expired(self) -> int:
        """Remove all expired cache entries."""

        current_time = time.time()

        with self._connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM tmdb_movie_cache
                WHERE expires_at <= ?
                """,
                (current_time,),
            )

            deleted = cursor.rowcount

        return deleted

    def clear(self) -> int:
        """Remove all cached movie metadata."""

        with self._connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM tmdb_movie_cache
                """
            )

            deleted = cursor.rowcount

        return deleted

    # ========================================================
    # 11. CACHE STATISTICS
    # ========================================================

    def get_stats(self) -> dict:
        """Return cache storage and expiration statistics."""

        current_time = time.time()

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_entries,

                    COUNT(DISTINCT tmdb_id)
                        AS unique_movies,

                    COUNT(DISTINCT language)
                        AS unique_languages,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN expires_at > ?
                                THEN 1
                                ELSE 0
                            END
                        ),
                        0
                    ) AS active_entries,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN expires_at <= ?
                                THEN 1
                                ELSE 0
                            END
                        ),
                        0
                    ) AS expired_entries,

                    MIN(cached_at)
                        AS oldest_cached_at,

                    MAX(cached_at)
                        AS newest_cached_at

                FROM tmdb_movie_cache
                """,
                (
                    current_time,
                    current_time,
                ),
            ).fetchone()

        return {
            "database_path": str(
                self.database_path
            ),
            "ttl_seconds": self.ttl_seconds,
            "total_entries": row["total_entries"],
            "unique_movies": row["unique_movies"],
            "unique_languages": row["unique_languages"],
            "active_entries": row["active_entries"],
            "expired_entries": row["expired_entries"],
            "oldest_cached_at": row["oldest_cached_at"],
            "newest_cached_at": row["newest_cached_at"],
        }
