
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit and integration tests for content-based recommendations."""

import math

import numpy as np
import pandas as pd
import pytest

from frameo.storage.database import initialize_database
from frameo.storage.loader import load_database

from frameo.recommendations.content_based import (
    cosine_similarity,
    ContentBasedRecommender,
    DEFAULT_GENRE_WEIGHT,
    DEFAULT_TAG_WEIGHT,
)


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def sample_datasets():
    """Create a controlled movie catalog for model testing."""

    return {
        "movies": pd.DataFrame({
            "movie_id": [1, 2, 3, 4, 5, 6],
            "title": [
                "Alpha",
                "Beta",
                "Gamma",
                "Delta",
                "Unknown Movie",
                "Epsilon"
            ],
            "original_title": [
                "Alpha (2000)",
                "Beta (2005)",
                "Gamma (2010)",
                "Delta (2015)",
                "Unknown Movie",
                "Epsilon (2020)"
            ],
            "release_year": pd.Series(
                [2000, 2005, 2010, 2015, pd.NA, 2020],
                dtype="Int64"
            ),
            "genres": [
                "Action|Sci-Fi",
                "Action|Sci-Fi",
                "Comedy",
                "Action|Thriller",
                pd.NA,
                "Action|Sci-Fi"
            ]
        }),

        "ratings": pd.DataFrame({
            "user_id": [1, 2, 3, 1, 2, 1, 1, 2, 1],
            "movie_id": [1, 1, 1, 2, 2, 3, 4, 4, 6],
            "rating": [
                4.5, 5.0, 4.0,
                4.0, 4.5,
                3.0,
                3.5, 4.0,
                4.5
            ],
            "rated_at": pd.to_datetime(
                [946684800] * 9,
                unit="s",
                utc=True
            )
        }),

        "tags": pd.DataFrame({
            "user_id": [1, 2, 1, 1, 1, 2],
            "movie_id": [1, 1, 2, 3, 4, 6],
            "tag": [
                "space",
                "space",
                "space",
                "funny",
                "suspense",
                "space"
            ],
            "original_tag": [
                "Space",
                "space",
                "Space",
                "Funny",
                "Suspense",
                "Space"
            ],
            "tagged_at": pd.to_datetime(
                [946684800] * 6,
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
def database_path(sample_datasets, tmp_path):
    """Create and populate an isolated SQLite database."""

    path = tmp_path / "test_frameo.db"

    load_database(sample_datasets, path)

    return path


@pytest.fixture
def model(database_path):
    """Create a fitted content-based recommender."""

    return ContentBasedRecommender(database_path)


# ============================================================
# 01. COSINE SIMILARITY
# ============================================================

def test_cosine_similarity_identical_vectors():
    """Verify that identical nonzero vectors have similarity one."""

    vector = np.array([1.0, 2.0, 3.0])

    assert cosine_similarity(
        vector, vector
    ) == pytest.approx(1.0)


def test_cosine_similarity_orthogonal_vectors():
    """Verify that orthogonal vectors have similarity zero."""

    vector_a = np.array([1.0, 0.0])
    vector_b = np.array([0.0, 1.0])

    assert cosine_similarity(
        vector_a, vector_b
    ) == pytest.approx(0.0)


def test_cosine_similarity_opposite_vectors():
    """Verify that opposite vectors have similarity minus one."""

    vector_a = np.array([1.0, 2.0])
    vector_b = np.array([-1.0, -2.0])

    assert cosine_similarity(
        vector_a, vector_b
    ) == pytest.approx(-1.0)


def test_cosine_similarity_known_value():
    """Verify a mathematically known cosine similarity."""

    vector_a = np.array([1.0, 0.0])
    vector_b = np.array([1.0, 1.0])

    assert cosine_similarity(
        vector_a, vector_b
    ) == pytest.approx(1 / math.sqrt(2))


def test_cosine_similarity_is_symmetric():
    """Verify that cosine similarity is symmetric."""

    vector_a = np.array([1.0, 2.0, 3.0])
    vector_b = np.array([3.0, 2.0, 1.0])

    assert cosine_similarity(
        vector_a, vector_b
    ) == pytest.approx(
        cosine_similarity(vector_b, vector_a)
    )


def test_cosine_similarity_is_scale_invariant():
    """Verify invariance under positive vector scaling."""

    vector_a = np.array([1.0, 2.0])
    vector_b = np.array([2.0, 4.0])

    assert cosine_similarity(
        vector_a, vector_b
    ) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "vector_a, vector_b",
    [
        ([0.0, 0.0], [1.0, 2.0]),
        ([1.0, 2.0], [0.0, 0.0]),
        ([0.0, 0.0], [0.0, 0.0])
    ]
)
def test_cosine_similarity_handles_zero_vectors(
    vector_a, vector_b
):
    """Verify safe handling of zero-length vectors."""

    assert cosine_similarity(
        vector_a, vector_b
    ) == 0.0


def test_cosine_similarity_handles_empty_vectors():
    """Verify safe handling of empty vectors."""

    assert cosine_similarity(
        np.array([]),
        np.array([])
    ) == 0.0


def test_cosine_similarity_rejects_different_shapes():
    """Verify that incompatible vector dimensions are rejected."""

    with pytest.raises(
        ValueError,
        match="same shape"
    ):
        cosine_similarity(
            np.array([1.0, 2.0]),
            np.array([1.0, 2.0, 3.0])
        )


def test_cosine_similarity_rejects_multidimensional_vectors():
    """Verify that multidimensional arrays are rejected."""

    with pytest.raises(
        ValueError,
        match="one-dimensional"
    ):
        cosine_similarity(
            np.array([[1.0, 2.0]]),
            np.array([[1.0, 2.0]])
        )


@pytest.mark.parametrize(
    "invalid_value",
    [float("nan"), float("inf"), float("-inf")]
)
def test_cosine_similarity_rejects_nonfinite_values(
    invalid_value
):
    """Verify that nonfinite vector values are rejected."""

    with pytest.raises(ValueError, match="finite"):
        cosine_similarity(
            np.array([1.0, invalid_value]),
            np.array([1.0, 2.0])
        )


# ============================================================
# 02. MODEL INITIALIZATION
# ============================================================

def test_model_initializes(model):
    """Verify that the model initializes successfully."""

    assert len(model.movie_ids) == 6
    assert len(model.movies) == 6


def test_model_uses_default_weights(model):
    """Verify the selected default feature weights."""

    assert model.genre_weight == DEFAULT_GENRE_WEIGHT
    assert model.tag_weight == DEFAULT_TAG_WEIGHT

    assert model.genre_weight == 5.0
    assert model.tag_weight == 0.5


def test_model_rejects_missing_database(tmp_path):
    """Verify that missing databases are rejected."""

    with pytest.raises(FileNotFoundError):
        ContentBasedRecommender(
            tmp_path / "missing.db"
        )


@pytest.mark.parametrize(
    "weight",
    [-1.0, float("nan"), float("inf"), float("-inf")]
)
def test_model_rejects_invalid_genre_weight(
    database_path, weight
):
    """Verify genre weight validation."""

    with pytest.raises(
        ValueError,
        match="Genre weight"
    ):
        ContentBasedRecommender(
            database_path,
            genre_weight=weight
        )


@pytest.mark.parametrize(
    "weight",
    [-1.0, float("nan"), float("inf"), float("-inf")]
)
def test_model_rejects_invalid_tag_weight(
    database_path, weight
):
    """Verify tag weight validation."""

    with pytest.raises(
        ValueError,
        match="Tag weight"
    ):
        ContentBasedRecommender(
            database_path,
            tag_weight=weight
        )


def test_model_rejects_zero_feature_weights(database_path):
    """Verify that at least one feature group is required."""

    with pytest.raises(
        ValueError,
        match="At least one feature weight"
    ):
        ContentBasedRecommender(
            database_path,
            genre_weight=0.0,
            tag_weight=0.0
        )


# ============================================================
# 03. FEATURE MATRIX AND VECTORIZATION
# ============================================================

def test_feature_matrix_has_correct_shape(model):
    """Verify matrix dimensions."""

    assert model.feature_matrix.shape == (6, 7)


def test_feature_matrix_uses_float32(model):
    """Verify the expected memory-efficient data type."""

    assert model.feature_matrix.dtype == np.float32


def test_feature_matrix_contains_finite_values(model):
    """Verify numerical stability of the feature matrix."""

    assert np.isfinite(model.feature_matrix).all()


def test_feature_matrix_contains_nonnegative_values(model):
    """Verify that encoded features are nonnegative."""

    assert np.all(model.feature_matrix >= 0)


def test_feature_names_are_correct(model):
    """Verify the complete feature vocabulary."""

    assert model.feature_names == [
        "genre:Action",
        "genre:Comedy",
        "genre:Sci-Fi",
        "genre:Thriller",
        "tag:funny",
        "tag:space",
        "tag:suspense"
    ]


def test_movie_index_is_correct(model):
    """Verify the mapping between movie identifiers and rows."""

    assert model.movie_index == {
        1: 0,
        2: 1,
        3: 2,
        4: 3,
        5: 4,
        6: 5
    }


def test_feature_matrix_normalizes_nonzero_vectors(model):
    """Verify unit L2 norms for movies containing features."""

    norms = np.linalg.norm(
        model.feature_matrix,
        axis=1
    )

    nonzero_norms = norms[norms > 0]

    np.testing.assert_allclose(
        nonzero_norms,
        np.ones(len(nonzero_norms)),
        atol=1e-6
    )


def test_feature_matrix_preserves_zero_vectors(model):
    """Verify that missing features produce zero vectors."""

    index = model.movie_index[5]

    assert np.all(
        model.feature_matrix[index] == 0
    )


def test_feature_matrix_encodes_genres_correctly(model):
    """Verify that the correct genre features are activated."""

    row = model.feature_matrix[
        model.movie_index[1]
    ]

    features = dict(
        zip(model.feature_names, row)
    )

    assert features["genre:Action"] > 0
    assert features["genre:Sci-Fi"] > 0
    assert features["genre:Comedy"] == 0
    assert features["genre:Thriller"] == 0


def test_feature_matrix_encodes_tags_correctly(model):
    """Verify that the correct tag features are activated."""

    row = model.feature_matrix[
        model.movie_index[1]
    ]

    features = dict(
        zip(model.feature_names, row)
    )

    assert features["tag:space"] > 0
    assert features["tag:funny"] == 0
    assert features["tag:suspense"] == 0


def test_model_supports_genre_only_features(database_path):
    """Verify that tag features can be disabled."""

    model = ContentBasedRecommender(
        database_path,
        genre_weight=1.0,
        tag_weight=0.0
    )

    assert model.feature_matrix.shape == (6, 4)

    assert all(
        name.startswith("genre:")
        for name in model.feature_names
    )


def test_model_supports_tag_only_features(database_path):
    """Verify that genre features can be disabled."""

    model = ContentBasedRecommender(
        database_path,
        genre_weight=0.0,
        tag_weight=1.0
    )

    assert model.feature_matrix.shape == (6, 3)

    assert all(
        name.startswith("tag:")
        for name in model.feature_names
    )


def test_tfidf_rewards_repeated_tags(model):
    """Verify the effect of repeated tag occurrences."""

    feature_index = model.feature_names.index(
        "tag:space"
    )

    alpha = model.feature_matrix[
        model.movie_index[1], feature_index
    ]

    beta = model.feature_matrix[
        model.movie_index[2], feature_index
    ]

    assert alpha > beta


def test_tfidf_matches_expected_feature_ratio(model):
    """Verify the TF-IDF formula before row normalization."""

    row = model.feature_matrix[
        model.movie_index[1]
    ]

    genre_index = model.feature_names.index(
        "genre:Action"
    )

    tag_index = model.feature_names.index(
        "tag:space"
    )

    term_frequency = 1.0 + math.log(2)

    inverse_document_frequency = (
        math.log(7 / 4) + 1.0
    )

    expected_ratio = (
        model.tag_weight
        * term_frequency
        * inverse_document_frequency
        / model.genre_weight
    )

    actual_ratio = (
        row[tag_index] / row[genre_index]
    )

    assert actual_ratio == pytest.approx(
        expected_ratio,
        rel=1e-6
    )


def test_fit_is_reproducible(model):
    """Verify that repeated fitting produces the same matrix."""

    original = model.feature_matrix.copy()

    model.fit()

    np.testing.assert_array_equal(
        original,
        model.feature_matrix
    )


# ============================================================
# 04. MODEL STATISTICS
# ============================================================

@pytest.mark.parametrize(
    "field, expected",
    [
        ("total_movies", 6),
        ("total_features", 7),
        ("genre_features", 4),
        ("tag_features", 3),
        ("movies_with_features", 5),
        ("matrix_shape", (6, 7)),
        ("genre_weight", 5.0),
        ("tag_weight", 0.5)
    ]
)
def test_get_model_stats(model, field, expected):
    """Verify model statistics."""

    stats = model.get_model_stats()

    assert stats[field] == expected


def test_get_model_stats_reports_matrix_memory(model):
    """Verify feature matrix memory reporting."""

    expected = round(
        model.feature_matrix.nbytes / (1024 ** 2),
        2
    )

    assert model.get_model_stats()["memory_mb"] == expected


# ============================================================
# 05. MOVIE SIMILARITY
# ============================================================

def test_get_similarity_identical_movie(model):
    """Verify similarity of a movie with itself."""

    assert model.get_similarity(
        1, 1
    ) == pytest.approx(1.0)


def test_get_similarity_related_movies(model):
    """Verify high similarity between related movies."""

    assert model.get_similarity(1, 2) > 0.9


def test_get_similarity_unrelated_movies(model):
    """Verify zero similarity for disjoint features."""

    assert model.get_similarity(1, 3) == 0.0


def test_get_similarity_is_symmetric(model):
    """Verify symmetry of movie similarity."""

    assert model.get_similarity(
        1, 2
    ) == model.get_similarity(2, 1)


@pytest.mark.parametrize(
    "movie_id_a, movie_id_b",
    [(999, 1), (1, 999), (999, 998)]
)
def test_get_similarity_handles_unknown_movies(
    model, movie_id_a, movie_id_b
):
    """Verify handling of unknown movie identifiers."""

    assert model.get_similarity(
        movie_id_a,
        movie_id_b
    ) is None


def test_get_similarity_handles_missing_features(model):
    """Verify zero similarity for movies without features."""

    assert model.get_similarity(1, 5) == 0.0


# ============================================================
# 06. RECOMMENDATION RANKING
# ============================================================

def test_recommend_returns_related_movies(model):
    """Verify that related movies are recommended."""

    movies = model.recommend(movie_id=1)

    assert {
        movie["movie_id"] for movie in movies
    } == {2, 4, 6}


def test_recommend_excludes_source_movie(model):
    """Verify that the reference movie is never recommended."""

    movies = model.recommend(movie_id=1)

    assert all(
        movie["movie_id"] != 1
        for movie in movies
    )


def test_recommend_ranks_by_similarity(model):
    """Verify descending similarity ordering."""

    movies = model.recommend(movie_id=1)

    scores = [
        movie["similarity_score"]
        for movie in movies
    ]

    assert scores == sorted(
        scores,
        reverse=True
    )


def test_recommend_resolves_similarity_ties(model):
    """Verify that rating counts resolve identical similarities."""

    movies = model.recommend(movie_id=1)

    assert [
        movie["movie_id"]
        for movie in movies
    ] == [2, 6, 4]


def test_recommend_preserves_movie_metadata(model):
    """Verify preservation of movie metadata."""

    movie = model.recommend(movie_id=1)[0]

    assert movie["movie_id"] == 2
    assert movie["title"] == "Beta"
    assert movie["release_year"] == 2005
    assert movie["genres"] == ["Action", "Sci-Fi"]
    assert movie["average_rating"] == 4.25
    assert movie["rating_count"] == 2
    assert movie["imdb_id"] == "tt0000002"
    assert movie["tmdb_id"] == 102


def test_recommend_returns_shared_genres(model):
    """Verify genre-based recommendation explanations."""

    movie = model.recommend(movie_id=1)[0]

    assert movie["shared_genres"] == [
        "Action",
        "Sci-Fi"
    ]


def test_recommend_returns_source_movie_id(model):
    """Verify source movie identification."""

    movies = model.recommend(movie_id=1)

    assert all(
        movie["source_movie_id"] == 1
        for movie in movies
    )


def test_recommend_returns_recommendation_type(model):
    """Verify recommendation method identification."""

    movies = model.recommend(movie_id=1)

    assert all(
        movie["recommendation_type"] == "content_based"
        for movie in movies
    )


def test_recommend_scores_are_within_valid_range(model):
    """Verify valid similarity score boundaries."""

    movies = model.recommend(movie_id=1)

    assert all(
        0.0 <= movie["similarity_score"] <= 1.0
        for movie in movies
    )


def test_recommend_matches_pairwise_similarity(model):
    """Verify consistency with individual similarity queries."""

    movies = model.recommend(movie_id=1)

    for movie in movies:

        expected = model.get_similarity(
            1,
            movie["movie_id"]
        )

        assert movie["similarity_score"] == pytest.approx(
            expected,
            abs=0.0001
        )


def test_recommend_is_deterministic(model):
    """Verify repeatability of recommendations."""

    first = model.recommend(movie_id=1)
    second = model.recommend(movie_id=1)

    assert first == second


# ============================================================
# 07. FILTERING
# ============================================================

def test_recommend_filters_minimum_similarity(model):
    """Verify similarity threshold filtering."""

    movies = model.recommend(
        movie_id=1,
        min_similarity=0.9
    )

    assert {
        movie["movie_id"] for movie in movies
    } == {2, 6}


def test_recommend_filters_minimum_votes(model):
    """Verify minimum rating count filtering."""

    movies = model.recommend(
        movie_id=1,
        min_votes=2
    )

    assert {
        movie["movie_id"] for movie in movies
    } == {2, 4}


def test_recommend_filters_by_genre(model):
    """Verify filtering by a specific genre."""

    movies = model.recommend(
        movie_id=1,
        genre="Sci-Fi"
    )

    assert {
        movie["movie_id"] for movie in movies
    } == {2, 6}


def test_recommend_filters_genre_case_insensitively(model):
    """Verify case-insensitive genre matching."""

    movies = model.recommend(
        movie_id=1,
        genre="sci-fi"
    )

    assert len(movies) == 2


def test_recommend_strips_genre_whitespace(model):
    """Verify that surrounding whitespace is ignored."""

    movies = model.recommend(
        movie_id=1,
        genre="  Sci-Fi  "
    )

    assert len(movies) == 2


def test_recommend_handles_unknown_genre(model):
    """Verify that unknown genres return no recommendations."""

    assert model.recommend(
        movie_id=1,
        genre="Unknown Genre"
    ) == []


def test_recommend_combines_filters(model):
    """Verify combined similarity, genre and vote filters."""

    movies = model.recommend(
        movie_id=1,
        genre="Sci-Fi",
        min_similarity=0.9,
        min_votes=2
    )

    assert len(movies) == 1
    assert movies[0]["movie_id"] == 2


def test_recommend_handles_high_vote_threshold(model):
    """Verify that excessive vote thresholds return no results."""

    assert model.recommend(
        movie_id=1,
        min_votes=100
    ) == []


def test_recommend_excludes_zero_similarity(model):
    """Verify exclusion of unrelated movies at threshold zero."""

    movies = model.recommend(
        movie_id=1,
        min_similarity=0.0
    )

    assert all(
        movie["similarity_score"] > 0
        for movie in movies
    )

    assert 3 not in {
        movie["movie_id"] for movie in movies
    }


# ============================================================
# 08. PAGINATION
# ============================================================

def test_recommend_respects_limit(model):
    """Verify result limits."""

    movies = model.recommend(
        movie_id=1,
        limit=1
    )

    assert len(movies) == 1


def test_recommend_respects_offset(model):
    """Verify pagination offsets."""

    all_movies = model.recommend(movie_id=1)

    page = model.recommend(
        movie_id=1,
        limit=1,
        offset=1
    )

    assert page == all_movies[1:2]


def test_recommend_pages_do_not_overlap(model):
    """Verify distinct recommendations across pages."""

    first = model.recommend(
        movie_id=1,
        limit=2
    )

    second = model.recommend(
        movie_id=1,
        limit=2,
        offset=2
    )

    first_ids = {
        movie["movie_id"] for movie in first
    }

    second_ids = {
        movie["movie_id"] for movie in second
    }

    assert first_ids.isdisjoint(second_ids)


def test_recommend_handles_excessive_offset(model):
    """Verify empty results beyond the available candidates."""

    assert model.recommend(
        movie_id=1,
        offset=100
    ) == []


# ============================================================
# 09. PARAMETER VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, 1.5, "10", True]
)
def test_recommend_rejects_invalid_limits(model, limit):
    """Verify invalid pagination limit rejection."""

    with pytest.raises(ValueError, match="Limit"):
        model.recommend(
            movie_id=1,
            limit=limit
        )


@pytest.mark.parametrize(
    "offset",
    [-1, 1.5, "10", True]
)
def test_recommend_rejects_invalid_offsets(model, offset):
    """Verify invalid offset rejection."""

    with pytest.raises(ValueError, match="Offset"):
        model.recommend(
            movie_id=1,
            offset=offset
        )


@pytest.mark.parametrize(
    "similarity",
    [-0.1, 1.1, float("nan"), float("inf"), float("-inf")]
)
def test_recommend_rejects_invalid_similarity(
    model, similarity
):
    """Verify invalid similarity threshold rejection."""

    with pytest.raises(
        ValueError,
        match="Minimum similarity"
    ):
        model.recommend(
            movie_id=1,
            min_similarity=similarity
        )


@pytest.mark.parametrize(
    "min_votes",
    [-1, 1.5, "10", True]
)
def test_recommend_rejects_invalid_vote_counts(
    model, min_votes
):
    """Verify invalid vote count rejection."""

    with pytest.raises(
        ValueError,
        match="Minimum votes"
    ):
        model.recommend(
            movie_id=1,
            min_votes=min_votes
        )


# ============================================================
# 10. EDGE CASES AND DATA INTEGRITY
# ============================================================

def test_recommend_handles_unknown_movie(model):
    """Verify handling of unknown source movies."""

    assert model.recommend(movie_id=999) == []


def test_recommend_handles_missing_features(model):
    """Verify handling of source movies without features."""

    assert model.recommend(movie_id=5) == []


def test_model_handles_empty_database(tmp_path):
    """Verify safe initialization with an empty catalog."""

    path = tmp_path / "empty.db"

    initialize_database(path)

    model = ContentBasedRecommender(path)

    assert model.feature_matrix.shape == (0, 0)
    assert model.get_model_stats()["total_movies"] == 0
    assert model.recommend(movie_id=1) == []


def test_recommend_preserves_feature_matrix(model):
    """Verify that inference does not modify model features."""

    original = model.feature_matrix.copy()

    model.recommend(movie_id=1)

    np.testing.assert_array_equal(
        original,
        model.feature_matrix
    )


def test_recommend_preserves_cached_metadata(model):
    """Verify isolation of returned recommendation metadata."""

    movies = model.recommend(movie_id=1)

    movies[0]["genres"].append("Modified")

    assert "Modified" not in model.movies[2]["genres"]


def test_recommend_preserves_database(model):
    """Verify that recommendation queries preserve database data."""

    before = model.repository.get_catalog_stats()

    model.recommend(movie_id=1)
    model.get_similarity(1, 2)
    model.fit()

    after = model.repository.get_catalog_stats()

    assert before == after
