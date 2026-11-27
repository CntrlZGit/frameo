
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit and integration tests for popularity recommendations."""

from contextlib import closing

import pandas as pd
import pytest

from frameo.storage.database import (
    get_connection,
    initialize_database,
)
from frameo.storage.loader import load_database
from frameo.recommendations.popularity import (
    calculate_weighted_rating,
    PopularityRecommender,
)


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def sample_datasets():
    """Create representative datasets for recommendation tests."""

    return {
        "movies": pd.DataFrame({
            "movie_id": [1, 2, 3, 4, 5],
            "title": [
                "Alpha",
                "Beta",
                "Gamma",
                "Delta",
                "Unrated Movie"
            ],
            "original_title": [
                "Alpha (2000)",
                "Beta (2005)",
                "Gamma (2010)",
                "Delta (2015)",
                "Unrated Movie (2020)"
            ],
            "release_year": [
                2000, 2005, 2010, 2015, 2020
            ],
            "genres": [
                "Action|Sci-Fi",
                "Action|Sci-Fi",
                "Comedy",
                "Drama",
                "Adventure"
            ]
        }),

        "ratings": pd.DataFrame({
            "user_id": [1, 2, 3, 4, 1, 1, 2, 1],
            "movie_id": [1, 1, 1, 1, 2, 3, 3, 4],
            "rating": [
                4.5, 4.5, 4.5, 4.5,
                5.0,
                3.0, 3.0,
                1.0
            ],
            "rated_at": pd.to_datetime(
                [946684800] * 8,
                unit="s",
                utc=True
            )
        }),

        "tags": pd.DataFrame({
            "user_id": [1],
            "movie_id": [1],
            "tag": ["space"],
            "original_tag": ["Space"],
            "tagged_at": pd.to_datetime(
                [946684800],
                unit="s",
                utc=True
            )
        }),

        "links": pd.DataFrame({
            "movie_id": [1, 2, 3, 4, 5],
            "imdb_id": [
                "tt0000001",
                "tt0000002",
                "tt0000003",
                "tt0000004",
                "tt0000005"
            ],
            "tmdb_id": [101, 102, 103, 104, 105]
        })
    }


@pytest.fixture
def recommender(sample_datasets, tmp_path):
    """Create a recommender backed by a temporary database."""

    database_path = tmp_path / "test_frameo.db"

    load_database(sample_datasets, database_path)

    return PopularityRecommender(
        database_path,
        prior_weight=10
    )


# ============================================================
# 01. WEIGHTED RATING CALCULATION
# ============================================================

def test_calculate_weighted_rating():
    """Verify the Bayesian weighted rating formula."""

    score = calculate_weighted_rating(
        average_rating=4.5,
        rating_count=100,
        global_average=3.5,
        prior_weight=50
    )

    assert score == pytest.approx(25 / 6)


def test_weighted_rating_with_zero_votes():
    """Verify that zero votes return the global average."""

    score = calculate_weighted_rating(
        average_rating=5.0,
        rating_count=0,
        global_average=3.5
    )

    assert score == pytest.approx(3.5)


def test_weighted_rating_equal_to_global_average():
    """Verify that equal averages remain unchanged."""

    score = calculate_weighted_rating(
        average_rating=3.5,
        rating_count=100,
        global_average=3.5
    )

    assert score == pytest.approx(3.5)


def test_weighted_rating_rewards_rating_confidence():
    """Verify that more votes increase confidence."""

    few_votes = calculate_weighted_rating(
        average_rating=4.5,
        rating_count=5,
        global_average=3.5
    )

    many_votes = calculate_weighted_rating(
        average_rating=4.5,
        rating_count=500,
        global_average=3.5
    )

    assert many_votes > few_votes


def test_weighted_rating_penalizes_unreliable_high_scores():
    """Verify that a single high rating does not dominate."""

    few_votes = calculate_weighted_rating(
        average_rating=5.0,
        rating_count=1,
        global_average=3.5
    )

    many_votes = calculate_weighted_rating(
        average_rating=4.5,
        rating_count=200,
        global_average=3.5
    )

    assert many_votes > few_votes


def test_weighted_rating_shrinks_low_scores():
    """Verify that low-confidence ratings approach the prior."""

    score = calculate_weighted_rating(
        average_rating=1.0,
        rating_count=1,
        global_average=3.5
    )

    assert 1.0 < score < 3.5


def test_weighted_rating_respects_prior_weight():
    """Verify that stronger priors increase shrinkage."""

    weak_prior = calculate_weighted_rating(
        average_rating=5.0,
        rating_count=20,
        global_average=3.5,
        prior_weight=10
    )

    strong_prior = calculate_weighted_rating(
        average_rating=5.0,
        rating_count=20,
        global_average=3.5,
        prior_weight=100
    )

    assert strong_prior < weak_prior


@pytest.mark.parametrize(
    "average_rating",
    [0.5, 1.0, 3.5, 4.5, 5.0]
)
def test_weighted_rating_stays_within_valid_range(
    average_rating
):
    """Verify that weighted ratings remain within valid bounds."""

    score = calculate_weighted_rating(
        average_rating=average_rating,
        rating_count=100,
        global_average=3.5
    )

    assert 0.5 <= score <= 5.0


# ============================================================
# 02. PARAMETER VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "rating",
    [-1.0, 0.0, 5.5, float("nan"), float("inf")]
)
def test_weighted_rating_rejects_invalid_average(rating):
    """Verify that invalid movie averages are rejected."""

    with pytest.raises(ValueError, match="Average rating"):
        calculate_weighted_rating(
            average_rating=rating,
            rating_count=100,
            global_average=3.5
        )


@pytest.mark.parametrize(
    "global_average",
    [-1.0, 0.0, 5.5, float("nan"), float("inf")]
)
def test_weighted_rating_rejects_invalid_global_average(
    global_average
):
    """Verify that invalid global averages are rejected."""

    with pytest.raises(ValueError, match="Global average"):
        calculate_weighted_rating(
            average_rating=4.5,
            rating_count=100,
            global_average=global_average
        )


@pytest.mark.parametrize(
    "rating_count",
    [-1, 1.5, "100", True]
)
def test_weighted_rating_rejects_invalid_vote_counts(
    rating_count
):
    """Verify that invalid rating counts are rejected."""

    with pytest.raises(ValueError, match="Rating count"):
        calculate_weighted_rating(
            average_rating=4.5,
            rating_count=rating_count,
            global_average=3.5
        )


@pytest.mark.parametrize(
    "prior_weight",
    [0, -1, 1.5, "50", True]
)
def test_weighted_rating_rejects_invalid_prior_weight(
    prior_weight
):
    """Verify that invalid prior weights are rejected."""

    with pytest.raises(ValueError, match="Prior weight"):
        calculate_weighted_rating(
            average_rating=4.5,
            rating_count=100,
            global_average=3.5,
            prior_weight=prior_weight
        )


# ============================================================
# 03. RECOMMENDER INITIALIZATION
# ============================================================

def test_recommender_initializes(recommender):
    """Verify recommender initialization."""

    assert recommender.prior_weight == 10
    assert recommender.repository.database_path.is_file()


def test_recommender_rejects_missing_database(tmp_path):
    """Verify that missing databases are rejected."""

    with pytest.raises(FileNotFoundError):
        PopularityRecommender(
            tmp_path / "missing.db"
        )


def test_recommender_rejects_invalid_prior_weight(tmp_path):
    """Verify prior weight validation during initialization."""

    with pytest.raises(ValueError, match="Prior weight"):
        PopularityRecommender(
            tmp_path / "frameo.db",
            prior_weight=0
        )


def test_recommender_calculates_global_average(recommender):
    """Verify the unrounded global average rating."""

    assert recommender.get_global_average() == pytest.approx(
        3.75
    )


# ============================================================
# 04. RECOMMENDATION RANKING
# ============================================================

def test_recommend_returns_rated_movies(recommender):
    """Verify that recommendations contain rated movies."""

    movies = recommender.recommend(min_votes=1)

    assert len(movies) == 4


def test_recommend_ranks_by_weighted_rating(recommender):
    """Verify descending weighted rating ordering."""

    movies = recommender.recommend(min_votes=1)

    scores = [
        movie["weighted_rating"]
        for movie in movies
    ]

    assert scores == sorted(scores, reverse=True)


def test_recommend_rewards_rating_confidence(recommender):
    """Verify that reliable ratings outrank isolated ratings."""

    movies = recommender.recommend(min_votes=1)

    assert movies[0]["movie_id"] == 1
    assert movies[1]["movie_id"] == 2


def test_recommend_returns_correct_weighted_score(recommender):
    """Verify the weighted score of a known movie."""

    movies = recommender.recommend(min_votes=1)

    alpha = next(
        movie for movie in movies
        if movie["movie_id"] == 1
    )

    expected = calculate_weighted_rating(
        average_rating=4.5,
        rating_count=4,
        global_average=3.75,
        prior_weight=10
    )

    assert alpha["weighted_rating"] == round(expected, 4)


def test_recommend_preserves_movie_metadata(recommender):
    """Verify that recommendation metadata is preserved."""

    movie = recommender.recommend(min_votes=1)[0]

    assert movie["movie_id"] == 1
    assert movie["title"] == "Alpha"
    assert movie["release_year"] == 2000
    assert movie["genres"] == ["Action", "Sci-Fi"]
    assert movie["average_rating"] == 4.5
    assert movie["rating_count"] == 4
    assert movie["imdb_id"] == "tt0000001"
    assert movie["tmdb_id"] == 101


def test_recommend_returns_recommendation_type(recommender):
    """Verify recommendation type identification."""

    movies = recommender.recommend(min_votes=1)

    assert all(
        movie["recommendation_type"] == "popularity"
        for movie in movies
    )


def test_recommend_is_deterministic(recommender):
    """Verify that repeated recommendations are identical."""

    first = recommender.recommend(min_votes=1)
    second = recommender.recommend(min_votes=1)

    assert first == second


def test_recommend_resolves_ties_deterministically(
    recommender
):
    """Verify that exact ranking ties are resolved by movie ID."""

    path = recommender.repository.database_path

    with closing(get_connection(path)) as connection:
        with connection:
            connection.execute(
                """
                UPDATE ratings
                SET rating = 5.0
                WHERE movie_id = ?
                """,
                (4,)
            )

    movies = recommender.recommend(min_votes=1)

    ids = [
        movie["movie_id"] for movie in movies
    ]

    assert ids.index(2) < ids.index(4)


# ============================================================
# 05. FILTERING
# ============================================================

def test_recommend_filters_by_genre(recommender):
    """Verify that genre filtering works correctly."""

    movies = recommender.recommend(
        genre="Sci-Fi",
        min_votes=1
    )

    assert {
        movie["movie_id"] for movie in movies
    } == {1, 2}


def test_recommend_filters_genre_case_insensitively(
    recommender
):
    """Verify case-insensitive genre matching."""

    movies = recommender.recommend(
        genre="sci-fi",
        min_votes=1
    )

    assert len(movies) == 2


def test_recommend_strips_genre_whitespace(recommender):
    """Verify that surrounding genre whitespace is ignored."""

    movies = recommender.recommend(
        genre="  Sci-Fi  ",
        min_votes=1
    )

    assert len(movies) == 2


def test_recommend_handles_unknown_genres(recommender):
    """Verify that unknown genres return no recommendations."""

    assert recommender.recommend(
        genre="Unknown Genre",
        min_votes=1
    ) == []


def test_recommend_filters_minimum_votes(recommender):
    """Verify that movies satisfy the minimum vote threshold."""

    movies = recommender.recommend(min_votes=2)

    assert {
        movie["movie_id"] for movie in movies
    } == {1, 3}


def test_recommend_excludes_unrated_movies(recommender):
    """Verify that unrated movies are always excluded."""

    movies = recommender.recommend(min_votes=0)

    assert all(
        movie["rating_count"] > 0
        for movie in movies
    )

    assert 5 not in {
        movie["movie_id"] for movie in movies
    }


def test_recommend_handles_high_vote_threshold(recommender):
    """Verify that excessive vote thresholds return no movies."""

    assert recommender.recommend(min_votes=100) == []


def test_recommend_uses_default_minimum_votes(recommender):
    """Verify the default minimum of ten votes."""

    assert recommender.recommend() == []


# ============================================================
# 06. PAGINATION
# ============================================================

def test_recommend_respects_limit(recommender):
    """Verify recommendation result limits."""

    movies = recommender.recommend(
        limit=2,
        min_votes=1
    )

    assert len(movies) == 2


def test_recommend_respects_offset(recommender):
    """Verify pagination offsets."""

    all_movies = recommender.recommend(min_votes=1)

    page = recommender.recommend(
        limit=2,
        offset=1,
        min_votes=1
    )

    assert page == all_movies[1:3]


def test_recommend_pages_do_not_overlap(recommender):
    """Verify that consecutive pages contain distinct movies."""

    first = recommender.recommend(
        limit=2,
        offset=0,
        min_votes=1
    )

    second = recommender.recommend(
        limit=2,
        offset=2,
        min_votes=1
    )

    first_ids = {
        movie["movie_id"] for movie in first
    }

    second_ids = {
        movie["movie_id"] for movie in second
    }

    assert first_ids.isdisjoint(second_ids)


def test_recommend_handles_excessive_offset(recommender):
    """Verify that offsets beyond the catalog return no movies."""

    assert recommender.recommend(
        offset=100,
        min_votes=1
    ) == []


# ============================================================
# 07. RECOMMENDATION PARAMETER VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, 1.5, "10", True]
)
def test_recommend_rejects_invalid_limits(
    recommender, limit
):
    """Verify invalid pagination limits are rejected."""

    with pytest.raises(ValueError, match="Limit"):
        recommender.recommend(limit=limit)


@pytest.mark.parametrize(
    "offset",
    [-1, 1.5, "10", True]
)
def test_recommend_rejects_invalid_offsets(
    recommender, offset
):
    """Verify invalid pagination offsets are rejected."""

    with pytest.raises(ValueError, match="Offset"):
        recommender.recommend(offset=offset)


@pytest.mark.parametrize(
    "min_votes",
    [-1, 1.5, "10", True]
)
def test_recommend_rejects_invalid_minimum_votes(
    recommender, min_votes
):
    """Verify invalid minimum vote counts are rejected."""

    with pytest.raises(ValueError, match="Minimum votes"):
        recommender.recommend(min_votes=min_votes)


# ============================================================
# 08. EMPTY DATABASE AND SECURITY
# ============================================================

def test_recommend_handles_empty_database(tmp_path):
    """Verify that empty databases return no recommendations."""

    path = tmp_path / "empty.db"

    initialize_database(path)

    recommender = PopularityRecommender(path)

    assert recommender.recommend() == []


def test_global_average_handles_empty_database(tmp_path):
    """Verify that empty databases have no global average."""

    path = tmp_path / "empty.db"

    initialize_database(path)

    recommender = PopularityRecommender(path)

    assert recommender.get_global_average() is None


def test_recommend_handles_sql_injection(recommender):
    """Verify that malicious genre input is treated as data."""

    movies = recommender.recommend(
        genre="' OR 1=1 --",
        min_votes=1
    )

    assert movies == []

    assert (
        recommender.repository
        .get_catalog_stats()["total_movies"]
        == 5
    )


def test_recommend_preserves_database(recommender):
    """Verify that recommendations do not modify stored data."""

    before = recommender.repository.get_catalog_stats()

    recommender.recommend(min_votes=1)

    after = recommender.repository.get_catalog_stats()

    assert before == after
