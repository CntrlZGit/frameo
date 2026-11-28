
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Independent SQLite storage for Frameo application users."""

import sqlite3

from pathlib import Path


DEFAULT_USERS_DATABASE_PATH = Path(
    "data/processed/frameo_users.db"
)

SCHEMA_VERSION = 1


# ============================================================
# 01. DATABASE SCHEMA
# ============================================================

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,

    CHECK(length(username) BETWEEN 3 AND 32),
    CHECK(length(password_hash) > 0),
    CHECK(length(display_name) BETWEEN 1 AND 80),
    CHECK(is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,

    CHECK(length(token_hash) = 64),
    CHECK(created_at >= 0),
    CHECK(expires_at > created_at),

    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS preferences (
    user_id INTEGER PRIMARY KEY,
    favorite_genres TEXT NOT NULL DEFAULT '[]',
    excluded_genres TEXT NOT NULL DEFAULT '[]',
    year_from INTEGER,
    year_to INTEGER,
    min_rating REAL,
    updated_at TEXT NOT NULL,

    CHECK(json_valid(favorite_genres)),
    CHECK(json_type(favorite_genres) = 'array'),
    CHECK(json_valid(excluded_genres)),
    CHECK(json_type(excluded_genres) = 'array'),
    CHECK(year_from IS NULL OR year_from BETWEEN 1800 AND 2100),
    CHECK(year_to IS NULL OR year_to BETWEEN 1800 AND 2100),
    CHECK(
        year_from IS NULL
        OR year_to IS NULL
        OR year_from <= year_to
    ),
    CHECK(min_rating IS NULL OR min_rating BETWEEN 0.5 AND 5.0),

    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL,
    rating REAL NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,

    PRIMARY KEY(user_id, movie_id),

    CHECK(movie_id > 0),
    CHECK(rating BETWEEN 0.5 AND 5.0),
    CHECK(rating * 2 = CAST(rating * 2 AS INTEGER)),

    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,

    PRIMARY KEY(user_id, movie_id),

    CHECK(movie_id > 0),

    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS watchlist (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,

    PRIMARY KEY(user_id, movie_id),

    CHECK(movie_id > 0),

    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id
    ON sessions(user_id);

CREATE INDEX IF NOT EXISTS idx_sessions_expires_at
    ON sessions(expires_at);

CREATE INDEX IF NOT EXISTS idx_ratings_user_updated
    ON ratings(user_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_favorites_user_created
    ON favorites(user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_watchlist_user_created
    ON watchlist(user_id, created_at DESC);
"""

EXPECTED_TABLES = frozenset({
    "users",
    "sessions",
    "preferences",
    "ratings",
    "favorites",
    "watchlist",
})


# ============================================================
# 02. DATABASE PATH VALIDATION
# ============================================================

def resolve_database_path(
    database_path: str | Path,
) -> Path:
    """Resolve and validate the user database path."""

    if not isinstance(database_path, (str, Path)):
        raise ValueError("Invalid user database path.")

    if isinstance(database_path, str):
        if not database_path.strip():
            raise ValueError("User database path cannot be empty.")

    path = Path(database_path).expanduser().resolve()

    if path.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}:
        raise ValueError("Invalid user database file extension.")

    if path.is_dir():
        raise ValueError("User database path cannot be a directory.")

    return path


# ============================================================
# 03. DATABASE CONNECTION
# ============================================================

def get_connection(
    database_path: str | Path = DEFAULT_USERS_DATABASE_PATH,
) -> sqlite3.Connection:
    """Open a configured user database connection."""

    path = resolve_database_path(database_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"User database not found: {path}"
        )

    connection = sqlite3.connect(
        f"{path.as_uri()}?mode=rw",
        uri=True,
        timeout=5.0,
    )

    try:
        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")

        return connection

    except BaseException:
        connection.close()
        raise


# ============================================================
# 04. SCHEMA VALIDATION
# ============================================================

def _get_user_tables(
    connection: sqlite3.Connection,
) -> set[str]:
    """Return the names of existing application tables."""

    rows = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
    """).fetchall()

    return {row[0] for row in rows}


def _validate_schema(
    connection: sqlite3.Connection,
) -> None:
    """Verify the expected user database schema version."""

    version = connection.execute(
        "PRAGMA user_version"
    ).fetchone()[0]

    if version != SCHEMA_VERSION:
        raise RuntimeError(
            f"Unsupported user database schema version: {version}"
        )

    existing_tables = _get_user_tables(connection)

    if existing_tables != EXPECTED_TABLES:
        raise RuntimeError(
            "User database contains an unexpected table structure."
        )


# ============================================================
# 05. DATABASE INITIALIZATION
# ============================================================

def initialize_database(
    database_path: str | Path = DEFAULT_USERS_DATABASE_PATH,
) -> Path:
    """Create the user database without deleting existing data."""

    path = resolve_database_path(database_path)

    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(path),
        timeout=5.0,
    )

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")

        version = connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        existing_tables = _get_user_tables(connection)

        if version == SCHEMA_VERSION:
            _validate_schema(connection)

        elif version == 0 and not existing_tables:
            connection.executescript(
                "BEGIN IMMEDIATE;\n"
                + SCHEMA_SQL
                + f"\nPRAGMA user_version = {SCHEMA_VERSION};\n"
                + "COMMIT;"
            )

            _validate_schema(connection)

        else:
            raise RuntimeError(
                "Cannot initialize an incompatible user database."
            )

        connection.execute("PRAGMA journal_mode = WAL")

        return path

    except BaseException:
        if connection.in_transaction:
            connection.rollback()

        raise

    finally:
        connection.close()
