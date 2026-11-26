
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""SQLite database schema and connection management."""

import sqlite3
from pathlib import Path


# ============================================================
# 01. DATABASE SCHEMA
# ============================================================

DATABASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    original_title TEXT NOT NULL,
    release_year INTEGER
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS genres (
    genre_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS movie_genres (
    movie_id INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,

    PRIMARY KEY (movie_id, genre_id),

    FOREIGN KEY (movie_id)
        REFERENCES movies(movie_id),

    FOREIGN KEY (genre_id)
        REFERENCES genres(genre_id)
);

CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL,
    rating REAL NOT NULL,
    rated_at TEXT NOT NULL,

    PRIMARY KEY (user_id, movie_id),

    CHECK (
        rating IN (
            0.5, 1.0, 1.5, 2.0, 2.5,
            3.0, 3.5, 4.0, 4.5, 5.0
        )
    ),

    FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    FOREIGN KEY (movie_id)
        REFERENCES movies(movie_id)
);

CREATE TABLE IF NOT EXISTS tags (
    tag_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL,
    tag TEXT NOT NULL,
    original_tag TEXT NOT NULL,
    tagged_at TEXT NOT NULL,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    FOREIGN KEY (movie_id)
        REFERENCES movies(movie_id)
);

CREATE TABLE IF NOT EXISTS links (
    movie_id INTEGER PRIMARY KEY,
    imdb_id TEXT NOT NULL,
    tmdb_id INTEGER,

    CHECK (tmdb_id IS NULL OR tmdb_id > 0),

    FOREIGN KEY (movie_id)
        REFERENCES movies(movie_id)
);
"""


# ============================================================
# 02. DATABASE INDEXES
# ============================================================

DATABASE_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_movies_title
ON movies(title COLLATE NOCASE);

CREATE INDEX IF NOT EXISTS idx_movies_release_year
ON movies(release_year);

CREATE INDEX IF NOT EXISTS idx_ratings_movie_id
ON ratings(movie_id);

CREATE INDEX IF NOT EXISTS idx_tags_movie_id
ON tags(movie_id);

CREATE INDEX IF NOT EXISTS idx_tags_user_id
ON tags(user_id);

CREATE INDEX IF NOT EXISTS idx_tags_tag
ON tags(tag);

CREATE INDEX IF NOT EXISTS idx_movie_genres_genre_id
ON movie_genres(genre_id);

CREATE INDEX IF NOT EXISTS idx_links_imdb_id
ON links(imdb_id);

CREATE INDEX IF NOT EXISTS idx_links_tmdb_id
ON links(tmdb_id);
"""


# ============================================================
# 03. DATABASE CONNECTION
# ============================================================

def get_connection(
    database_path: str | Path
) -> sqlite3.Connection:
    """Create a SQLite connection with integrity enforcement."""

    connection = sqlite3.connect(str(database_path))

    # Enable dictionary-like access to query results
    connection.row_factory = sqlite3.Row

    # Enable foreign key constraints
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ============================================================
# 04. DATABASE INITIALIZATION
# ============================================================

def initialize_database(
    database_path: str | Path
) -> Path:
    """Initialize the Frameo database schema and indexes."""

    database_path = Path(database_path)

    # Create the database directory if necessary
    database_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = get_connection(database_path)

    try:
        # Create database tables
        connection.executescript(DATABASE_SCHEMA)

        # Create database indexes
        connection.executescript(DATABASE_INDEXES)

        connection.commit()

    finally:
        connection.close()

    return database_path
