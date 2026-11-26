
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit and integration tests for the SQLite data loader."""

import sqlite3

import pandas as pd
import pytest

from frameo.storage.database import get_connection
from frameo.storage.loader import (
    prepare_records,
    prepare_genres,
    load_database,
)


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def sample_datasets():
    """Create representative processed MovieLens datasets."""

    return {
        "movies": pd.DataFrame({
            "movie_id": [1, 2, 3],
            "title": [
                "Toy Story",
                "Amélie",
                "Unknown Movie"
            ],
            "original_title": [
                "Toy Story (1995)",
                "Amélie (2001)",
                "Unknown Movie"
            ],
            "release_year": pd.Series(
                [1995, 2001, pd.NA],
                dtype="Int64"
            ),
            "genres": [
                "Animation|Comedy",
                "Comedy|Romance",
                pd.NA
            ]
        }),

        "ratings": pd.DataFrame({
            "user_id": [1, 1, 2],
            "movie_id": [1, 2, 1],
            "rating": [4.5, 5.0, 3.5],
            "rated_at": pd.to_datetime(
                [946684800] * 3,
                unit="s",
                utc=True
            )
        }),

        "tags": pd.DataFrame({
            "user_id": [1, 3],
            "movie_id": [1, 2],
            "tag": ["animation", "romantic"],
            "original_tag": ["Animation", "Romantic"],
            "tagged_at": pd.to_datetime(
                [946684800] * 2,
                unit="s",
                utc=True
            )
        }),

        "links": pd.DataFrame({
            "movie_id": [1, 2, 3],
            "imdb_id": [
                "tt0114709",
                "tt0211915",
                "tt1234567"
            ],
            "tmdb_id": pd.Series(
                [862, 194, pd.NA],
                dtype="Int64"
            )
        })
    }


@pytest.fixture
def loaded_database(sample_datasets, tmp_path):
    """Create and populate an isolated SQLite database."""

    database_path = tmp_path / "test_frameo.db"

    load_database(sample_datasets, database_path)

    connection = get_connection(database_path)

    try:
        yield connection
    finally:
        connection.close()


# ============================================================
# 01. RECORD PREPARATION
# ============================================================

def test_prepare_records_returns_tuples():
    """Verify that DataFrames become lists of tuples."""

    df = pd.DataFrame({
        "id": [1, 2],
        "title": ["Movie A", "Movie B"]
    })

    assert prepare_records(df) == [
        (1, "Movie A"),
        (2, "Movie B")
    ]


def test_prepare_records_converts_missing_values():
    """Verify that missing values become Python None."""

    df = pd.DataFrame({
        "value": pd.Series(
            [1, pd.NA],
            dtype="Int64"
        )
    })

    assert prepare_records(df) == [
        (1,),
        (None,)
    ]


def test_prepare_records_converts_timestamps():
    """Verify that timestamps become ISO 8601 strings."""

    df = pd.DataFrame({
        "timestamp": pd.to_datetime(
            [946684800],
            unit="s",
            utc=True
        )
    })

    assert prepare_records(df) == [
        ("2000-01-01T00:00:00+00:00",)
    ]


def test_prepare_records_handles_empty_dataframe():
    """Verify that empty DataFrames produce no records."""

    df = pd.DataFrame(columns=["movie_id", "title"])

    assert prepare_records(df) == []


def test_prepare_records_preserves_input():
    """Verify that record preparation does not modify input."""

    df = pd.DataFrame({
        "value": pd.Series(
            [1, pd.NA],
            dtype="Int64"
        )
    })

    original = df.copy(deep=True)

    prepare_records(df)

    pd.testing.assert_frame_equal(df, original)


# ============================================================
# 02. GENRE NORMALIZATION
# ============================================================

def test_prepare_genres_extracts_unique_genres(sample_datasets):
    """Verify that unique genres are extracted."""

    genres, _ = prepare_genres(sample_datasets["movies"])

    assert genres == [
        (1, "Animation"),
        (2, "Comedy"),
        (3, "Romance")
    ]


def test_prepare_genres_creates_relationships(sample_datasets):
    """Verify that movie-genre relationships are correct."""

    _, relationships = prepare_genres(
        sample_datasets["movies"]
    )

    assert relationships == [
        (1, 1),
        (1, 2),
        (2, 2),
        (2, 3)
    ]


def test_prepare_genres_ignores_missing_values():
    """Verify that missing genres create no relationships."""

    movies = pd.DataFrame({
        "movie_id": [1, 2],
        "genres": [pd.NA, None]
    })

    genres, relationships = prepare_genres(movies)

    assert genres == []
    assert relationships == []


def test_prepare_genres_removes_duplicate_relationships():
    """Verify that repeated genres do not create duplicates."""

    movies = pd.DataFrame({
        "movie_id": [1],
        "genres": ["Comedy|Comedy|Comedy"]
    })

    genres, relationships = prepare_genres(movies)

    assert genres == [(1, "Comedy")]
    assert relationships == [(1, 1)]


def test_prepare_genres_strips_whitespace():
    """Verify that genre names are stripped of whitespace."""

    movies = pd.DataFrame({
        "movie_id": [1],
        "genres": [" Comedy | Romance "]
    })

    genres, relationships = prepare_genres(movies)

    assert genres == [
        (1, "Comedy"),
        (2, "Romance")
    ]

    assert relationships == [(1, 1), (1, 2)]


def test_prepare_genres_ignores_empty_genres():
    """Verify that empty genre values are ignored."""

    movies = pd.DataFrame({
        "movie_id": [1],
        "genres": ["Comedy|| |"]
    })

    genres, relationships = prepare_genres(movies)

    assert genres == [(1, "Comedy")]
    assert relationships == [(1, 1)]


# ============================================================
# 03. DATABASE LOADING
# ============================================================

def test_load_database_creates_file(sample_datasets, tmp_path):
    """Verify that loading creates a SQLite database."""

    path = tmp_path / "frameo.db"

    load_database(sample_datasets, path)

    assert path.is_file()


def test_load_database_returns_record_counts(
    sample_datasets, tmp_path
):
    """Verify that all expected records are loaded."""

    result = load_database(
        sample_datasets,
        tmp_path / "frameo.db"
    )

    assert result == {
        "movies": 3,
        "users": 3,
        "genres": 3,
        "movie_genres": 4,
        "ratings": 3,
        "tags": 2,
        "links": 3
    }


@pytest.mark.parametrize(
    "table, expected_count",
    [
        ("movies", 3),
        ("users", 3),
        ("genres", 3),
        ("movie_genres", 4),
        ("ratings", 3),
        ("tags", 2),
        ("links", 3)
    ]
)
def test_load_database_preserves_record_counts(
    loaded_database, table, expected_count
):
    """Verify the actual number of records in every table."""

    count = loaded_database.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]

    assert count == expected_count


def test_load_database_extracts_users_from_ratings_and_tags(
    loaded_database
):
    """Verify that users from both datasets are included."""

    rows = loaded_database.execute(
        "SELECT user_id FROM users ORDER BY user_id"
    ).fetchall()

    assert [row["user_id"] for row in rows] == [1, 2, 3]


# ============================================================
# 04. DATA INTEGRITY
# ============================================================

def test_load_database_preserves_unicode(loaded_database):
    """Verify that international characters are preserved."""

    row = loaded_database.execute(
        "SELECT title FROM movies WHERE movie_id = ?",
        (2,)
    ).fetchone()

    assert row["title"] == "Amélie"


def test_load_database_preserves_missing_release_year(
    loaded_database
):
    """Verify that unknown release years become SQL NULL."""

    row = loaded_database.execute(
        """
        SELECT release_year FROM movies
        WHERE movie_id = ?
        """,
        (3,)
    ).fetchone()

    assert row["release_year"] is None


def test_load_database_preserves_missing_tmdb_id(
    loaded_database
):
    """Verify that unknown TMDB identifiers become SQL NULL."""

    row = loaded_database.execute(
        "SELECT tmdb_id FROM links WHERE movie_id = ?",
        (3,)
    ).fetchone()

    assert row["tmdb_id"] is None


def test_load_database_preserves_ratings(loaded_database):
    """Verify that rating values are preserved."""

    row = loaded_database.execute(
        """
        SELECT rating FROM ratings
        WHERE user_id = ? AND movie_id = ?
        """,
        (1, 1)
    ).fetchone()

    assert row["rating"] == 4.5


def test_load_database_preserves_timestamps(loaded_database):
    """Verify that timestamps are stored in ISO 8601 format."""

    row = loaded_database.execute(
        """
        SELECT rated_at FROM ratings
        WHERE user_id = ? AND movie_id = ?
        """,
        (1, 1)
    ).fetchone()

    assert row["rated_at"] == "2000-01-01T00:00:00+00:00"


def test_load_database_preserves_original_tags(loaded_database):
    """Verify that normalized and original tags are preserved."""

    row = loaded_database.execute(
        """
        SELECT tag, original_tag FROM tags
        WHERE movie_id = ?
        """,
        (1,)
    ).fetchone()

    assert row["tag"] == "animation"
    assert row["original_tag"] == "Animation"


def test_load_database_preserves_external_ids(loaded_database):
    """Verify that external identifiers are preserved."""

    row = loaded_database.execute(
        """
        SELECT imdb_id, tmdb_id FROM links
        WHERE movie_id = ?
        """,
        (1,)
    ).fetchone()

    assert row["imdb_id"] == "tt0114709"
    assert row["tmdb_id"] == 862


def test_load_database_preserves_genre_relationships(
    loaded_database
):
    """Verify that movie genres can be retrieved through joins."""

    rows = loaded_database.execute(
        """
        SELECT genres.name
        FROM movie_genres
        JOIN genres
            ON movie_genres.genre_id = genres.genre_id
        WHERE movie_genres.movie_id = ?
        ORDER BY genres.name
        """,
        (1,)
    ).fetchall()

    assert [row["name"] for row in rows] == [
        "Animation",
        "Comedy"
    ]


def test_load_database_passes_integrity_check(loaded_database):
    """Verify SQLite structural integrity."""

    result = loaded_database.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    assert result == "ok"


def test_load_database_has_no_foreign_key_violations(
    loaded_database
):
    """Verify that all foreign key relationships are valid."""

    violations = loaded_database.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    assert violations == []


# ============================================================
# 05. ERROR HANDLING
# ============================================================

@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_load_database_rejects_missing_datasets(
    sample_datasets, tmp_path, dataset
):
    """Verify that incomplete dataset collections are rejected."""

    del sample_datasets[dataset]

    path = tmp_path / "frameo.db"

    with pytest.raises(ValueError, match="Missing dataset"):
        load_database(sample_datasets, path)

    assert not path.exists()


def test_load_database_rejects_invalid_ratings(
    sample_datasets, tmp_path
):
    """Verify that invalid ratings violate SQLite constraints."""

    sample_datasets["ratings"].loc[0, "rating"] = 9.0

    with pytest.raises(sqlite3.IntegrityError):
        load_database(
            sample_datasets,
            tmp_path / "frameo.db"
        )


def test_load_database_rejects_invalid_movie_references(
    sample_datasets, tmp_path
):
    """Verify that invalid movie references are rejected."""

    sample_datasets["ratings"].loc[0, "movie_id"] = 999

    with pytest.raises(sqlite3.IntegrityError):
        load_database(
            sample_datasets,
            tmp_path / "frameo.db"
        )


def test_load_database_rejects_duplicate_movies(
    sample_datasets, tmp_path
):
    """Verify that duplicate movie identifiers are rejected."""

    sample_datasets["movies"] = pd.concat(
        [
            sample_datasets["movies"],
            sample_datasets["movies"].iloc[[0]]
        ],
        ignore_index=True
    )

    with pytest.raises(sqlite3.IntegrityError):
        load_database(
            sample_datasets,
            tmp_path / "frameo.db"
        )


# ============================================================
# 06. TRANSACTIONS AND REPRODUCIBILITY
# ============================================================

def test_load_database_is_idempotent(
    sample_datasets, tmp_path
):
    """Verify that repeated loads do not duplicate records."""

    path = tmp_path / "frameo.db"

    first = load_database(sample_datasets, path)
    second = load_database(sample_datasets, path)

    assert first == second


def test_load_database_updates_existing_records(
    sample_datasets, tmp_path
):
    """Verify that repeated loads replace existing data."""

    path = tmp_path / "frameo.db"

    load_database(sample_datasets, path)

    sample_datasets["ratings"].loc[0, "rating"] = 2.5

    load_database(sample_datasets, path)

    connection = get_connection(path)

    try:
        row = connection.execute(
            """
            SELECT rating FROM ratings
            WHERE user_id = ? AND movie_id = ?
            """,
            (1, 1)
        ).fetchone()

        assert row["rating"] == 2.5
    finally:
        connection.close()


def test_load_database_rolls_back_failed_reload(
    sample_datasets, tmp_path
):
    """Verify that failed reloads preserve existing records."""

    path = tmp_path / "frameo.db"

    load_database(sample_datasets, path)

    sample_datasets["movies"].loc[0, "title"] = "Modified"
    sample_datasets["ratings"].loc[0, "rating"] = 10.0

    with pytest.raises(sqlite3.IntegrityError):
        load_database(sample_datasets, path)

    connection = get_connection(path)

    try:
        movie = connection.execute(
            "SELECT title FROM movies WHERE movie_id = ?",
            (1,)
        ).fetchone()

        rating = connection.execute(
            """
            SELECT rating FROM ratings
            WHERE user_id = ? AND movie_id = ?
            """,
            (1, 1)
        ).fetchone()

        assert movie["title"] == "Toy Story"
        assert rating["rating"] == 4.5

    finally:
        connection.close()


def test_load_database_rolls_back_failed_initial_load(
    sample_datasets, tmp_path
):
    """Verify that failed initial loads leave no partial data."""

    path = tmp_path / "frameo.db"

    sample_datasets["ratings"].loc[0, "rating"] = 10.0

    with pytest.raises(sqlite3.IntegrityError):
        load_database(sample_datasets, path)

    connection = get_connection(path)

    try:
        for table in (
            "movies",
            "users",
            "genres",
            "movie_genres",
            "ratings",
            "tags",
            "links"
        ):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 0

    finally:
        connection.close()


def test_load_database_preserves_input_data(
    sample_datasets, tmp_path
):
    """Verify that loading does not modify input DataFrames."""

    original = {
        name: df.copy(deep=True)
        for name, df in sample_datasets.items()
    }

    load_database(
        sample_datasets,
        tmp_path / "frameo.db"
    )

    for name in original:
        pd.testing.assert_frame_equal(
            original[name],
            sample_datasets[name]
        )
