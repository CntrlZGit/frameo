
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Data cleaning and transformation module for MovieLens."""

import pandas as pd


def clean_movies(movies: pd.DataFrame) -> pd.DataFrame:
    """Clean movie titles, release years and genres."""

    # Preserve the original dataset
    df = movies.copy()

    # Preserve original movie titles
    df["original_title"] = df["title"]

    # Extract release years
    df["release_year"] = (
        df["title"]
        .str.extract(r"\((\d{4})\)\s*$", expand=False)
        .astype("Int64")
    )

    # Remove release years from movie titles
    df["title"] = (
        df["title"]
        .str.replace(r"\s*\(\d{4}\)\s*$", "", regex=True)
        .str.strip()
    )

    # Normalize missing genre classifications
    df["genres"] = df["genres"].replace(
        "(no genres listed)", pd.NA
    )

    # Rename the movie identifier
    df = df.rename(columns={"movieId": "movie_id"})

    # Organize the output columns
    return df[
        [
            "movie_id",
            "title",
            "original_title",
            "release_year",
            "genres"
        ]
    ]


def clean_ratings(ratings: pd.DataFrame) -> pd.DataFrame:
    """Clean movie ratings and convert timestamps to UTC."""

    # Preserve the original dataset
    df = ratings.copy()

    # Rename identifier columns
    df = df.rename(columns={
        "userId": "user_id",
        "movieId": "movie_id"
    })

    # Convert Unix timestamps to UTC datetime
    df["rated_at"] = pd.to_datetime(
        df["timestamp"],
        unit="s",
        utc=True
    )

    # Organize the output columns
    return df[
        [
            "user_id",
            "movie_id",
            "rating",
            "rated_at"
        ]
    ]

def clean_tags(tags: pd.DataFrame) -> pd.DataFrame:
    """Clean movie tags and normalize their text."""

    # Preserve the original dataset
    df = tags.copy()

    # Rename identifier columns
    df = df.rename(columns={
        "userId": "user_id",
        "movieId": "movie_id"
    })

    # Preserve original tags
    df["original_tag"] = df["tag"]

    # Normalize tag text
    df["tag"] = (
        df["tag"]
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
    )

    # Convert Unix timestamps to UTC datetime
    df["tagged_at"] = pd.to_datetime(
        df["timestamp"],
        unit="s",
        utc=True
    )

    # Organize the output columns
    return df[
        [
            "user_id",
            "movie_id",
            "tag",
            "original_tag",
            "tagged_at"
        ]
    ]

def clean_links(links: pd.DataFrame) -> pd.DataFrame:
    """Clean external movie identifiers."""

    # Preserve the original dataset
    df = links.copy()

    # Rename identifier columns
    df = df.rename(columns={
        "movieId": "movie_id",
        "imdbId": "imdb_id",
        "tmdbId": "tmdb_id"
    })

    # Format IMDb identifiers
    df["imdb_id"] = (
        "tt" + df["imdb_id"].astype("string").str.zfill(7)
    )

    # Convert TMDB identifiers to nullable integers
    df["tmdb_id"] = df["tmdb_id"].astype("Int64")

    # Organize the output columns
    return df[
        [
            "movie_id",
            "imdb_id",
            "tmdb_id"
        ]
    ]

