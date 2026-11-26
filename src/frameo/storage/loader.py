
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Load processed MovieLens datasets into SQLite."""

from pathlib import Path

import pandas as pd

from frameo.storage.database import (
    get_connection,
    initialize_database,
)
from frameo.pipeline.validation import validate_schema


# ============================================================
# 01. DATA PREPARATION
# ============================================================

def prepare_records(df: pd.DataFrame) -> list[tuple]:
    """Convert DataFrame rows into SQLite-compatible records."""

    prepared = df.astype(object).where(df.notna(), None)

    return [
        tuple(
            value.isoformat()
            if isinstance(value, pd.Timestamp)
            else value
            for value in row
        )
        for row in prepared.itertuples(index=False, name=None)
    ]


def prepare_genres(
    movies: pd.DataFrame
) -> tuple[list[tuple], list[tuple]]:
    """Normalize movie genres into relational records."""

    genre_names = sorted({
        genre.strip()
        for genres in movies["genres"].dropna()
        for genre in genres.split("|")
        if genre.strip()
    })

    genre_ids = {
        name: index
        for index, name in enumerate(genre_names, start=1)
    }

    genre_records = [
        (genre_id, name)
        for name, genre_id in genre_ids.items()
    ]

    movie_genre_records = set()

    for movie_id, genres in movies[
        ["movie_id", "genres"]
    ].itertuples(index=False, name=None):

        if pd.isna(genres):
            continue

        for genre in genres.split("|"):
            genre = genre.strip()

            if genre:
                movie_genre_records.add(
                    (movie_id, genre_ids[genre])
                )

    return genre_records, sorted(movie_genre_records)


# ============================================================
# 02. DATABASE LOADING
# ============================================================

def load_database(
    datasets: dict[str, pd.DataFrame],
    database_path: str | Path
) -> dict[str, int]:
    """Load processed datasets into a relational database."""

    validate_schema(datasets)

    initialize_database(database_path)

    movies = datasets["movies"]
    ratings = datasets["ratings"]
    tags = datasets["tags"]
    links = datasets["links"]

    # Extract unique MovieLens users
    user_ids = sorted(
        set(ratings["user_id"]) |
        set(tags["user_id"])
    )

    user_records = [
        (int(user_id),)
        for user_id in user_ids
    ]

    # Normalize movie genres
    genre_records, movie_genre_records = prepare_genres(
        movies
    )

    connection = get_connection(database_path)

    try:
        with connection:

            # Remove previous records in dependency order
            for table in (
                "movie_genres",
                "ratings",
                "tags",
                "links",
                "genres",
                "users",
                "movies",
            ):
                connection.execute(f"DELETE FROM {table}")

            # Insert movies
            connection.executemany(
                """
                INSERT INTO movies (
                    movie_id, title,
                    original_title, release_year
                )
                VALUES (?, ?, ?, ?)
                """,
                prepare_records(movies[[
                    "movie_id",
                    "title",
                    "original_title",
                    "release_year"
                ]])
            )

            # Insert users
            connection.executemany(
                """
                INSERT INTO users (user_id)
                VALUES (?)
                """,
                user_records
            )

            # Insert genres
            connection.executemany(
                """
                INSERT INTO genres (genre_id, name)
                VALUES (?, ?)
                """,
                genre_records
            )

            # Insert movie-genre relationships
            connection.executemany(
                """
                INSERT INTO movie_genres (
                    movie_id, genre_id
                )
                VALUES (?, ?)
                """,
                movie_genre_records
            )

            # Insert ratings
            connection.executemany(
                """
                INSERT INTO ratings (
                    user_id, movie_id,
                    rating, rated_at
                )
                VALUES (?, ?, ?, ?)
                """,
                prepare_records(ratings[[
                    "user_id",
                    "movie_id",
                    "rating",
                    "rated_at"
                ]])
            )

            # Insert tags
            connection.executemany(
                """
                INSERT INTO tags (
                    user_id, movie_id,
                    tag, original_tag, tagged_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                prepare_records(tags[[
                    "user_id",
                    "movie_id",
                    "tag",
                    "original_tag",
                    "tagged_at"
                ]])
            )

            # Insert external identifiers
            connection.executemany(
                """
                INSERT INTO links (
                    movie_id, imdb_id, tmdb_id
                )
                VALUES (?, ?, ?)
                """,
                prepare_records(links[[
                    "movie_id",
                    "imdb_id",
                    "tmdb_id"
                ]])
            )

            # Verify foreign key integrity
            violations = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise ValueError(
                    "Database foreign key integrity check failed."
                )

            # Count inserted records
            record_counts = {
                table: connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
                for table in (
                    "movies",
                    "users",
                    "genres",
                    "movie_genres",
                    "ratings",
                    "tags",
                    "links",
                )
            }

        return record_counts

    finally:
        connection.close()
