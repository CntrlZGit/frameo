
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for the data cleaning module."""

import pandas as pd

from frameo.pipeline.cleaning import (
    clean_movies,
    clean_ratings,
    clean_tags,
    clean_links,
)

def test_clean_movies_extracts_release_year():
    """Verify that release years are extracted correctly."""

    raw_movies = pd.DataFrame({
        "movieId": [1],
        "title": ["Toy Story (1995)"],
        "genres": ["Adventure|Animation|Comedy"]
    })

    result = clean_movies(raw_movies)

    assert result.loc[0, "release_year"] == 1995
    assert result.loc[0, "title"] == "Toy Story"


def test_clean_movies_preserves_original_title():
    """Verify that original titles are preserved."""

    raw_movies = pd.DataFrame({
        "movieId": [1],
        "title": ["Toy Story (1995)"],
        "genres": ["Animation"]
    })

    result = clean_movies(raw_movies)

    assert result.loc[0, "original_title"] == "Toy Story (1995)"


def test_clean_movies_handles_missing_year():
    """Verify that movies without release years are preserved."""

    raw_movies = pd.DataFrame({
        "movieId": [2],
        "title": ["Unknown Movie"],
        "genres": ["Drama"]
    })

    result = clean_movies(raw_movies)

    assert pd.isna(result.loc[0, "release_year"])
    assert len(result) == 1


def test_clean_movies_handles_missing_genres():
    """Verify that missing genres are normalized."""

    raw_movies = pd.DataFrame({
        "movieId": [3],
        "title": ["Unknown Movie (2000)"],
        "genres": ["(no genres listed)"]
    })

    result = clean_movies(raw_movies)

    assert pd.isna(result.loc[0, "genres"])


def test_clean_movies_preserves_input():
    """Verify that the original DataFrame is not modified."""

    raw_movies = pd.DataFrame({
        "movieId": [1],
        "title": ["Toy Story (1995)"],
        "genres": ["Animation"]
    })

    original = raw_movies.copy(deep=True)

    clean_movies(raw_movies)

    pd.testing.assert_frame_equal(raw_movies, original)


def test_clean_ratings_preserves_values():
    """Verify that original rating values are preserved."""

    raw_ratings = pd.DataFrame({
        "userId": [1, 2],
        "movieId": [10, 20],
        "rating": [4.5, 3.0],
        "timestamp": [946684800, 946684800]
    })

    result = clean_ratings(raw_ratings)

    assert result["rating"].tolist() == [4.5, 3.0]
    assert len(result) == len(raw_ratings)


def test_clean_ratings_converts_timestamp():
    """Verify that timestamps are converted to UTC."""

    raw_ratings = pd.DataFrame({
        "userId": [1],
        "movieId": [10],
        "rating": [5.0],
        "timestamp": [946684800]
    })

    result = clean_ratings(raw_ratings)

    assert result.loc[0, "rated_at"] == pd.Timestamp(
        "2000-01-01 00:00:00", tz="UTC"
    )


def test_clean_ratings_renames_columns():
    """Verify that output column names are standardized."""

    raw_ratings = pd.DataFrame({
        "userId": [1],
        "movieId": [10],
        "rating": [4.0],
        "timestamp": [946684800]
    })

    result = clean_ratings(raw_ratings)

    assert result.columns.tolist() == [
        "user_id",
        "movie_id",
        "rating",
        "rated_at"
    ]


def test_clean_ratings_preserves_input():
    """Verify that the original ratings are not modified."""

    raw_ratings = pd.DataFrame({
        "userId": [1],
        "movieId": [10],
        "rating": [4.0],
        "timestamp": [946684800]
    })

    original = raw_ratings.copy(deep=True)

    clean_ratings(raw_ratings)

    pd.testing.assert_frame_equal(raw_ratings, original)


def test_clean_tags_normalizes_text():
    """Verify that tags are normalized correctly."""

    raw_tags = pd.DataFrame({
        "userId": [1, 2, 3],
        "movieId": [10, 20, 30],
        "tag": [" Atmospheric ", "SCI-FI", "Dark  Comedy"],
        "timestamp": [946684800] * 3
    })

    result = clean_tags(raw_tags)

    assert result["tag"].tolist() == [
        "atmospheric",
        "sci-fi",
        "dark comedy"
    ]


def test_clean_tags_preserves_original_text():
    """Verify that original tag values are preserved."""

    raw_tags = pd.DataFrame({
        "userId": [1],
        "movieId": [10],
        "tag": ["Highly Quotable"],
        "timestamp": [946684800]
    })

    result = clean_tags(raw_tags)

    assert result.loc[0, "original_tag"] == "Highly Quotable"


def test_clean_tags_converts_timestamp():
    """Verify that tag timestamps are converted to UTC."""

    raw_tags = pd.DataFrame({
        "userId": [1],
        "movieId": [10],
        "tag": ["Drama"],
        "timestamp": [946684800]
    })

    result = clean_tags(raw_tags)

    assert result.loc[0, "tagged_at"] == pd.Timestamp(
        "2000-01-01 00:00:00", tz="UTC"
    )


def test_clean_tags_preserves_input():
    """Verify that the original tags are not modified."""

    raw_tags = pd.DataFrame({
        "userId": [1],
        "movieId": [10],
        "tag": ["Atmospheric"],
        "timestamp": [946684800]
    })

    original = raw_tags.copy(deep=True)

    clean_tags(raw_tags)

    pd.testing.assert_frame_equal(raw_tags, original)


def test_clean_links_formats_imdb_ids():
    """Verify that IMDb identifiers are formatted correctly."""

    raw_links = pd.DataFrame({
        "movieId": [1, 2],
        "imdbId": [114709, 12345678],
        "tmdbId": [862, 8844]
    })

    result = clean_links(raw_links)

    assert result["imdb_id"].tolist() == [
        "tt0114709",
        "tt12345678"
    ]


def test_clean_links_converts_tmdb_ids():
    """Verify that TMDB identifiers use nullable integers."""

    raw_links = pd.DataFrame({
        "movieId": [1],
        "imdbId": [114709],
        "tmdbId": [862.0]
    })

    result = clean_links(raw_links)

    assert result.loc[0, "tmdb_id"] == 862
    assert str(result["tmdb_id"].dtype) == "Int64"


def test_clean_links_preserves_missing_tmdb_ids():
    """Verify that missing TMDB identifiers are preserved."""

    raw_links = pd.DataFrame({
        "movieId": [1, 2],
        "imdbId": [114709, 113497],
        "tmdbId": [862.0, None]
    })

    result = clean_links(raw_links)

    assert pd.isna(result.loc[1, "tmdb_id"])
    assert len(result) == 2


def test_clean_links_preserves_input():
    """Verify that the original identifiers are not modified."""

    raw_links = pd.DataFrame({
        "movieId": [1],
        "imdbId": [114709],
        "tmdbId": [862.0]
    })

    original = raw_links.copy(deep=True)

    clean_links(raw_links)

    pd.testing.assert_frame_equal(raw_links, original)
