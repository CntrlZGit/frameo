
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for the SQLite database module."""

import sqlite3

import pytest

from frameo.storage.database import (
    get_connection,
    initialize_database,
)


EXPECTED_TABLES = {
    "movies",
    "users",
    "genres",
    "movie_genres",
    "ratings",
    "tags",
    "links",
}

EXPECTED_INDEXES = {
    "idx_movies_title",
    "idx_movies_release_year",
    "idx_ratings_movie_id",
    "idx_tags_movie_id",
    "idx_tags_user_id",
    "idx_tags_tag",
    "idx_movie_genres_genre_id",
    "idx_links_imdb_id",
    "idx_links_tmdb_id",
}


# ============================================================
# TEST FIXTURE
# ============================================================

@pytest.fixture
def database(tmp_path):
    """Create an isolated temporary SQLite database."""

    database_path = tmp_path / "test_frameo.db"

    initialize_database(database_path)

    connection = get_connection(database_path)

    try:
        yield connection
    finally:
        connection.close()


# ============================================================
# 01. DATABASE INITIALIZATION
# ============================================================

def test_initialize_database_creates_file(tmp_path):
    """Verify that the SQLite database file is created."""

    path = tmp_path / "frameo.db"

    result = initialize_database(path)

    assert path.is_file()
    assert result == path


def test_initialize_database_creates_parent_directory(tmp_path):
    """Verify that missing parent directories are created."""

    path = tmp_path / "storage" / "frameo.db"

    initialize_database(path)

    assert path.parent.is_dir()
    assert path.is_file()


def test_initialize_database_is_idempotent(tmp_path):
    """Verify that repeated initialization preserves data."""

    path = tmp_path / "frameo.db"

    initialize_database(path)

    connection = get_connection(path)

    try:
        with connection:
            connection.execute(
                "INSERT INTO users (user_id) VALUES (?)",
                (1,)
            )
    finally:
        connection.close()

    initialize_database(path)

    connection = get_connection(path)

    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        assert count == 1
    finally:
        connection.close()


# ============================================================
# 02. TABLE AND INDEX VALIDATION
# ============================================================

@pytest.mark.parametrize("table", sorted(EXPECTED_TABLES))
def test_database_contains_required_tables(database, table):
    """Verify that every required table exists."""

    result = database.execute(
        """
        SELECT name FROM sqlite_master
        WHERE type = ? AND name = ?
        """,
        ("table", table)
    ).fetchone()

    assert result is not None


@pytest.mark.parametrize("index", sorted(EXPECTED_INDEXES))
def test_database_contains_required_indexes(database, index):
    """Verify that every required index exists."""

    result = database.execute(
        """
        SELECT name FROM sqlite_master
        WHERE type = ? AND name = ?
        """,
        ("index", index)
    ).fetchone()

    assert result is not None


def test_database_tables_are_initially_empty(database):
    """Verify that initialization creates no application records."""

    for table in EXPECTED_TABLES:

        count = database.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

        assert count == 0


# ============================================================
# 03. CONNECTION VALIDATION
# ============================================================

def test_connection_enables_foreign_keys(database):
    """Verify that foreign key enforcement is enabled."""

    result = database.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0]

    assert result == 1


def test_connection_uses_row_factory(database):
    """Verify that query results support named column access."""

    row = database.execute(
        "SELECT 1 AS value"
    ).fetchone()

    assert isinstance(row, sqlite3.Row)
    assert row["value"] == 1


def test_database_integrity(database):
    """Verify that the database passes its integrity check."""

    result = database.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    assert result == "ok"


def test_database_has_no_foreign_key_violations(database):
    """Verify that no invalid foreign key relationships exist."""

    violations = database.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    assert violations == []


# ============================================================
# 04. PRIMARY KEY AND UNIQUE CONSTRAINTS
# ============================================================

def test_database_rejects_duplicate_movie_ids(database):
    """Verify that duplicate movie identifiers are rejected."""

    query = """
        INSERT INTO movies (
            movie_id, title, original_title, release_year
        )
        VALUES (?, ?, ?, ?)
    """

    record = (1, "Toy Story", "Toy Story (1995)", 1995)

    database.execute(query, record)

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(query, record)


def test_database_rejects_duplicate_genres(database):
    """Verify that genre names must be unique."""

    database.execute(
        "INSERT INTO genres (name) VALUES (?)",
        ("Comedy",)
    )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO genres (name) VALUES (?)",
            ("Comedy",)
        )


# ============================================================
# 05. FOREIGN KEY CONSTRAINTS
# ============================================================

def test_database_rejects_orphan_ratings(database):
    """Verify that ratings require an existing movie."""

    database.execute(
        "INSERT INTO users (user_id) VALUES (?)",
        (1,)
    )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO ratings (
                user_id, movie_id, rating, rated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (1, 999, 4.5, "2000-01-01T00:00:00+00:00")
        )


def test_database_rejects_orphan_links(database):
    """Verify that external links require an existing movie."""

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO links (movie_id, imdb_id, tmdb_id)
            VALUES (?, ?, ?)
            """,
            (999, "tt0114709", 862)
        )


# ============================================================
# 06. RATING CONSTRAINTS
# ============================================================

@pytest.mark.parametrize(
    "rating",
    [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
)
def test_database_accepts_valid_ratings(database, rating):
    """Verify that every valid rating is accepted."""

    database.execute(
        """
        INSERT INTO movies (
            movie_id, title, original_title
        )
        VALUES (?, ?, ?)
        """,
        (1, "Toy Story", "Toy Story (1995)")
    )

    database.execute(
        "INSERT INTO users (user_id) VALUES (?)",
        (1,)
    )

    database.execute(
        """
        INSERT INTO ratings (
            user_id, movie_id, rating, rated_at
        )
        VALUES (?, ?, ?, ?)
        """,
        (1, 1, rating, "2000-01-01T00:00:00+00:00")
    )

    result = database.execute(
        "SELECT rating FROM ratings"
    ).fetchone()[0]

    assert result == rating


@pytest.mark.parametrize(
    "rating",
    [-1.0, 0.0, 3.7, 5.5, 10.0]
)
def test_database_rejects_invalid_ratings(database, rating):
    """Verify that invalid ratings violate database constraints."""

    database.execute(
        """
        INSERT INTO movies (
            movie_id, title, original_title
        )
        VALUES (?, ?, ?)
        """,
        (1, "Toy Story", "Toy Story (1995)")
    )

    database.execute(
        "INSERT INTO users (user_id) VALUES (?)",
        (1,)
    )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO ratings (
                user_id, movie_id, rating, rated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (1, 1, rating, "2000-01-01T00:00:00+00:00")
        )


# ============================================================
# 07. OPTIONAL AND REQUIRED VALUES
# ============================================================

def test_database_accepts_missing_release_year(database):
    """Verify that unknown release years are permitted."""

    database.execute(
        """
        INSERT INTO movies (
            movie_id, title, original_title, release_year
        )
        VALUES (?, ?, ?, ?)
        """,
        (1, "Unknown Movie", "Unknown Movie", None)
    )

    result = database.execute(
        "SELECT release_year FROM movies"
    ).fetchone()[0]

    assert result is None


def test_database_rejects_missing_title(database):
    """Verify that movie titles cannot be null."""

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO movies (
                movie_id, title, original_title
            )
            VALUES (?, ?, ?)
            """,
            (1, None, "Unknown Movie")
        )


def test_database_accepts_missing_tmdb_id(database):
    """Verify that unknown TMDB identifiers are permitted."""

    database.execute(
        """
        INSERT INTO movies (
            movie_id, title, original_title
        )
        VALUES (?, ?, ?)
        """,
        (1, "Toy Story", "Toy Story (1995)")
    )

    database.execute(
        """
        INSERT INTO links (movie_id, imdb_id, tmdb_id)
        VALUES (?, ?, ?)
        """,
        (1, "tt0114709", None)
    )

    result = database.execute(
        "SELECT tmdb_id FROM links"
    ).fetchone()[0]

    assert result is None


@pytest.mark.parametrize("tmdb_id", [-862, 0])
def test_database_rejects_invalid_tmdb_ids(database, tmdb_id):
    """Verify that nonpositive TMDB identifiers are rejected."""

    database.execute(
        """
        INSERT INTO movies (
            movie_id, title, original_title
        )
        VALUES (?, ?, ?)
        """,
        (1, "Toy Story", "Toy Story (1995)")
    )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO links (movie_id, imdb_id, tmdb_id)
            VALUES (?, ?, ?)
            """,
            (1, "tt0114709", tmdb_id)
        )
