
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Persistent SQLite caching for Gemini-generated movie content."""

import hashlib
import json
import re
import sqlite3
import time

from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterator

from frameo.integrations.gemini.exceptions import (
    GeminiError,
)

from frameo.integrations.gemini.prompts import (
    PromptRequest,
)

from frameo.integrations.gemini.schemas import (
    GeneratedMovieSynopsis,
    validate_text,
    validate_integer,
    validate_boolean,
    validate_choice,
)


# ============================================================
# 01. CACHE CONSTANTS
# ============================================================

DEFAULT_CACHE_PATH = Path(
    "data/processed/gemini_cache.db"
)

DEFAULT_CACHE_TTL = 604800

MAX_CACHE_TTL = 2592000

DEFAULT_DATABASE_TIMEOUT = 10.0

CACHE_SCHEMA_VERSION = 1

MAX_CACHE_PAYLOAD_BYTES = 65536

CACHE_KEY_LENGTH = 64

SUPPORTED_CACHE_TYPES = (
    "synopsis",
)

CACHE_KEY_PATTERN = re.compile(
    r"^[0-9a-f]{64}$"
)


# ============================================================
# 02. DATABASE SCHEMA
# ============================================================

CREATE_CACHE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS gemini_cache (
    cache_key TEXT PRIMARY KEY
        CHECK(length(cache_key) = 64),

    prompt_type TEXT NOT NULL
        CHECK(prompt_type = 'synopsis'),

    model TEXT NOT NULL,

    prompt_version TEXT NOT NULL,

    language TEXT NOT NULL,

    payload TEXT NOT NULL,

    payload_hash TEXT NOT NULL
        CHECK(length(payload_hash) = 64),

    cached_at INTEGER NOT NULL
        CHECK(cached_at >= 0),

    expires_at INTEGER NOT NULL
        CHECK(expires_at > cached_at)
);
"""


CREATE_CACHE_INDEXES_SQL = (
    """
    CREATE INDEX IF NOT EXISTS
        idx_gemini_cache_expires_at
    ON gemini_cache(expires_at);
    """,
    """
    CREATE INDEX IF NOT EXISTS
        idx_gemini_cache_prompt_type
    ON gemini_cache(prompt_type);
    """,
    """
    CREATE INDEX IF NOT EXISTS
        idx_gemini_cache_model
    ON gemini_cache(model);
    """,
)


# ============================================================
# 03. CACHE EXCEPTIONS
# ============================================================

class GeminiCacheError(GeminiError):
    """Base exception for Gemini cache operations."""


class GeminiCacheIntegrityError(GeminiCacheError):
    """Indicate invalid or corrupted cached content."""


class GeminiCacheVersionError(GeminiCacheError):
    """Indicate an unsupported cache database version."""


# ============================================================
# 04. CACHE KEY VALIDATION
# ============================================================

def validate_cache_key(
    cache_key: Any,
) -> str:
    """Validate a lowercase SHA-256 hexadecimal cache key."""

    if not isinstance(cache_key, str):
        raise ValueError(
            "Cache key must be a string."
        )

    if len(cache_key) != CACHE_KEY_LENGTH:
        raise ValueError(
            "Cache key must contain 64 characters."
        )

    if CACHE_KEY_PATTERN.fullmatch(cache_key) is None:
        raise ValueError(
            "Cache key must be a lowercase SHA-256 digest."
        )

    return cache_key


# ============================================================
# 05. CACHE TTL VALIDATION
# ============================================================

def validate_cache_ttl(
    ttl: Any,
) -> int:
    """Validate the lifetime of a cached response."""

    return validate_integer(
        ttl,
        "Cache TTL",
        minimum=1,
        maximum=MAX_CACHE_TTL,
    )


# ============================================================
# 06. DETERMINISTIC JSON SERIALIZATION
# ============================================================

def serialize_cache_payload(
    payload: Any,
) -> str:
    """Serialize a cache payload using deterministic strict JSON."""

    if not isinstance(payload, dict):
        raise ValueError(
            "Cache payload must be a dictionary."
        )

    if any(
        not isinstance(key, str)
        for key in payload
    ):
        raise ValueError(
            "Cache payload must use string keys."
        )

    try:

        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )

        encoded = serialized.encode("utf-8")

    except (
        TypeError,
        ValueError,
        OverflowError,
        RecursionError,
        UnicodeError,
    ):

        raise ValueError(
            "Cache payload must contain valid JSON data."
        ) from None

    if len(encoded) > MAX_CACHE_PAYLOAD_BYTES:

        raise ValueError(
            "Cache payload exceeds its maximum size."
        )

    return serialized


# ============================================================
# 07. PAYLOAD HASHING
# ============================================================

def calculate_payload_hash(
    payload: str,
) -> str:
    """Calculate the SHA-256 digest of a serialized payload."""

    if not isinstance(payload, str):
        raise ValueError(
            "Serialized payload must be a string."
        )

    try:

        encoded = payload.encode("utf-8")

    except UnicodeError:

        raise ValueError(
            "Serialized payload contains invalid Unicode."
        ) from None

    return hashlib.sha256(
        encoded
    ).hexdigest()


# ============================================================
# 08. CACHE ELIGIBILITY
# ============================================================

def is_cacheable_prompt(
    request: PromptRequest,
) -> bool:
    """Determine whether a prompt is eligible for shared caching."""

    if not isinstance(request, PromptRequest):

        raise ValueError(
            "Request must be a PromptRequest instance."
        )

    return (
        request.prompt_type in SUPPORTED_CACHE_TYPES
        and request.response_format == "text"
    )


# ============================================================
# 09. CACHE KEY GENERATION
# ============================================================

def generate_cache_key(
    request: PromptRequest,
    model: str,
    movie_id: int,
) -> str:
    """Generate a deterministic key for a movie generation request."""

    if not is_cacheable_prompt(request):

        raise ValueError(
            "This prompt type is not eligible for shared caching."
        )

    normalized_model = validate_text(
        model,
        "Gemini model",
        max_length=200,
    )

    if any(
        character.isspace()
        for character in normalized_model
    ):

        raise ValueError(
            "Gemini model must not contain whitespace."
        )

    validated_movie_id = validate_integer(
        movie_id,
        "Movie identifier",
        minimum=1,
    )

    key_payload = {
        "cache_schema_version": CACHE_SCHEMA_VERSION,
        "movie_id": validated_movie_id,
        "model": normalized_model,
        "request": request.to_dict(),
    }

    serialized = serialize_cache_payload(
        key_payload
    )

    return calculate_payload_hash(
        serialized
    )


# ============================================================
# 10. CACHE RECORD MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class GeminiCacheEntry:
    """Represent a validated persistent cache entry."""

    cache_key: str

    prompt_type: str

    model: str

    prompt_version: str

    language: str

    synopsis: GeneratedMovieSynopsis

    cached_at: int

    expires_at: int

    def __post_init__(self) -> None:

        validate_cache_key(
            self.cache_key
        )

        object.__setattr__(
            self,
            "prompt_type",
            validate_choice(
                self.prompt_type,
                "Cache prompt type",
                SUPPORTED_CACHE_TYPES,
            ),
        )

        object.__setattr__(
            self,
            "model",
            validate_text(
                self.model,
                "Gemini model",
                max_length=200,
            ),
        )

        object.__setattr__(
            self,
            "prompt_version",
            validate_text(
                self.prompt_version,
                "Prompt version",
                max_length=50,
            ),
        )

        object.__setattr__(
            self,
            "language",
            validate_text(
                self.language,
                "Language",
                max_length=35,
            ),
        )

        validate_integer(
            self.cached_at,
            "Cache creation timestamp",
            minimum=0,
        )

        validate_integer(
            self.expires_at,
            "Cache expiration timestamp",
            minimum=1,
        )

        if self.expires_at <= self.cached_at:

            raise ValueError(
                "Cache expiration must follow creation."
            )

        if not isinstance(
            self.synopsis,
            GeneratedMovieSynopsis,
        ):

            raise ValueError(
                "Cache content must be a GeneratedMovieSynopsis."
            )

        if self.synopsis.metadata.model != self.model:

            raise ValueError(
                "Cache model does not match generation metadata."
            )

        if self.synopsis.metadata.language != self.language:

            raise ValueError(
                "Cache language does not match generation metadata."
            )

    @property
    def ttl(self) -> int:
        """Return the original cache lifetime in seconds."""

        return (
            self.expires_at - self.cached_at
        )

    @property
    def is_expired(self) -> bool:
        """Indicate whether the entry has expired."""

        return int(time.time()) >= self.expires_at

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return {
            "cache_key": self.cache_key,
            "prompt_type": self.prompt_type,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "language": self.language,
            "synopsis": self.synopsis.to_dict(),
            "cached_at": self.cached_at,
            "expires_at": self.expires_at,
            "ttl": self.ttl,
            "is_expired": self.is_expired,
        }


# ============================================================
# 11. CACHE INITIALIZATION
# ============================================================

class GeminiCache:
    """Manage persistent Gemini synopsis caching with SQLite."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_CACHE_PATH,
        ttl: int = DEFAULT_CACHE_TTL,
    ) -> None:

        if not isinstance(
            database_path,
            (str, Path),
        ):

            raise ValueError(
                "Cache database path must be a string or Path."
            )

        if isinstance(database_path, str):

            if not database_path.strip():

                raise ValueError(
                    "Cache database path must not be empty."
                )

        self.database_path = Path(
            database_path
        )

        if str(self.database_path) == ":memory:":

            raise ValueError(
                "Gemini cache requires a persistent database path."
            )

        self.ttl = validate_cache_ttl(
            ttl
        )

        self._initialize_database()

    # ========================================================
    # 12. DATABASE CONNECTION MANAGEMENT
    # ========================================================

    @contextmanager
    def _connect(
        self,
    ) -> Iterator[sqlite3.Connection]:
        """Open a cache connection and manage its transaction."""

        connection = None

        try:

            connection = sqlite3.connect(
                self.database_path,
                timeout=DEFAULT_DATABASE_TIMEOUT,
            )

            connection.row_factory = sqlite3.Row

            connection.execute(
                "PRAGMA busy_timeout = 10000;"
            )

            connection.execute(
                "PRAGMA foreign_keys = ON;"
            )

            yield connection

            connection.commit()

        except sqlite3.Error:

            if connection is not None:

                connection.rollback()

            raise GeminiCacheError(
                "Gemini cache database operation failed."
            ) from None

        finally:

            if connection is not None:

                connection.close()

    # ========================================================
    # 13. DATABASE SCHEMA INITIALIZATION
    # ========================================================
    def _initialize_database(self) -> None:
        """Create and validate the cache database schema."""

        try:

            self.database_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        except OSError:

            raise GeminiCacheError(
                "Unable to create the Gemini cache directory."
            ) from None

        with self._connect() as connection:

            connection.execute(
                "BEGIN IMMEDIATE;"
            )

            current_version = connection.execute(
                "PRAGMA user_version;"
            ).fetchone()[0]

            if current_version not in (
                0,
                CACHE_SCHEMA_VERSION,
            ):

                raise GeminiCacheVersionError(
                    "Unsupported Gemini cache schema version."
                )

            existing_tables = {
                row["name"]
                for row in connection.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                      AND name NOT LIKE 'sqlite_%';
                    """
                )
            }

            if existing_tables - {"gemini_cache"}:

                raise GeminiCacheVersionError(
                    "Database contains unrelated tables."
                )

            if "gemini_cache" in existing_tables:

                self._validate_database_schema(
                    connection
                )

            connection.execute(
                CREATE_CACHE_TABLE_SQL
            )

            for statement in CREATE_CACHE_INDEXES_SQL:

                connection.execute(
                    statement
                )

            connection.execute(
                f"PRAGMA user_version = {CACHE_SCHEMA_VERSION};"
            )

            self._validate_database_schema(
                connection
            )

            connection.commit()

            connection.execute(
                "PRAGMA journal_mode = WAL;"
            )


    def _validate_database_schema(
        self,
        connection: sqlite3.Connection,
    ) -> None:
        """Check that the required cache columns are present."""

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(gemini_cache);"
            )
        }

        expected_columns = {
            "cache_key",
            "prompt_type",
            "model",
            "prompt_version",
            "language",
            "payload",
            "payload_hash",
            "cached_at",
            "expires_at",
        }

        if columns != expected_columns:

            raise GeminiCacheIntegrityError(
                "Gemini cache database schema is invalid."
            )

    # ========================================================
    # 14. REQUEST AND SYNOPSIS CONSISTENCY
    # ========================================================

    def _validate_synopsis_request(
        self,
        request: PromptRequest,
        synopsis: GeneratedMovieSynopsis,
    ) -> None:
        """Ensure the synopsis corresponds to its generation request."""

        if not is_cacheable_prompt(request):

            raise ValueError(
                "Prompt is not eligible for shared caching."
            )

        if not isinstance(
            synopsis,
            GeneratedMovieSynopsis,
        ):

            raise ValueError(
                "Only validated movie synopses can be cached."
            )

        if synopsis.metadata.language != request.language:

            raise ValueError(
                "Synopsis language does not match the request."
            )

        try:

            payload = json.loads(
                request.prompt.rsplit("\n\n", 1)[-1]
            )

            movie = payload["movie"]

            if not isinstance(movie, dict):

                raise ValueError(
                    "Invalid movie context."
                )

            if movie["title"] != synopsis.title:

                raise ValueError(
                    "Synopsis title does not match the request."
                )

            if movie["release_year"] != synopsis.release_year:

                raise ValueError(
                    "Synopsis release year does not match the request."
                )

            if type(payload["spoiler_free"]) is not bool:

                raise ValueError(
                    "Invalid spoiler-free preference."
                )

            if payload["spoiler_free"] != synopsis.spoiler_free:

                raise ValueError(
                    "Synopsis spoiler preference does not match the request."
                )

        except (
            KeyError,
            TypeError,
            AttributeError,
            json.JSONDecodeError,
        ):

            raise ValueError(
                "Synopsis request contains invalid movie context."
            ) from None

    # ========================================================
    # 15. CACHE WRITE OPERATIONS
    # ========================================================

    def set(
        self,
        request: PromptRequest,
        synopsis: GeneratedMovieSynopsis,
        ttl: int | None = None,
    ) -> str:
        """Store a validated movie synopsis and return its cache key."""

        self._validate_synopsis_request(
            request,
            synopsis,
        )

        if synopsis.metadata.is_cached:

            raise ValueError(
                "Cached responses cannot be stored as new generations."
            )

        resolved_ttl = (
            self.ttl
            if ttl is None
            else validate_cache_ttl(ttl)
        )

        cache_key = generate_cache_key(
            request=request,
            model=synopsis.metadata.model,
            movie_id=synopsis.movie_id,
        )

        serialized_payload = serialize_cache_payload(
            synopsis.to_dict()
        )

        payload_hash = calculate_payload_hash(
            serialized_payload
        )

        cached_at = int(
            time.time()
        )

        expires_at = (
            cached_at + resolved_ttl
        )

        with self._connect() as connection:

            connection.execute(
                """
                INSERT INTO gemini_cache (
                    cache_key,
                    prompt_type,
                    model,
                    prompt_version,
                    language,
                    payload,
                    payload_hash,
                    cached_at,
                    expires_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(cache_key)
                DO UPDATE SET
                    prompt_type = excluded.prompt_type,
                    model = excluded.model,
                    prompt_version = excluded.prompt_version,
                    language = excluded.language,
                    payload = excluded.payload,
                    payload_hash = excluded.payload_hash,
                    cached_at = excluded.cached_at,
                    expires_at = excluded.expires_at;
                """,
                (
                    cache_key,
                    request.prompt_type,
                    synopsis.metadata.model,
                    request.version,
                    request.language,
                    serialized_payload,
                    payload_hash,
                    cached_at,
                    expires_at,
                ),
            )

        return cache_key

    # ========================================================
    # 16. CACHE RECORD DESERIALIZATION
    # ========================================================

    def _deserialize_entry(
        self,
        row: sqlite3.Row,
    ) -> GeminiCacheEntry:
        """Validate and reconstruct a stored cache record."""

        try:

            serialized_payload = row["payload"]

            expected_hash = validate_cache_key(
                row["payload_hash"]
            )

            actual_hash = calculate_payload_hash(
                serialized_payload
            )

            if actual_hash != expected_hash:

                raise GeminiCacheIntegrityError(
                    "Cached payload integrity verification failed."
                )

            if (
                len(serialized_payload.encode("utf-8"))
                > MAX_CACHE_PAYLOAD_BYTES
            ):

                raise GeminiCacheIntegrityError(
                    "Cached payload exceeds its maximum size."
                )

            payload = json.loads(
                serialized_payload
            )

            synopsis = GeneratedMovieSynopsis.from_dict(
                payload
            )

            if synopsis.metadata.source != "gemini":

                raise GeminiCacheIntegrityError(
                    "Stored generation source is invalid."
                )

            return GeminiCacheEntry(
                cache_key=row["cache_key"],
                prompt_type=row["prompt_type"],
                model=row["model"],
                prompt_version=row["prompt_version"],
                language=row["language"],
                synopsis=synopsis,
                cached_at=row["cached_at"],
                expires_at=row["expires_at"],
            )

        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            OverflowError,
            RecursionError,
        ):

            raise GeminiCacheIntegrityError(
                "Cached response contains invalid data."
            ) from None

    # ========================================================
    # 17. RAW CACHE READ OPERATIONS
    # ========================================================

    def get_entry(
        self,
        cache_key: str,
        include_expired: bool = False,
    ) -> GeminiCacheEntry | None:
        """Retrieve and validate a stored cache entry."""

        validated_key = validate_cache_key(
            cache_key
        )

        validate_boolean(
            include_expired,
            "Include expired entries",
        )

        with self._connect() as connection:

            row = connection.execute(
                """
                SELECT
                    cache_key,
                    prompt_type,
                    model,
                    prompt_version,
                    language,
                    payload,
                    payload_hash,
                    cached_at,
                    expires_at

                FROM gemini_cache

                WHERE cache_key = ?;
                """,
                (validated_key,),
            ).fetchone()

        if row is None:

            return None

        entry = self._deserialize_entry(
            row
        )

        if entry.is_expired and not include_expired:

            return None

        return entry

    # ========================================================
    # 18. VALIDATED SYNOPSIS RETRIEVAL
    # ========================================================

    def get(
        self,
        request: PromptRequest,
        model: str,
        movie_id: int,
    ) -> GeneratedMovieSynopsis | None:
        """Retrieve an unexpired synopsis for an exact request."""

        if not is_cacheable_prompt(request):

            return None

        cache_key = generate_cache_key(
            request=request,
            model=model,
            movie_id=movie_id,
        )

        entry = self.get_entry(
            cache_key
        )

        if entry is None:

            return None

        try:

            if entry.synopsis.movie_id != movie_id:

                raise ValueError(
                    "Cached movie identifier does not match."
                )

            if entry.model != model.strip():

                raise ValueError(
                    "Cached model does not match."
                )

            if entry.prompt_version != request.version:

                raise ValueError(
                    "Cached prompt version does not match."
                )

            if entry.prompt_type != request.prompt_type:

                raise ValueError(
                    "Cached prompt type does not match."
                )

            if entry.language != request.language:

                raise ValueError(
                    "Cached language does not match."
                )

            self._validate_synopsis_request(
                request,
                entry.synopsis,
            )

        except ValueError:

            raise GeminiCacheIntegrityError(
                "Cached response does not match its request."
            ) from None

        cached_metadata = replace(
            entry.synopsis.metadata,
            source="cache",
        )

        return replace(
            entry.synopsis,
            metadata=cached_metadata,
        )

    # ========================================================
    # 19. CACHE EXISTENCE CHECK
    # ========================================================

    def exists(
        self,
        cache_key: str,
        include_expired: bool = False,
    ) -> bool:
        """Determine whether a validated cache entry exists."""

        return (
            self.get_entry(
                cache_key,
                include_expired=include_expired,
            )
            is not None
        )

    # ========================================================
    # 20. SINGLE ENTRY DELETION
    # ========================================================

    def delete(
        self,
        cache_key: str,
    ) -> bool:
        """Delete a cache entry by its key."""

        validated_key = validate_cache_key(
            cache_key
        )

        with self._connect() as connection:

            cursor = connection.execute(
                """
                DELETE FROM gemini_cache
                WHERE cache_key = ?;
                """,
                (validated_key,),
            )

            deleted = cursor.rowcount > 0

        return deleted

    # ========================================================
    # 21. EXPIRED ENTRY CLEANUP
    # ========================================================

    def delete_expired(self) -> int:
        """Delete all expired cache entries."""

        current_timestamp = int(
            time.time()
        )

        with self._connect() as connection:

            cursor = connection.execute(
                """
                DELETE FROM gemini_cache
                WHERE expires_at <= ?;
                """,
                (current_timestamp,),
            )

            deleted_count = cursor.rowcount

        return deleted_count

    # ========================================================
    # 22. CACHE CLEARING
    # ========================================================

    def clear(self) -> int:
        """Delete all entries from the dedicated Gemini cache."""

        with self._connect() as connection:

            cursor = connection.execute(
                "DELETE FROM gemini_cache;"
            )

            deleted_count = cursor.rowcount

        return deleted_count

    # ========================================================
    # 23. CACHE STATISTICS
    # ========================================================

    def get_stats(self) -> dict[str, Any]:
        """Return persistent cache statistics."""

        current_timestamp = int(
            time.time()
        )

        with self._connect() as connection:

            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_entries,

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

                    COALESCE(
                        SUM(
                            LENGTH(CAST(payload AS BLOB))
                        ),
                        0
                    ) AS payload_bytes,

                    MIN(cached_at) AS oldest_cached_at,

                    MAX(cached_at) AS newest_cached_at

                FROM gemini_cache;
                """,
                (
                    current_timestamp,
                    current_timestamp,
                ),
            ).fetchone()

            model_rows = connection.execute(
                """
                SELECT
                    model,
                    COUNT(*) AS entry_count

                FROM gemini_cache

                GROUP BY model

                ORDER BY model;
                """
            ).fetchall()

            language_rows = connection.execute(
                """
                SELECT
                    language,
                    COUNT(*) AS entry_count

                FROM gemini_cache

                GROUP BY language

                ORDER BY language;
                """
            ).fetchall()

        try:

            database_size_bytes = (
                self.database_path.stat().st_size
            )

            wal_path = Path(
                f"{self.database_path}-wal"
            )

            wal_size_bytes = (
                wal_path.stat().st_size
                if wal_path.exists()
                else 0
            )

        except OSError:

            database_size_bytes = None
            wal_size_bytes = None

        return {
            "database_path": str(self.database_path),
            "schema_version": CACHE_SCHEMA_VERSION,
            "default_ttl": self.ttl,
            "total_entries": row["total_entries"],
            "active_entries": row["active_entries"],
            "expired_entries": row["expired_entries"],
            "payload_bytes": row["payload_bytes"],
            "database_size_bytes": database_size_bytes,
            "wal_size_bytes": wal_size_bytes,
            "oldest_cached_at": row["oldest_cached_at"],
            "newest_cached_at": row["newest_cached_at"],
            "models": {
                item["model"]: item["entry_count"]
                for item in model_rows
            },
            "languages": {
                item["language"]: item["entry_count"]
                for item in language_rows
            },
        }

    # ========================================================
    # 24. DATABASE INTEGRITY VALIDATION
    # ========================================================

    def check_integrity(self) -> bool:
        """Check SQLite integrity and every stored cache payload."""

        with self._connect() as connection:

            integrity_results = connection.execute(
                "PRAGMA integrity_check;"
            ).fetchall()

            if any(
                row[0] != "ok"
                for row in integrity_results
            ):

                return False

            rows = connection.execute(
                """
                SELECT
                    cache_key,
                    prompt_type,
                    model,
                    prompt_version,
                    language,
                    payload,
                    payload_hash,
                    cached_at,
                    expires_at

                FROM gemini_cache;
                """
            )

            for row in rows:

                try:

                    self._deserialize_entry(
                        row
                    )

                except GeminiCacheIntegrityError:

                    return False

        return True
