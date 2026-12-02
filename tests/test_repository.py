
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit and integration tests for the movie repository."""

import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from frameo.storage.loader import load_database
from frameo.storage.repository import MovieRepository


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def sample_datasets():
    """Create a representative movie catalog for testing."""

    return {
        "movies": pd.DataFrame({
            "movie_id": [1, 2, 3, 4, 5, 6],
            "title": [
                "Alpha",
                "Beta",
                "Gamma",
                "Delta",
                "Unknown Movie",
                "100% Adventure"
            ],
            "original_title": [
                "Alpha (1995)",
                "Beta (2001)",
                "Gamma (2010)",
                "Delta (2020)",
                "Unknown Movie",
                "100% Adventure (2015)"
            ],
            "release_year": pd.Series(
                [1995, 2001, 2010, 2020, pd.NA, 2015],
                dtype="Int64"
            ),
            "genres": [
                "Action|Sci-Fi",
                "Comedy|Romance",
                "Action|Sci-Fi",
                "Drama",
                pd.NA,
                "Adventure"
            ]
        }),

        "ratings": pd.DataFrame({
            "user_id": [1, 2, 3, 1, 2, 1, 2, 1],
            "movie_id": [1, 1, 1, 2, 2, 3, 3, 4],
            "rating": [
                4.0, 5.0, 4.5,
                3.0, 4.0,
                5.0, 5.0,
                2.0
            ],
            "rated_at": pd.to_datetime(
                [946684800] * 8,
                unit="s",
                utc=True
            )
        }),

        "tags": pd.DataFrame({
            "user_id": [1, 2, 3, 1],
            "movie_id": [1, 1, 1, 2],
            "tag": [
                "space",
                "space",
                "action",
                "romantic"
            ],
            "original_tag": [
                "Space",
                "space",
                "Action",
                "Romantic"
            ],
            "tagged_at": pd.to_datetime(
                [946684800] * 4,
                unit="s",
                utc=True
            )
        }),

        "links": pd.DataFrame({
            "movie_id": [1, 2, 3, 4, 5, 6],
            "imdb_id": [
                "tt0000001",
                "tt0000002",
                "tt0000003",
                "tt0000004",
                "tt0000005",
                "tt0000006"
            ],
            "tmdb_id": pd.Series(
                [101, 102, 103, 104, pd.NA, 106],
                dtype="Int64"
            )
        })
    }


@pytest.fixture
def repository(sample_datasets, tmp_path):
    """Create a repository backed by an isolated database."""

    database_path = tmp_path / "test_frameo.db"

    load_database(sample_datasets, database_path)

    return MovieRepository(database_path)


# ============================================================
# 01. REPOSITORY INITIALIZATION
# ============================================================

def test_repository_initializes(repository):
    """Verify that an existing database can be accessed."""

    assert repository.database_path.is_file()


def test_repository_rejects_missing_database(tmp_path):
    """Verify that missing databases raise an error."""

    path = tmp_path / "missing.db"

    with pytest.raises(
        FileNotFoundError,
        match="Database not found"
    ):
        MovieRepository(path)

    assert not path.exists()


# ============================================================
# 02. MOVIE SEARCH
# ============================================================

def test_search_movies_returns_all_movies(repository):
    """Verify that searching without filters returns the catalog."""

    movies = repository.search_movies()

    assert len(movies) == 6


def test_search_movies_by_exact_title(repository):
    """Verify that movies can be found by title."""

    movies = repository.search_movies(title="Alpha")

    assert len(movies) == 1
    assert movies[0]["movie_id"] == 1


def test_search_movies_by_partial_title(repository):
    """Verify partial title matching."""

    movies = repository.search_movies(title="Alp")

    assert len(movies) == 1
    assert movies[0]["title"] == "Alpha"


def test_search_movies_is_case_insensitive(repository):
    """Verify case-insensitive ASCII title matching."""

    movies = repository.search_movies(title="ALPHA")

    assert len(movies) == 1
    assert movies[0]["title"] == "Alpha"


def test_search_movies_strips_whitespace(repository):
    """Verify that surrounding search whitespace is ignored."""

    movies = repository.search_movies(title="  Alpha  ")

    assert len(movies) == 1
    assert movies[0]["title"] == "Alpha"


def test_search_movies_returns_empty_results(repository):
    """Verify that unmatched searches return an empty list."""

    assert repository.search_movies(
        title="Nonexistent Movie"
    ) == []


def test_search_movies_handles_blank_title(repository):
    """Verify that blank titles do not restrict results."""

    movies = repository.search_movies(title="   ")

    assert len(movies) == 6


def test_search_movies_escapes_percent(repository):
    """Verify that percent signs are treated literally."""

    movies = repository.search_movies(title="%")

    assert len(movies) == 1
    assert movies[0]["title"] == "100% Adventure"


def test_search_movies_escapes_underscore(repository):
    """Verify that underscores are treated literally."""

    assert repository.search_movies(title="_") == []


# ============================================================
# 03. MOVIE FILTERING
# ============================================================

def test_search_movies_filters_by_genre(repository):
    """Verify that genre filtering returns matching movies."""

    movies = repository.search_movies(genre="Sci-Fi")

    assert {movie["movie_id"] for movie in movies} == {1, 3}


def test_search_movies_filters_genre_case_insensitively(repository):
    """Verify case-insensitive genre matching."""

    movies = repository.search_movies(genre="sci-fi")

    assert len(movies) == 2


def test_search_movies_filters_unknown_genre(repository):
    """Verify that unknown genres return no results."""

    assert repository.search_movies(
        genre="Nonexistent Genre"
    ) == []


def test_search_movies_filters_minimum_year(repository):
    """Verify lower release year filtering."""

    movies = repository.search_movies(year_from=2010)

    assert {movie["movie_id"] for movie in movies} == {3, 4, 6}


def test_search_movies_filters_maximum_year(repository):
    """Verify upper release year filtering."""

    movies = repository.search_movies(year_to=2001)

    assert {movie["movie_id"] for movie in movies} == {1, 2}


def test_search_movies_filters_year_range(repository):
    """Verify inclusive release year range filtering."""

    movies = repository.search_movies(
        year_from=2001,
        year_to=2015
    )

    assert {movie["movie_id"] for movie in movies} == {2, 3, 6}


def test_search_movies_filters_minimum_rating(repository):
    """Verify average rating filtering."""

    movies = repository.search_movies(min_rating=4.5)

    assert {movie["movie_id"] for movie in movies} == {1, 3}


def test_search_movies_filters_minimum_votes(repository):
    """Verify minimum rating count filtering."""

    movies = repository.search_movies(min_votes=3)

    assert len(movies) == 1
    assert movies[0]["movie_id"] == 1


def test_search_movies_combines_filters(repository):
    """Verify that multiple filters work together."""

    movies = repository.search_movies(
        genre="Sci-Fi",
        year_from=2000,
        min_rating=4.0,
        min_votes=2
    )

    assert len(movies) == 1
    assert movies[0]["movie_id"] == 3


# ============================================================
# 04. SORTING
# ============================================================

@pytest.mark.parametrize(
    "sort_by, expected_ids",
    [
        ("title", [6, 1, 2, 4, 3, 5]),
        ("newest", [4, 6, 3, 2, 1, 5]),
        ("oldest", [1, 2, 3, 6, 4, 5]),
        ("rating", [3, 1, 2, 4, 5, 6]),
        ("popularity", [1, 3, 2, 4, 5, 6])
    ]
)
def test_search_movies_sorting(
    repository, sort_by, expected_ids
):
    """Verify every supported sorting option."""

    movies = repository.search_movies(sort_by=sort_by)

    assert [
        movie["movie_id"] for movie in movies
    ] == expected_ids


# ============================================================
# 05. PAGINATION
# ============================================================

def test_search_movies_respects_limit(repository):
    """Verify that result limits are applied."""

    movies = repository.search_movies(limit=2)

    assert len(movies) == 2


def test_search_movies_respects_offset(repository):
    """Verify that offsets skip the requested records."""

    movies = repository.search_movies(
        sort_by="title",
        limit=2,
        offset=2
    )

    assert [
        movie["movie_id"] for movie in movies
    ] == [2, 4]


def test_search_movies_pagination_has_no_overlap(repository):
    """Verify that consecutive pages contain distinct movies."""

    first_page = repository.search_movies(
        limit=3,
        offset=0
    )

    second_page = repository.search_movies(
        limit=3,
        offset=3
    )

    first_ids = {
        movie["movie_id"] for movie in first_page
    }

    second_ids = {
        movie["movie_id"] for movie in second_page
    }

    assert first_ids.isdisjoint(second_ids)


def test_search_movies_offset_beyond_catalog(repository):
    """Verify that offsets beyond the catalog return no results."""

    assert repository.search_movies(offset=100) == []


# ============================================================
# 06. MOVIE DETAILS
# ============================================================

def test_get_movie_by_id(repository):
    """Verify basic movie information."""

    movie = repository.get_movie_by_id(1)

    assert movie["movie_id"] == 1
    assert movie["title"] == "Alpha"
    assert movie["original_title"] == "Alpha (1995)"
    assert movie["release_year"] == 1995


def test_get_movie_by_id_returns_none(repository):
    """Verify that unknown movie identifiers return None."""

    assert repository.get_movie_by_id(999) is None


def test_get_movie_by_id_returns_genres(repository):
    """Verify that movie genres are returned as a list."""

    movie = repository.get_movie_by_id(1)

    assert movie["genres"] == ["Action", "Sci-Fi"]


def test_get_movie_by_id_returns_average_rating(repository):
    """Verify average rating calculation."""

    movie = repository.get_movie_by_id(1)

    assert movie["average_rating"] == 4.5


def test_get_movie_by_id_returns_rating_count(repository):
    """Verify rating count calculation."""

    movie = repository.get_movie_by_id(1)

    assert movie["rating_count"] == 3


def test_get_movie_by_id_returns_external_ids(repository):
    """Verify IMDb and TMDB identifier retrieval."""

    movie = repository.get_movie_by_id(1)

    assert movie["imdb_id"] == "tt0000001"
    assert movie["tmdb_id"] == 101


def test_get_movie_by_id_returns_tag_frequencies(repository):
    """Verify tag aggregation and frequency ordering."""

    movie = repository.get_movie_by_id(1)

    assert movie["tags"] == [
        {"tag": "space", "frequency": 2},
        {"tag": "action", "frequency": 1}
    ]


def test_get_movie_by_id_handles_missing_values(repository):
    """Verify optional fields for incomplete movies."""

    movie = repository.get_movie_by_id(5)

    assert movie["release_year"] is None
    assert movie["tmdb_id"] is None
    assert movie["genres"] == []


def test_get_movie_by_id_handles_unrated_movies(repository):
    """Verify that unrated movies have no average rating."""

    movie = repository.get_movie_by_id(5)

    assert movie["average_rating"] is None
    assert movie["rating_count"] == 0


def test_get_movie_by_id_handles_missing_tags(repository):
    """Verify that movies without tags return an empty list."""

    movie = repository.get_movie_by_id(4)

    assert movie["tags"] == []


# ============================================================
# 07. TOP-RATED AND POPULAR MOVIES
# ============================================================

def test_get_top_rated_movies(repository):
    """Verify ranking by average rating."""

    movies = repository.get_top_rated_movies(
        min_votes=2
    )

    assert [
        movie["movie_id"] for movie in movies
    ] == [3, 1, 2]


def test_get_top_rated_movies_respects_minimum_votes(repository):
    """Verify that top-rated movies meet the voting threshold."""

    movies = repository.get_top_rated_movies(
        min_votes=3
    )

    assert len(movies) == 1
    assert movies[0]["movie_id"] == 1


def test_get_top_rated_movies_filters_by_genre(repository):
    """Verify genre-specific top-rated rankings."""

    movies = repository.get_top_rated_movies(
        genre="Sci-Fi",
        min_votes=2
    )

    assert [
        movie["movie_id"] for movie in movies
    ] == [3, 1]


def test_get_top_rated_movies_default_threshold(repository):
    """Verify the default minimum of 50 votes."""

    assert repository.get_top_rated_movies() == []


def test_get_popular_movies(repository):
    """Verify ranking by rating count."""

    movies = repository.get_popular_movies(limit=3)

    assert [
        movie["movie_id"] for movie in movies
    ] == [1, 3, 2]


def test_get_popular_movies_filters_by_genre(repository):
    """Verify genre-specific popularity rankings."""

    movies = repository.get_popular_movies(
        genre="Sci-Fi"
    )

    assert [
        movie["movie_id"] for movie in movies
    ] == [1, 3]


# ============================================================
# 08. GENRE CATALOG
# ============================================================

def test_get_genres_returns_all_genres(repository):
    """Verify that all unique genres are retrieved."""

    genres = repository.get_genres()

    assert len(genres) == 6


def test_get_genres_returns_sorted_names(repository):
    """Verify alphabetical genre ordering."""

    genres = repository.get_genres()

    assert [genre["name"] for genre in genres] == [
        "Action",
        "Adventure",
        "Comedy",
        "Drama",
        "Romance",
        "Sci-Fi"
    ]


def test_get_genres_returns_movie_counts(repository):
    """Verify the number of movies associated with each genre."""

    genres = repository.get_genres()

    counts = {
        genre["name"]: genre["movie_count"]
        for genre in genres
    }

    assert counts == {
        "Action": 2,
        "Adventure": 1,
        "Comedy": 1,
        "Drama": 1,
        "Romance": 1,
        "Sci-Fi": 2
    }


# ============================================================
# 09. CATALOG STATISTICS
# ============================================================

@pytest.mark.parametrize(
    "field, expected",
    [
        ("total_movies", 6),
        ("total_users", 3),
        ("total_genres", 6),
        ("total_ratings", 8),
        ("total_tags", 4),
        ("average_rating", 4.06),
        ("oldest_release_year", 1995),
        ("newest_release_year", 2020),
        ("movies_without_release_year", 1),
        ("links_without_tmdb_id", 1)
    ]
)
def test_get_catalog_stats(repository, field, expected):
    """Verify all catalog statistics."""

    stats = repository.get_catalog_stats()

    assert stats[field] == expected


# ============================================================
# 10. RATING DISTRIBUTION
# ============================================================

def test_get_rating_distribution_returns_all_levels(repository):
    """Verify that all ten rating levels are returned."""

    distribution = repository.get_rating_distribution(1)

    assert len(distribution) == 10

    assert [
        item["rating"] for item in distribution
    ] == [value / 2 for value in range(1, 11)]


def test_get_rating_distribution_returns_correct_frequencies(
    repository
):
    """Verify the frequency of each rating."""

    distribution = repository.get_rating_distribution(1)

    frequencies = {
        item["rating"]: item["frequency"]
        for item in distribution
    }

    assert frequencies[4.0] == 1
    assert frequencies[4.5] == 1
    assert frequencies[5.0] == 1
    assert frequencies[0.5] == 0
    assert frequencies[3.0] == 0


def test_get_rating_distribution_matches_rating_count(repository):
    """Verify that frequencies match the movie rating count."""

    distribution = repository.get_rating_distribution(1)

    movie = repository.get_movie_by_id(1)

    assert sum(
        item["frequency"] for item in distribution
    ) == movie["rating_count"]


def test_get_rating_distribution_handles_unrated_movies(repository):
    """Verify zero frequencies for unrated movies."""

    distribution = repository.get_rating_distribution(5)

    assert all(
        item["frequency"] == 0
        for item in distribution
    )


def test_get_rating_distribution_handles_unknown_movies(repository):
    """Verify zero frequencies for unknown movie identifiers."""

    distribution = repository.get_rating_distribution(999)

    assert len(distribution) == 10

    assert all(
        item["frequency"] == 0
        for item in distribution
    )


# ============================================================
# 11. PARAMETER VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, 1.5, "10", True]
)
def test_search_movies_rejects_invalid_limits(repository, limit):
    """Verify that invalid result limits are rejected."""

    with pytest.raises(ValueError, match="Limit"):
        repository.search_movies(limit=limit)


@pytest.mark.parametrize(
    "offset",
    [-1, 1.5, "10", True]
)
def test_search_movies_rejects_invalid_offsets(repository, offset):
    """Verify that invalid offsets are rejected."""

    with pytest.raises(ValueError, match="Offset"):
        repository.search_movies(offset=offset)


def test_search_movies_rejects_invalid_sorting(repository):
    """Verify that unsupported sorting options are rejected."""

    with pytest.raises(
        ValueError,
        match="Invalid sorting option"
    ):
        repository.search_movies(sort_by="invalid")


def test_search_movies_rejects_invalid_year_range(repository):
    """Verify that reversed year ranges are rejected."""

    with pytest.raises(
        ValueError,
        match="year_from"
    ):
        repository.search_movies(
            year_from=2020,
            year_to=1990
        )


@pytest.mark.parametrize(
    "rating",
    [-1.0, 0.0, 5.5, 10.0]
)
def test_search_movies_rejects_invalid_ratings(repository, rating):
    """Verify that out-of-range rating filters are rejected."""

    with pytest.raises(
        ValueError,
        match="Minimum rating"
    ):
        repository.search_movies(min_rating=rating)


@pytest.mark.parametrize(
    "min_votes",
    [-1, 1.5, "10", True]
)
def test_search_movies_rejects_invalid_vote_counts(
    repository, min_votes
):
    """Verify that invalid minimum vote counts are rejected."""

    with pytest.raises(
        ValueError,
        match="Minimum votes"
    ):
        repository.search_movies(min_votes=min_votes)


# ============================================================
# 12. SECURITY AND DATA INTEGRITY
# ============================================================

def test_search_movies_handles_sql_injection_in_title(repository):
    """Verify that SQL-like title input is treated as data."""

    movies = repository.search_movies(
        title="' OR 1=1 --"
    )

    assert movies == []
    assert repository.get_catalog_stats()["total_movies"] == 6


def test_search_movies_handles_sql_injection_in_genre(repository):
    """Verify that SQL-like genre input is treated as data."""

    movies = repository.search_movies(
        genre="' OR 1=1 --"
    )

    assert movies == []
    assert repository.get_catalog_stats()["total_movies"] == 6


def test_search_movies_rejects_sql_injection_in_sorting(repository):
    """Verify that arbitrary SQL sorting expressions are rejected."""

    with pytest.raises(ValueError):
        repository.search_movies(
            sort_by="title; DROP TABLE movies; --"
        )

    assert repository.get_catalog_stats()["total_movies"] == 6


def test_repository_connection_is_query_only(repository):
    """Verify that repository connections enable query-only mode."""

    with closing(repository._connect()) as connection:

        result = connection.execute(
            "PRAGMA query_only"
        ).fetchone()[0]

        assert result == 1


def test_repository_connection_rejects_writes(repository):
    """Verify that repository connections prevent data deletion."""

    with closing(repository._connect()) as connection:

        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM movies")

    assert repository.get_catalog_stats()["total_movies"] == 6


def test_repository_queries_preserve_catalog(repository):
    """Verify that read operations preserve catalog statistics."""

    before = repository.get_catalog_stats()

    repository.search_movies()
    repository.get_movie_by_id(1)
    repository.get_top_rated_movies()
    repository.get_popular_movies()
    repository.get_genres()
    repository.get_rating_distribution(1)

    after = repository.get_catalog_stats()

    assert before == after

# ============================================================
# 13. NATURAL AND INVERTED TITLE SEARCH
# ============================================================

@pytest.mark.parametrize(
    "stored_title, search_title",
    [
        ("Matrix, The", "The Matrix"),
        ("The Matrix", "Matrix, The"),
        ("Beautiful Mind, A", "A Beautiful Mind"),
        ("A Beautiful Mind", "Beautiful Mind, A"),
        ("American Tail, An", "An American Tail"),
        ("An American Tail", "American Tail, An"),
        ("Matrix, The", "the matrix"),
        ("Matrix, The", "THE MATRIX"),
        ("Matrix, The", "  The Matrix  "),
        ("Matrix, The", "Matrix"),
        ("Matrix, The", "Matrix, The"),
        ("The Matrix", "The Matrix"),
        ("100% Adventure, The", "The 100% Adventure"),
        ("Under_score, The", "The Under_score"),
    ],
)
def test_search_movies_title_variants(
    sample_datasets,
    tmp_path,
    stored_title,
    search_title,
):
    """Verify natural and inverted movie title matching."""

    sample_datasets["movies"].loc[0, "title"] = stored_title

    database_path = tmp_path / "test_title_variants.db"

    load_database(
        sample_datasets,
        database_path,
    )

    repository = MovieRepository(database_path)

    movies = repository.search_movies(
        title=search_title,
    )

    assert len(movies) == 1
    assert movies[0]["movie_id"] == 1
    assert movies[0]["title"] == stored_title


@pytest.mark.parametrize(
    "stored_title, search_title",
    [
        ("100X Adventure, The", "The 100% Adventure"),
        ("UnderXscore, The", "The Under_score"),
        ("Matrix, The", "The Nonexistent Movie"),
    ],
)
def test_search_movies_title_variants_remain_literal(
    sample_datasets,
    tmp_path,
    stored_title,
    search_title,
):
    """Verify that alternative titles preserve literal matching."""

    sample_datasets["movies"].loc[0, "title"] = stored_title

    database_path = tmp_path / "test_literal_variants.db"

    load_database(
        sample_datasets,
        database_path,
    )

    repository = MovieRepository(database_path)

    assert repository.search_movies(
        title=search_title,
    ) == []

