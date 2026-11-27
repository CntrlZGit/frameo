
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit and integration tests for the hybrid recommendation engine."""

from contextlib import closing

import numpy as np
import pytest

from frameo.storage.database import (
    get_connection,
    initialize_database,
)

from frameo.recommendations.hybrid import (
    HybridRecommender,
    normalize_rating,
    normalize_weights,
    DEFAULT_COLLABORATIVE_WEIGHT,
    DEFAULT_CONTENT_WEIGHT,
    DEFAULT_POPULARITY_WEIGHT,
    DEFAULT_POSITIVE_THRESHOLD,
    DEFAULT_NEGATIVE_THRESHOLD,
    DEFAULT_NEGATIVE_PENALTY,
)

from test_collaborative import (
    sample_datasets,
    database_path,
    new_user_ratings,
)


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def model(database_path):
    """Create a fitted hybrid recommendation engine."""

    return HybridRecommender(database_path)


# ============================================================
# 01. RATING NORMALIZATION
# ============================================================

@pytest.mark.parametrize(
    "rating, expected",
    [
        (0.5, 0.0),
        (1.0, 1 / 9),
        (1.5, 2 / 9),
        (2.0, 3 / 9),
        (2.5, 4 / 9),
        (3.0, 5 / 9),
        (3.5, 6 / 9),
        (4.0, 7 / 9),
        (4.5, 8 / 9),
        (5.0, 1.0),
    ]
)
def test_normalize_rating(rating, expected):
    """Verify normalization across the MovieLens rating scale."""

    assert normalize_rating(rating) == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "rating",
    [
        0.0,
        -1.0,
        5.5,
        float("nan"),
        float("inf"),
        float("-inf"),
        "4.5",
        None,
        True,
    ]
)
def test_normalize_rating_rejects_invalid_values(rating):
    """Verify rating normalization validation."""

    with pytest.raises(
        ValueError,
        match="Rating must be between"
    ):
        normalize_rating(rating)


def test_normalize_rating_accepts_continuous_predictions():
    """Verify normalization of non-discrete predicted ratings."""

    assert normalize_rating(2.75) == pytest.approx(
        0.5
    )


# ============================================================
# 02. WEIGHT NORMALIZATION
# ============================================================

def test_normalize_default_weights():
    """Verify the default weight distribution."""

    weights = normalize_weights(
        0.2,
        0.2,
        0.6
    )

    assert weights == pytest.approx({
        "collaborative": 0.2,
        "content": 0.2,
        "popularity": 0.6,
    })


def test_normalize_relative_weights():
    """Verify normalization of relative weights."""

    weights = normalize_weights(
        4,
        4,
        2
    )

    assert weights == pytest.approx({
        "collaborative": 0.4,
        "content": 0.4,
        "popularity": 0.2,
    })


def test_normalized_weights_sum_to_one():
    """Verify conservation of total weight."""

    weights = normalize_weights(
        3,
        7,
        11
    )

    assert sum(weights.values()) == pytest.approx(
        1.0
    )


@pytest.mark.parametrize(
    "values, active_algorithm",
    [
        ((1, 0, 0), "collaborative"),
        ((0, 1, 0), "content"),
        ((0, 0, 1), "popularity"),
    ]
)
def test_normalize_single_algorithm(
    values,
    active_algorithm
):
    """Verify single-algorithm configurations."""

    weights = normalize_weights(*values)

    assert weights[active_algorithm] == 1.0

    assert sum(weights.values()) == 1.0


@pytest.mark.parametrize(
    "values",
    [
        (-1, 1, 1),
        (1, -1, 1),
        (1, 1, -1),
        (float("nan"), 1, 1),
        (1, float("inf"), 1),
        (1, 1, float("-inf")),
        ("4", 1, 1),
        (None, 1, 1),
        (True, 1, 1),
    ]
)
def test_normalize_weights_rejects_invalid_values(values):
    """Verify rejection of invalid algorithm weights."""

    with pytest.raises(
        ValueError,
        match="Recommendation weights"
    ):
        normalize_weights(*values)


@pytest.mark.parametrize(
    "values",
    [
        (0, 0, 0),
        (1e308, 1e308, 1e308),
    ]
)
def test_normalize_weights_rejects_invalid_total(values):
    """Verify validation of the total algorithm weight."""

    with pytest.raises(
        ValueError,
        match="At least one recommendation weight"
    ):
        normalize_weights(*values)


# ============================================================
# 03. MODEL INITIALIZATION
# ============================================================

def test_model_initializes(model):
    """Verify successful hybrid model initialization."""

    assert len(model.movie_ids) == 7

    assert len(
        model.collaborative_model.user_ids
    ) == 5


def test_model_initializes_all_algorithms(model):
    """Verify initialization of the three recommendation models."""

    assert model.popularity_model is not None
    assert model.content_model is not None
    assert model.collaborative_model is not None


def test_model_uses_default_weights(model):
    """Verify default algorithm configuration."""

    assert model.weights == pytest.approx({
        "collaborative": DEFAULT_COLLABORATIVE_WEIGHT,
        "content": DEFAULT_CONTENT_WEIGHT,
        "popularity": DEFAULT_POPULARITY_WEIGHT,
    })


def test_model_uses_default_thresholds(model):
    """Verify default preference configuration."""

    assert (
        model.positive_threshold
        == DEFAULT_POSITIVE_THRESHOLD
    )

    assert (
        model.negative_threshold
        == DEFAULT_NEGATIVE_THRESHOLD
    )

    assert (
        model.negative_penalty
        == DEFAULT_NEGATIVE_PENALTY
    )


def test_model_accepts_custom_weights(database_path):
    """Verify configurable recommendation weights."""

    model = HybridRecommender(
        database_path,
        collaborative_weight=5,
        content_weight=3,
        popularity_weight=2,
    )

    assert model.weights == pytest.approx({
        "collaborative": 0.5,
        "content": 0.3,
        "popularity": 0.2,
    })


def test_model_accepts_custom_thresholds(database_path):
    """Verify configurable preference thresholds."""

    model = HybridRecommender(
        database_path,
        positive_threshold=4.5,
        negative_threshold=2.0,
        negative_penalty=0.25,
    )

    assert model.positive_threshold == 4.5
    assert model.negative_threshold == 2.0
    assert model.negative_penalty == 0.25


def test_model_rejects_missing_database(tmp_path):
    """Verify handling of missing SQLite databases."""

    with pytest.raises(FileNotFoundError):

        HybridRecommender(
            tmp_path / "missing.db"
        )


@pytest.mark.parametrize(
    "positive, negative",
    [
        (4.0, 4.0),
        (3.0, 4.0),
        (2.0, 5.0),
    ]
)
def test_model_rejects_invalid_threshold_order(
    database_path,
    positive,
    negative,
):
    """Verify that preference thresholds cannot overlap."""

    with pytest.raises(
        ValueError,
        match="Negative threshold must be lower"
    ):
        HybridRecommender(
            database_path,
            positive_threshold=positive,
            negative_threshold=negative,
        )


@pytest.mark.parametrize(
    "threshold",
    [
        0.0,
        5.5,
        float("nan"),
        float("inf"),
        "4",
        True,
    ]
)
def test_model_rejects_invalid_positive_threshold(
    database_path,
    threshold,
):
    """Verify positive preference threshold validation."""

    with pytest.raises(ValueError):

        HybridRecommender(
            database_path,
            positive_threshold=threshold,
        )


@pytest.mark.parametrize(
    "threshold",
    [
        0.0,
        5.5,
        float("nan"),
        float("inf"),
        "2",
        True,
    ]
)
def test_model_rejects_invalid_negative_threshold(
    database_path,
    threshold,
):
    """Verify negative preference threshold validation."""

    with pytest.raises(ValueError):

        HybridRecommender(
            database_path,
            negative_threshold=threshold,
        )


@pytest.mark.parametrize(
    "penalty",
    [
        -0.1,
        1.1,
        float("nan"),
        float("inf"),
        "0.5",
        None,
        True,
    ]
)
def test_model_rejects_invalid_negative_penalty(
    database_path,
    penalty,
):
    """Verify negative preference penalty validation."""

    with pytest.raises(
        ValueError,
        match="Negative penalty"
    ):
        HybridRecommender(
            database_path,
            negative_penalty=penalty,
        )


# ============================================================
# 04. CATALOG AND POPULARITY SCORES
# ============================================================

def test_catalog_contains_all_movies(model):
    """Verify complete movie catalog construction."""

    assert set(model.movies) == set(range(1, 8))


def test_catalog_preserves_movie_order(model):
    """Verify deterministic movie ordering."""

    assert model.movie_ids == list(range(1, 8))


def test_catalog_index_mapping(model):
    """Verify movie identifier mapping."""

    assert model.movie_index == {
        movie_id: movie_id - 1
        for movie_id in range(1, 8)
    }


def test_catalog_preserves_movie_metadata(model):
    """Verify preservation of movie metadata."""

    movie = model.movies[1]

    assert movie["title"] == "Alpha"
    assert movie["release_year"] == 2000
    assert movie["genres"] == ["Action", "Sci-Fi"]


def test_catalog_metadata_is_independent(model):
    """Verify isolation of catalog metadata."""

    assert (
        model.movies[1]["genres"]
        is not model.content_model.movies[1]["genres"]
    )


def test_popularity_scores_exclude_unrated_movies(model):
    """Verify exclusion of movies without historical ratings."""

    assert set(model.popularity_scores) == {
        1, 2, 3, 4, 5, 6
    }


def test_popularity_scores_are_normalized(model):
    """Verify normalized popularity score boundaries."""

    assert all(
        0 <= score <= 1
        for score in model.popularity_scores.values()
    )


def test_popularity_score_matches_weighted_formula(model):
    """Verify weighted popularity score calculation."""

    movie_id = 4

    position = model.collaborative_model.movie_index[
        movie_id
    ]

    ratings = (
        model.collaborative_model.rating_matrix[:, position]
    )

    observed = ratings[ratings > 0]

    prior_weight = model.popularity_model.prior_weight

    global_average = (
        model.popularity_model.get_global_average()
    )

    weighted_rating = (
        float(observed.sum())
        + prior_weight * global_average
    ) / (
        len(observed) + prior_weight
    )

    expected = normalize_rating(weighted_rating)

    assert model.popularity_scores[
        movie_id
    ] == pytest.approx(expected)


def test_popularity_scores_are_reproducible(model):
    """Verify reproducibility of cached popularity scores."""

    original = model.popularity_scores.copy()

    model._build_popularity_scores()

    assert model.popularity_scores == original


# ============================================================
# 05. MODEL STATISTICS
# ============================================================

@pytest.mark.parametrize(
    "field, expected",
    [
        ("total_movies", 7),
        ("total_users", 5),
        ("popularity_candidates", 6),
        ("positive_threshold", 4.0),
        ("negative_threshold", 2.5),
        ("negative_penalty", 0.5),
    ]
)
def test_model_statistics(model, field, expected):
    """Verify reported hybrid engine statistics."""

    assert model.get_model_stats()[field] == expected


def test_model_statistics_include_component_models(model):
    """Verify availability of component model statistics."""

    stats = model.get_model_stats()

    assert "content_model" in stats
    assert "collaborative_model" in stats

    assert stats["content_model"]["total_movies"] == 7

    assert (
        stats["collaborative_model"]["total_users"]
        == 5
    )


def test_model_statistics_protect_configuration(model):
    """Verify isolation of returned weight dictionaries."""

    stats = model.get_model_stats()

    stats["weights"]["content"] = 999

    assert model.weights["content"] == DEFAULT_CONTENT_WEIGHT


# ============================================================
# 06. USER PREFERENCES
# ============================================================

def test_split_preferences(model):
    """Verify separation of positive and negative preferences."""

    positive, negative = model._split_preferences({
        1: 5.0,
        2: 4.0,
        3: 1.0,
        4: 3.0,
        5: 2.5,
    })

    assert positive == {
        1: 5.0,
        2: 4.0,
    }

    assert negative == {
        3: 1.0,
        5: 2.5,
    }


def test_split_preferences_handles_empty_profile(model):
    """Verify handling of an empty rating profile."""

    assert model._split_preferences({}) == ({}, {})


def test_split_preferences_ignores_neutral_ratings(model):
    """Verify exclusion of neutral ratings."""

    assert model._split_preferences({
        1: 3.0,
        2: 3.5,
    }) == ({}, {})


def test_split_preferences_includes_threshold_boundaries(model):
    """Verify inclusive preference threshold boundaries."""

    positive, negative = model._split_preferences({
        1: 4.0,
        2: 2.5,
    })

    assert positive == {1: 4.0}
    assert negative == {2: 2.5}


def test_split_preferences_respects_custom_thresholds(
    database_path
):
    """Verify custom preference threshold behavior."""

    model = HybridRecommender(
        database_path,
        positive_threshold=4.5,
        negative_threshold=2.0,
    )

    positive, negative = model._split_preferences({
        1: 4.0,
        2: 4.5,
        3: 2.0,
        4: 2.5,
    })

    assert positive == {2: 4.5}
    assert negative == {3: 2.0}


# ============================================================
# 07. CONTENT PREFERENCE VECTORS
# ============================================================

def test_preference_vector_is_normalized(model):
    """Verify unit-length preference vector construction."""

    vector = model._build_preference_vector({
        1: 5.0,
        2: 4.5,
    })

    assert vector is not None

    assert np.linalg.norm(vector) == pytest.approx(
        1.0
    )


def test_preference_vector_has_expected_dimensions(model):
    """Verify compatibility with the movie feature matrix."""

    vector = model._build_preference_vector({
        1: 5.0,
    })

    assert vector.shape == (
        model.content_model.feature_matrix.shape[1],
    )


def test_preference_vector_contains_finite_values(model):
    """Verify numerical stability."""

    vector = model._build_preference_vector({
        1: 5.0,
        2: 4.0,
    })

    assert np.isfinite(vector).all()


def test_single_movie_vector_matches_movie_features(model):
    """Verify single-movie preference representation."""

    vector = model._build_preference_vector({
        1: 5.0,
    })

    features = model.content_model.feature_matrix[
        model.movie_index[1]
    ]

    np.testing.assert_allclose(
        vector,
        features,
        atol=1e-6
    )


def test_preference_vector_handles_empty_preferences(model):
    """Verify handling of unavailable preferences."""

    assert model._build_preference_vector({}) is None


def test_negative_preference_vector_is_normalized(model):
    """Verify negative profile normalization."""

    vector = model._build_preference_vector(
        {3: 1.0},
        negative=True
    )

    assert vector is not None

    assert np.linalg.norm(vector) == pytest.approx(
        1.0
    )


def test_preference_vector_preserves_feature_matrix(model):
    """Verify that preference construction is non-destructive."""

    original = model.content_model.feature_matrix.copy()

    model._build_preference_vector({
        1: 5.0,
        2: 4.0,
    })

    np.testing.assert_array_equal(
        original,
        model.content_model.feature_matrix
    )


# ============================================================
# 08. CONTENT-BASED SCORING
# ============================================================

def test_content_scores_are_normalized(model):
    """Verify content score boundaries."""

    scores = model._get_content_scores({
        1: 5.0,
    })

    assert scores

    assert all(
        0 <= score <= 1
        for score in scores.values()
    )


def test_content_scores_exclude_rated_movies(model):
    """Verify exclusion of previously rated movies."""

    scores = model._get_content_scores({
        1: 5.0,
        2: 4.5,
    })

    assert 1 not in scores
    assert 2 not in scores


def test_content_scores_prefer_similar_movies(model):
    """Verify relevance of movie feature similarity."""

    scores = model._get_content_scores({
        1: 5.0,
    })

    assert scores[4] > scores[5]


def test_content_scores_handle_empty_profile(model):
    """Verify handling of unavailable content preferences."""

    assert model._get_content_scores({}) == {}


def test_content_scores_handle_negative_only_profile(model):
    """Verify behavior without positive preference evidence."""

    assert model._get_content_scores({
        1: 1.0,
        2: 2.0,
    }) == {}


def test_content_scores_handle_neutral_only_profile(model):
    """Verify handling of neutral-only profiles."""

    assert model._get_content_scores({
        1: 3.0,
        2: 3.5,
    }) == {}


def test_negative_preferences_reduce_content_scores(model):
    """Verify the effect of negative content preferences."""

    original = model._get_content_scores({
        1: 5.0,
    })

    adjusted = model._get_content_scores({
        1: 5.0,
        2: 1.0,
    })

    assert adjusted[4] < original[4]


def test_negative_preferences_never_increase_scores(model):
    """Verify monotonic behavior of negative penalties."""

    original = model._get_content_scores({
        1: 5.0,
    })

    adjusted = model._get_content_scores({
        1: 5.0,
        2: 1.0,
    })

    for movie_id in adjusted:

        assert (
            adjusted[movie_id]
            <= original[movie_id] + 1e-10
        )


def test_zero_negative_penalty_preserves_scores(database_path):
    """Verify that a zero penalty disables negative adjustment."""

    model = HybridRecommender(
        database_path,
        negative_penalty=0.0
    )

    original = model._get_content_scores({
        1: 5.0,
    })

    adjusted = model._get_content_scores({
        1: 5.0,
        2: 1.0,
    })

    for movie_id in adjusted:

        assert adjusted[movie_id] == pytest.approx(
            original[movie_id]
        )


def test_full_negative_penalty_remains_bounded(database_path):
    """Verify valid scores with maximum negative penalty."""

    model = HybridRecommender(
        database_path,
        negative_penalty=1.0
    )

    scores = model._get_content_scores({
        1: 5.0,
        2: 1.0,
    })

    assert all(
        0 <= score <= 1
        for score in scores.values()
    )


# ============================================================
# 09. COLLABORATIVE SCORING
# ============================================================

def test_collaborative_scores_are_normalized(
    model,
    new_user_ratings,
):
    """Verify collaborative score normalization."""

    scores = model._get_collaborative_scores(
        new_user_ratings,
        min_support=2,
        exclude_user_id=1,
    )

    assert scores

    assert all(
        0 <= movie["score"] <= 1
        for movie in scores.values()
    )


def test_collaborative_scores_exclude_rated_movies(
    model,
    new_user_ratings,
):
    """Verify exclusion of previously rated movies."""

    scores = model._get_collaborative_scores(
        new_user_ratings,
        min_support=2,
    )

    assert set(scores).isdisjoint(
        new_user_ratings
    )


def test_collaborative_scores_preserve_predictions(
    model,
    new_user_ratings,
):
    """Verify consistency with collaborative rating predictions."""

    scores = model._get_collaborative_scores(
        new_user_ratings,
        min_support=2,
        exclude_user_id=1,
    )

    for movie in scores.values():

        assert movie["score"] == pytest.approx(
            normalize_rating(
                movie["predicted_rating"]
            )
        )


def test_collaborative_scores_include_support(
    model,
    new_user_ratings,
):
    """Verify supporting neighbor evidence."""

    scores = model._get_collaborative_scores(
        new_user_ratings,
        min_support=2,
        exclude_user_id=1,
    )

    assert all(
        movie["neighbor_support"] >= 2
        for movie in scores.values()
    )


def test_collaborative_scores_handle_empty_profile(model):
    """Verify handling of users without ratings."""

    assert model._get_collaborative_scores(
        {},
        min_support=2,
    ) == {}


def test_collaborative_scores_handle_insufficient_profile(model):
    """Verify minimum profile size requirements."""

    assert model._get_collaborative_scores(
        {1: 5.0},
        min_support=2,
    ) == {}


def test_collaborative_scores_handle_constant_profile(model):
    """Verify handling of profiles without rating variation."""

    assert model._get_collaborative_scores(
        {1: 5.0, 2: 5.0, 3: 5.0},
        min_support=2,
    ) == {}


def test_collaborative_scores_respect_minimum_support(
    model,
    new_user_ratings,
):
    """Verify minimum supporting neighbor requirements."""

    assert model._get_collaborative_scores(
        new_user_ratings,
        min_support=3,
        exclude_user_id=1,
    ) == {}


# ============================================================
# 10. ADAPTIVE WEIGHT REDISTRIBUTION
# ============================================================

@pytest.mark.parametrize(
    "availability, expected",
    [
        (
            (True, True, True),
            (0.2, 0.2, 0.6),
        ),
        (
            (False, True, True),
            (0.0, 0.25, 0.75),
        ),
        (
            (True, False, True),
            (0.25, 0.0, 0.75),
        ),
        (
            (True, True, False),
            (0.5, 0.5, 0.0),
        ),
        (
            (True, False, False),
            (1.0, 0.0, 0.0),
        ),
        (
            (False, True, False),
            (0.0, 1.0, 0.0),
        ),
        (
            (False, False, True),
            (0.0, 0.0, 1.0),
        ),
        (
            (False, False, False),
            (0.0, 0.0, 0.0),
        ),
    ]
)
def test_active_weight_redistribution(
    model,
    availability,
    expected,
):
    """Verify all possible algorithm availability combinations."""

    weights = model._get_active_weights(
        *availability
    )

    assert weights == pytest.approx({
        "collaborative": expected[0],
        "content": expected[1],
        "popularity": expected[2],
    })


def test_active_weights_preserve_configuration(model):
    """Verify that adaptive weights do not mutate base weights."""

    original = model.weights.copy()

    model._get_active_weights(
        False,
        True,
        True,
    )

    assert model.weights == original


def test_active_weights_allow_final_popularity_fallback(
    database_path
):
    """Verify cold-start fallback with zero popularity weight."""

    model = HybridRecommender(
        database_path,
        collaborative_weight=1,
        content_weight=0,
        popularity_weight=0,
    )

    weights = model._get_active_weights(
        False,
        False,
        True,
    )

    assert weights == {
        "collaborative": 0.0,
        "content": 0.0,
        "popularity": 1.0,
    }


# ============================================================
# 11. HYBRID SCORE CALCULATION
# ============================================================

def test_hybrid_score_matches_weighted_formula(model):
    """Verify mathematical correctness of weighted scoring."""

    score = model._calculate_hybrid_score(
        collaborative_score=0.8,
        content_score=0.6,
        popularity_score=0.9,
        active_weights=model.weights,
    )

    assert score == pytest.approx(
        0.2 * 0.8 + 0.2 * 0.6 + 0.6 * 0.9
    )


def test_hybrid_score_handles_missing_evidence(model):
    """Verify candidate-level missing evidence behavior."""

    score = model._calculate_hybrid_score(
        collaborative_score=None,
        content_score=0.6,
        popularity_score=0.9,
        active_weights=model.weights,
    )

    assert score == pytest.approx(
        0.2 * 0.6 + 0.6 * 0.9
    )


def test_hybrid_score_handles_all_missing_evidence(model):
    """Verify handling of unavailable candidate scores."""

    assert model._calculate_hybrid_score(
        collaborative_score=None,
        content_score=None,
        popularity_score=None,
        active_weights=model.weights,
    ) == 0.0


def test_hybrid_score_upper_boundary(model):
    """Verify maximum normalized hybrid score."""

    score = model._calculate_hybrid_score(
        collaborative_score=1.0,
        content_score=1.0,
        popularity_score=1.0,
        active_weights=model.weights,
    )

    assert score == pytest.approx(1.0)


def test_hybrid_score_lower_boundary(model):
    """Verify minimum normalized hybrid score."""

    assert model._calculate_hybrid_score(
        collaborative_score=0.0,
        content_score=0.0,
        popularity_score=0.0,
        active_weights=model.weights,
    ) == 0.0


# ============================================================
# 12. RECOMMENDATION EXPLANATIONS
# ============================================================

@pytest.mark.parametrize(
    "scores, expected",
    [
        (
            (0.9, 0.2, 0.2),
            "Recommended by users with similar",
        ),
        (
            (0.2, 0.9, 0.2),
            "Matches characteristics of movies",
        ),
        (
            (0.1, 0.1, 0.9),
            "Well-rated by the MovieLens community",
        ),
        (
            (None, None, None),
            "Matches the selected catalog filters.",
        ),
    ]
)
def test_recommendation_reason(model, scores, expected):
    """Verify explanations based on dominant contributions."""

    reason = model._get_recommendation_reason(
        collaborative_score=scores[0],
        content_score=scores[1],
        popularity_score=scores[2],
        active_weights=model.weights,
    )

    assert reason.startswith(expected)


def test_recommendation_reason_uses_weighted_contributions(model):
    """Verify explanations use weighted rather than raw scores."""

    reason = model._get_recommendation_reason(
        collaborative_score=0.8,
        content_score=0.1,
        popularity_score=0.4,
        active_weights=model.weights,
    )

    assert reason.startswith(
        "Well-rated by the MovieLens community"
    )


@pytest.mark.parametrize(
    "values, expected",
    [
        ((0.4, 0.4, 0.2), "hybrid"),
        ((0.0, 0.5, 0.5), "hybrid"),
        ((1.0, 0.0, 0.0), "collaborative"),
        ((0.0, 1.0, 0.0), "content_based"),
        ((0.0, 0.0, 1.0), "popularity"),
        ((0.0, 0.0, 0.0), "unavailable"),
    ]
)
def test_recommendation_type(model, values, expected):
    """Verify recommendation strategy identification."""

    weights = dict(zip(
        ["collaborative", "content", "popularity"],
        values,
    ))

    assert model._get_recommendation_type(
        weights
    ) == expected


# ============================================================
# 13. HYBRID RECOMMENDATION GENERATION
# ============================================================

def test_hybrid_recommendations_are_generated(
    model,
    new_user_ratings,
):
    """Verify successful personalized recommendation generation."""

    movies = model.recommend_from_ratings(
        new_user_ratings,
        min_votes=0,
        min_support=2,
    )

    assert movies


def test_hybrid_recommendations_exclude_rated_movies(
    model,
    new_user_ratings,
):
    """Verify exclusion of previously rated movies."""

    movies = model.recommend_from_ratings(
        new_user_ratings,
        min_votes=0,
    )

    assert all(
        movie["movie_id"] not in new_user_ratings
        for movie in movies
    )


def test_hybrid_recommendations_are_sorted(model):
    """Verify descending hybrid score ordering."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    scores = [
        movie["hybrid_score"]
        for movie in movies
    ]

    assert scores == sorted(
        scores,
        reverse=True
    )


def test_hybrid_recommendations_have_unique_movies(model):
    """Verify absence of duplicate movie recommendations."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    movie_ids = [
        movie["movie_id"]
        for movie in movies
    ]

    assert len(movie_ids) == len(set(movie_ids))


def test_hybrid_recommendations_have_valid_scores(model):
    """Verify normalized hybrid score boundaries."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    assert movies

    assert all(
        0 <= movie["hybrid_score"] <= 1
        for movie in movies
    )


def test_hybrid_recommendations_include_all_fields(model):
    """Verify the hybrid recommendation response structure."""

    movie = model.recommend(
        1,
        min_votes=0,
    )[0]

    expected_fields = {
        "movie_id",
        "title",
        "original_title",
        "release_year",
        "imdb_id",
        "tmdb_id",
        "average_rating",
        "rating_count",
        "genres",
        "hybrid_score",
        "collaborative_score",
        "content_score",
        "popularity_score",
        "predicted_rating",
        "neighbor_support",
        "confidence_score",
        "active_weights",
        "recommendation_type",
        "recommendation_reason",
    }

    assert expected_fields.issubset(
        movie.keys()
    )


def test_hybrid_recommendations_include_explanations(model):
    """Verify nonempty recommendation explanations."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    assert all(
        isinstance(
            movie["recommendation_reason"],
            str
        )
        and movie["recommendation_reason"]
        for movie in movies
    )


def test_hybrid_recommendations_preserve_active_weights(model):
    """Verify consistent weighting across eligible candidates."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    assert all(
        movie["active_weights"]
        == pytest.approx(model.weights)
        for movie in movies
    )


def test_hybrid_recommendations_match_reported_components(model):
    """Verify consistency between reported component scores."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    for movie in movies:

        expected = (
            (movie["collaborative_score"] or 0.0)
            * movie["active_weights"]["collaborative"]

            + (movie["content_score"] or 0.0)
            * movie["active_weights"]["content"]

            + (movie["popularity_score"] or 0.0)
            * movie["active_weights"]["popularity"]
        )

        assert movie["hybrid_score"] == pytest.approx(
            expected,
            abs=1e-4,
        )


def test_hybrid_recommendations_are_deterministic(model):
    """Verify reproducible recommendation results."""

    assert model.recommend(
        1,
        min_votes=0,
    ) == model.recommend(
        1,
        min_votes=0,
    )


def test_historical_profile_matches_external_profile(
    model,
    new_user_ratings,
):
    """Verify equivalent results for equivalent profiles."""

    historical = model.recommend(
        1,
        min_votes=0,
    )

    external = model.recommend_from_ratings(
        new_user_ratings,
        min_votes=0,
        exclude_user_id=1,
    )

    assert historical == external


# ============================================================
# 14. COLD START AND ADAPTIVE STRATEGIES
# ============================================================

def test_cold_start_returns_recommendations(model):
    """Verify recommendations for users without ratings."""

    assert model.recommend_cold_start(
        min_votes=0,
    )


def test_cold_start_uses_popularity(model):
    """Verify automatic popularity-based fallback."""

    movies = model.recommend_cold_start(
        min_votes=0,
    )

    assert all(
        movie["recommendation_type"] == "popularity"
        for movie in movies
    )


def test_cold_start_uses_popularity_only_weights(model):
    """Verify cold-start weight redistribution."""

    movies = model.recommend_cold_start(
        min_votes=0,
    )

    assert all(
        movie["active_weights"] == {
            "collaborative": 0.0,
            "content": 0.0,
            "popularity": 1.0,
        }
        for movie in movies
    )


def test_cold_start_matches_popularity_ranking(model):
    """Verify ranking consistency with the popularity model."""

    hybrid = model.recommend_cold_start(
        limit=6,
        min_votes=1,
    )

    popularity = model.popularity_model.recommend(
        limit=6,
        min_votes=1,
    )

    assert [
        movie["movie_id"] for movie in hybrid
    ] == [
        movie["movie_id"] for movie in popularity
    ]


def test_cold_start_scores_match_popularity_scores(model):
    """Verify consistency of popularity-only scoring."""

    movies = model.recommend_cold_start(
        min_votes=0,
    )

    for movie in movies:

        assert (
            movie["hybrid_score"]
            == movie["popularity_score"]
        )


def test_cold_start_has_no_collaborative_prediction(model):
    """Verify absence of unsupported personalized predictions."""

    movies = model.recommend_cold_start(
        min_votes=0,
    )

    assert all(
        movie["predicted_rating"] is None
        and movie["collaborative_score"] is None
        and movie["content_score"] is None
        and movie["neighbor_support"] == 0
        and movie["confidence_score"] == 0.0
        for movie in movies
    )


def test_single_rating_uses_content_and_popularity(model):
    """Verify personalization with limited user history."""

    movies = model.recommend_from_ratings(
        {1: 5.0},
        min_votes=0,
    )

    assert movies

    for movie in movies:

        assert movie["active_weights"] == pytest.approx({
            "collaborative": 0.0,
            "content": 0.25,
            "popularity": 0.75,
        })


def test_negative_only_profile_uses_popularity(model):
    """Verify fallback without positive content evidence."""

    movies = model.recommend_from_ratings(
        {1: 1.0},
        min_votes=0,
    )

    assert movies

    assert all(
        movie["recommendation_type"] == "popularity"
        for movie in movies
    )


def test_neutral_only_profile_uses_popularity(model):
    """Verify fallback for neutral-only rating profiles."""

    movies = model.recommend_from_ratings(
        {1: 3.0},
        min_votes=0,
    )

    assert movies

    assert all(
        movie["recommendation_type"] == "popularity"
        for movie in movies
    )


def test_unknown_historical_user_uses_cold_start(model):
    """Verify fallback for unknown historical user identifiers."""

    assert model.recommend(
        999,
        min_votes=0,
    ) == model.recommend_cold_start(
        min_votes=0,
    )


def test_empty_profile_matches_cold_start(model):
    """Verify consistency of empty-profile recommendation methods."""

    assert model.recommend_from_ratings(
        {},
        min_votes=0,
    ) == model.recommend_cold_start(
        min_votes=0,
    )


def test_popularity_only_configuration(database_path):
    """Verify explicit popularity-only strategy."""

    model = HybridRecommender(
        database_path,
        collaborative_weight=0,
        content_weight=0,
        popularity_weight=1,
    )

    movies = model.recommend(
        1,
        min_votes=0,
    )

    assert movies

    assert all(
        movie["recommendation_type"] == "popularity"
        for movie in movies
    )


def test_content_only_configuration(database_path):
    """Verify explicit content-only strategy."""

    model = HybridRecommender(
        database_path,
        collaborative_weight=0,
        content_weight=1,
        popularity_weight=0,
    )

    movies = model.recommend_from_ratings(
        {1: 5.0},
        min_votes=0,
    )

    assert movies

    assert all(
        movie["recommendation_type"] == "content_based"
        for movie in movies
    )


def test_collaborative_only_configuration(database_path):
    """Verify explicit collaborative-only strategy."""

    model = HybridRecommender(
        database_path,
        collaborative_weight=1,
        content_weight=0,
        popularity_weight=0,
    )

    movies = model.recommend(
        1,
        min_votes=0,
    )

    assert movies

    assert all(
        movie["recommendation_type"] == "collaborative"
        for movie in movies
    )


# ============================================================
# 15. FILTERING
# ============================================================

def test_hybrid_filters_by_genre(model):
    """Verify genre filtering."""

    movies = model.recommend(
        1,
        genre="Sci-Fi",
        min_votes=0,
    )

    assert movies

    assert all(
        "Sci-Fi" in movie["genres"]
        for movie in movies
    )


def test_hybrid_genre_filter_is_case_insensitive(model):
    """Verify case-insensitive genre matching."""

    assert model.recommend(
        1,
        genre="sci-fi",
        min_votes=0,
    ) == model.recommend(
        1,
        genre="Sci-Fi",
        min_votes=0,
    )


def test_hybrid_genre_filter_strips_whitespace(model):
    """Verify whitespace normalization."""

    assert model.recommend(
        1,
        genre="  Sci-Fi  ",
        min_votes=0,
    ) == model.recommend(
        1,
        genre="Sci-Fi",
        min_votes=0,
    )


def test_hybrid_handles_unknown_genre(model):
    """Verify empty results for unknown genres."""

    assert model.recommend(
        1,
        genre="Unknown Genre",
        min_votes=0,
    ) == []


def test_hybrid_filters_minimum_votes(model):
    """Verify minimum global rating count requirements."""

    movies = model.recommend(
        1,
        min_votes=4,
    )

    assert [
        movie["movie_id"]
        for movie in movies
    ] == [4]


def test_hybrid_handles_excessive_minimum_votes(model):
    """Verify handling of an empty eligible catalog."""

    assert model.recommend(
        1,
        min_votes=100,
    ) == []


def test_hybrid_minimum_support_disables_collaborative(model):
    """Verify fallback when collaborative evidence is insufficient."""

    movies = model.recommend(
        1,
        min_votes=0,
        min_support=100,
    )

    assert movies

    assert all(
        movie["active_weights"]["collaborative"] == 0.0
        for movie in movies
    )


def test_hybrid_combines_filters(model):
    """Verify simultaneous genre and rating count filtering."""

    movies = model.recommend(
        1,
        min_votes=4,
        min_support=2,
        genre="Sci-Fi",
    )

    assert [
        movie["movie_id"]
        for movie in movies
    ] == [4]


def test_cold_start_supports_genre_filtering(model):
    """Verify genre filtering for new users."""

    movies = model.recommend_cold_start(
        min_votes=0,
        genre="Sci-Fi",
    )

    assert movies

    assert all(
        "Sci-Fi" in movie["genres"]
        for movie in movies
    )


# ============================================================
# 16. PAGINATION
# ============================================================

def test_hybrid_respects_limit(model):
    """Verify recommendation result limits."""

    assert len(
        model.recommend(
            1,
            limit=1,
            min_votes=0,
        )
    ) == 1


def test_hybrid_respects_offset(model):
    """Verify recommendation offsets."""

    movies = model.recommend(
        1,
        min_votes=0,
    )

    assert model.recommend(
        1,
        limit=1,
        offset=1,
        min_votes=0,
    ) == movies[1:2]


def test_hybrid_pages_do_not_overlap(model):
    """Verify distinct paginated recommendations."""

    first = model.recommend(
        1,
        limit=2,
        min_votes=0,
    )

    second = model.recommend(
        1,
        limit=2,
        offset=2,
        min_votes=0,
    )

    assert {
        movie["movie_id"]
        for movie in first
    }.isdisjoint({
        movie["movie_id"]
        for movie in second
    })


def test_hybrid_handles_excessive_offset(model):
    """Verify offsets beyond available recommendations."""

    assert model.recommend(
        1,
        offset=100,
        min_votes=0,
    ) == []


def test_cold_start_supports_pagination(model):
    """Verify pagination of popularity-based fallback results."""

    movies = model.recommend_cold_start(
        min_votes=0,
    )

    assert model.recommend_cold_start(
        min_votes=0,
        limit=2,
        offset=2,
    ) == movies[2:4]


# ============================================================
# 17. PARAMETER VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, 1.5, "10", True]
)
def test_hybrid_rejects_invalid_limits(model, limit):
    """Verify recommendation limit validation."""

    with pytest.raises(
        ValueError,
        match="Limit"
    ):
        model.recommend(
            1,
            limit=limit,
        )


@pytest.mark.parametrize(
    "offset",
    [-1, 1.5, "10", True]
)
def test_hybrid_rejects_invalid_offsets(model, offset):
    """Verify pagination offset validation."""

    with pytest.raises(
        ValueError,
        match="Offset"
    ):
        model.recommend(
            1,
            offset=offset,
        )


@pytest.mark.parametrize(
    "value",
    [-1, 1.5, "20", True]
)
def test_hybrid_rejects_invalid_minimum_votes(model, value):
    """Verify minimum rating count validation."""

    with pytest.raises(
        ValueError,
        match="Minimum votes"
    ):
        model.recommend(
            1,
            min_votes=value,
        )


@pytest.mark.parametrize(
    "value",
    [0, -1, 1.5, "2", True]
)
def test_hybrid_rejects_invalid_minimum_support(model, value):
    """Verify supporting neighbor validation."""

    with pytest.raises(
        ValueError,
        match="Minimum support"
    ):
        model.recommend(
            1,
            min_support=value,
        )


@pytest.mark.parametrize(
    "genre",
    [123, [], {}, True]
)
def test_hybrid_rejects_invalid_genres(model, genre):
    """Verify genre parameter type validation."""

    with pytest.raises(
        ValueError,
        match="Genre must be"
    ):
        model.recommend(
            1,
            genre=genre,
        )


@pytest.mark.parametrize(
    "ratings",
    [
        None,
        [],
        "invalid",
        {999: 5.0},
        {1: 5.5},
        {1: 3.7},
        {1: True},
        {0: 4.0},
        {1: float("nan")},
    ]
)
def test_hybrid_rejects_invalid_profiles(model, ratings):
    """Verify rating profile validation."""

    with pytest.raises(ValueError):

        model.recommend_from_ratings(
            ratings,
            min_votes=0,
        )


# ============================================================
# 18. EDGE CASES AND DATA INTEGRITY
# ============================================================

def test_hybrid_handles_empty_database(tmp_path):
    """Verify model initialization with an empty catalog."""

    path = tmp_path / "empty.db"

    initialize_database(path)

    model = HybridRecommender(path)

    assert model.get_model_stats()["total_movies"] == 0
    assert model.popularity_scores == {}

    assert model.recommend_cold_start(
        min_votes=0,
    ) == []


def test_hybrid_preserves_user_profile(
    model,
    new_user_ratings,
):
    """Verify that inference preserves supplied ratings."""

    original = new_user_ratings.copy()

    model.recommend_from_ratings(
        new_user_ratings,
        min_votes=0,
    )

    assert new_user_ratings == original


def test_hybrid_preserves_content_matrix(model):
    """Verify that inference preserves content features."""

    original = model.content_model.feature_matrix.copy()

    model.recommend(
        1,
        min_votes=0,
    )

    np.testing.assert_array_equal(
        original,
        model.content_model.feature_matrix
    )


def test_hybrid_preserves_collaborative_matrix(model):
    """Verify that inference preserves historical ratings."""

    original = (
        model.collaborative_model.rating_matrix.copy()
    )

    model.recommend(
        1,
        min_votes=0,
    )

    np.testing.assert_array_equal(
        original,
        model.collaborative_model.rating_matrix
    )


def test_hybrid_preserves_popularity_cache(model):
    """Verify preservation of cached popularity scores."""

    original = model.popularity_scores.copy()

    model.recommend(
        1,
        min_votes=0,
    )

    assert model.popularity_scores == original


def test_hybrid_preserves_cached_movie_metadata(model):
    """Verify isolation of returned recommendation metadata."""

    movie = model.recommend(
        1,
        min_votes=0,
    )[0]

    movie_id = movie["movie_id"]

    movie["genres"].append("Modified")

    assert "Modified" not in model.movies[
        movie_id
    ]["genres"]


def test_hybrid_preserves_weight_configuration(model):
    """Verify isolation of returned recommendation weights."""

    movie = model.recommend(
        1,
        min_votes=0,
    )[0]

    movie["active_weights"]["content"] = 999

    assert model.weights["content"] == DEFAULT_CONTENT_WEIGHT


def test_hybrid_preserves_database(model):
    """Verify that recommendation inference is read-only."""

    before = model.repository.get_catalog_stats()

    model.recommend(
        1,
        min_votes=0,
    )

    model.recommend_cold_start(
        min_votes=0,
    )

    after = model.repository.get_catalog_stats()

    assert before == after


def test_hybrid_new_users_do_not_create_database_records(
    model,
    new_user_ratings,
):
    """Verify that external user profiles remain in memory."""

    with closing(
        get_connection(model.database_path)
    ) as connection:

        before = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    model.recommend_from_ratings(
        new_user_ratings,
        min_votes=0,
    )

    with closing(
        get_connection(model.database_path)
    ) as connection:

        after = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    assert before == after == 5
