
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit and integration tests for collaborative recommendations."""

from contextlib import closing

import numpy as np
import pandas as pd
import pytest

from frameo.storage.database import (
    get_connection,
    initialize_database,
)
from frameo.storage.loader import load_database

from frameo.recommendations.collaborative import (
    CollaborativeRecommender,
    DEFAULT_NEIGHBORS,
    DEFAULT_MIN_COMMON,
    DEFAULT_SHRINKAGE,
    DEFAULT_PREDICTION_SHRINKAGE,
)


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def sample_datasets():
    """Create a controlled catalog with historical user ratings."""

    movie_records = [
        (1, "Alpha", 2000, "Action|Sci-Fi"),
        (2, "Beta", 2005, "Action|Sci-Fi"),
        (3, "Gamma", 2010, "Comedy"),
        (4, "Delta", 2015, "Action|Sci-Fi"),
        (5, "Epsilon", 2020, "Drama"),
        (6, "Zeta", 2018, "Sci-Fi"),
        (7, "Unrated Movie", 2022, "Adventure"),
    ]

    movies = pd.DataFrame(
        movie_records,
        columns=[
            "movie_id",
            "title",
            "release_year",
            "genres",
        ]
    )

    movies["original_title"] = [
        f"{title} ({year})"
        for _, title, year, _ in movie_records
    ]

    # Users 1, 2 and 3 have similar preferences.
    # User 4 has opposite preferences.
    # User 5 has insufficient overlapping ratings.
    rating_profiles = {
        1: {1: 5.0, 2: 4.0, 3: 1.0},
        2: {1: 5.0, 2: 4.0, 3: 1.0,
            4: 5.0, 5: 2.0, 6: 4.0},
        3: {1: 4.5, 2: 4.0, 3: 1.5,
            4: 4.5, 5: 2.5, 6: 4.0},
        4: {1: 1.0, 2: 2.0, 3: 5.0,
            4: 1.0, 5: 5.0, 6: 2.0},
        5: {1: 5.0, 4: 5.0},
    }

    rating_records = [
        (user_id, movie_id, rating)
        for user_id, profile in rating_profiles.items()
        for movie_id, rating in profile.items()
    ]

    ratings = pd.DataFrame(
        rating_records,
        columns=["user_id", "movie_id", "rating"]
    )

    ratings["rated_at"] = pd.to_datetime(
        [946684800] * len(ratings),
        unit="s",
        utc=True
    )

    tags = pd.DataFrame({
        "user_id": [1],
        "movie_id": [1],
        "tag": ["space"],
        "original_tag": ["Space"],
        "tagged_at": pd.to_datetime(
            [946684800],
            unit="s",
            utc=True
        )
    })

    links = pd.DataFrame({
        "movie_id": list(range(1, 8)),
        "imdb_id": [
            f"tt{movie_id:07d}"
            for movie_id in range(1, 8)
        ],
        "tmdb_id": list(range(101, 108))
    })

    return {
        "movies": movies,
        "ratings": ratings,
        "tags": tags,
        "links": links,
    }


@pytest.fixture
def database_path(sample_datasets, tmp_path):
    """Create an isolated SQLite database."""

    path = tmp_path / "test_frameo.db"

    load_database(sample_datasets, path)

    return path


@pytest.fixture
def model(database_path):
    """Create a fitted collaborative recommender."""

    return CollaborativeRecommender(database_path)


@pytest.fixture
def new_user_ratings():
    """Create a rating profile for a new user."""

    return {
        1: 5.0,
        2: 4.0,
        3: 1.0,
    }


# ============================================================
# 01. MODEL INITIALIZATION
# ============================================================

def test_model_initializes(model):
    """Verify successful model initialization."""

    assert len(model.movie_ids) == 7
    assert len(model.user_ids) == 5


def test_model_uses_default_configuration(model):
    """Verify the default model configuration."""

    assert model.n_neighbors == DEFAULT_NEIGHBORS
    assert model.min_common == DEFAULT_MIN_COMMON
    assert model.shrinkage == DEFAULT_SHRINKAGE

    assert (
        model.prediction_shrinkage
        == DEFAULT_PREDICTION_SHRINKAGE
        == 2.0
    )


def test_model_rejects_missing_database(tmp_path):
    """Verify that missing databases are rejected."""

    with pytest.raises(FileNotFoundError):
        CollaborativeRecommender(
            tmp_path / "missing.db"
        )


@pytest.mark.parametrize(
    "value",
    [0, -1, 1.5, "30", True]
)
def test_model_rejects_invalid_neighbors(
    database_path, value
):
    """Verify neighbor count validation."""

    with pytest.raises(
        ValueError,
        match="Number of neighbors"
    ):
        CollaborativeRecommender(
            database_path,
            n_neighbors=value
        )


@pytest.mark.parametrize(
    "value",
    [0, 1, -1, 2.5, "3", True]
)
def test_model_rejects_invalid_min_common(
    database_path, value
):
    """Verify minimum common rating validation."""

    with pytest.raises(
        ValueError,
        match="Minimum common ratings"
    ):
        CollaborativeRecommender(
            database_path,
            min_common=value
        )


@pytest.mark.parametrize(
    "value",
    [-1.0, float("nan"), float("inf"), float("-inf")]
)
def test_model_rejects_invalid_shrinkage(
    database_path, value
):
    """Verify similarity shrinkage validation."""

    with pytest.raises(
        ValueError,
        match="Shrinkage"
    ):
        CollaborativeRecommender(
            database_path,
            shrinkage=value
        )


@pytest.mark.parametrize(
    "value",
    [-1.0, float("nan"), float("inf"), float("-inf")]
)
def test_model_rejects_invalid_prediction_shrinkage(
    database_path, value
):
    """Verify prediction shrinkage validation."""

    with pytest.raises(
        ValueError,
        match="Prediction shrinkage"
    ):
        CollaborativeRecommender(
            database_path,
            prediction_shrinkage=value
        )


# ============================================================
# 02. RATING MATRIX
# ============================================================

def test_rating_matrix_shape(model):
    """Verify the user-item matrix dimensions."""

    assert model.rating_matrix.shape == (5, 7)


def test_rating_matrix_dtype(model):
    """Verify the expected memory-efficient data type."""

    assert model.rating_matrix.dtype == np.float32


def test_centered_matrix_dtype(model):
    """Verify the centered matrix data type."""

    assert model.centered_matrix.dtype == np.float32


def test_rating_mask_dtype(model):
    """Verify boolean rating mask representation."""

    assert model.rated_mask.dtype == bool


def test_rating_matrix_contains_finite_values(model):
    """Verify numerical stability."""

    assert np.isfinite(model.rating_matrix).all()
    assert np.isfinite(model.centered_matrix).all()


def test_rating_matrix_preserves_observed_ratings(model):
    """Verify that stored rating values are preserved."""

    user_position = model.user_index[1]
    movie_position = model.movie_index[1]

    assert (
        model.rating_matrix[user_position, movie_position]
        == 5.0
    )


def test_rating_matrix_marks_missing_values(model):
    """Verify that unobserved ratings are represented by zero."""

    user_position = model.user_index[1]
    movie_position = model.movie_index[4]

    assert (
        model.rating_matrix[user_position, movie_position]
        == 0.0
    )


def test_rating_mask_matches_observed_values(model):
    """Verify consistency between ratings and their mask."""

    np.testing.assert_array_equal(
        model.rated_mask,
        model.rating_matrix > 0
    )


def test_rating_matrix_preserves_record_count(model):
    """Verify that all historical ratings are represented."""

    assert model.rated_mask.sum() == 23


def test_movie_index_mapping(model):
    """Verify movie identifier mapping."""

    assert model.movie_index == {
        movie_id: movie_id - 1
        for movie_id in range(1, 8)
    }


def test_user_index_mapping(model):
    """Verify historical user identifier mapping."""

    assert model.user_index == {
        user_id: user_id - 1
        for user_id in range(1, 6)
    }


# ============================================================
# 03. MEAN CENTERING
# ============================================================

def test_user_mean_is_correct(model):
    """Verify the mean of observed user ratings."""

    position = model.user_index[1]

    assert model.user_means[position] == pytest.approx(
        10 / 3
    )


def test_mean_centering_is_correct(model):
    """Verify centered rating values."""

    user_position = model.user_index[1]
    movie_position = model.movie_index[1]

    expected = 5.0 - 10 / 3

    assert model.centered_matrix[
        user_position, movie_position
    ] == pytest.approx(expected, abs=1e-6)


def test_centered_observed_ratings_have_zero_mean(model):
    """Verify zero mean for observed centered ratings."""

    for position in range(len(model.user_ids)):

        observed = model.centered_matrix[
            position,
            model.rated_mask[position]
        ]

        assert observed.mean() == pytest.approx(
            0.0,
            abs=1e-6
        )


def test_centering_preserves_unobserved_values(model):
    """Verify that missing ratings remain zero."""

    assert np.all(
        model.centered_matrix[~model.rated_mask] == 0
    )


def test_fit_is_reproducible(model):
    """Verify reproducibility of fitted matrices."""

    original_ratings = model.rating_matrix.copy()
    original_centered = model.centered_matrix.copy()

    model.fit()

    np.testing.assert_array_equal(
        original_ratings,
        model.rating_matrix
    )

    np.testing.assert_array_equal(
        original_centered,
        model.centered_matrix
    )


# ============================================================
# 04. MODEL STATISTICS
# ============================================================

@pytest.mark.parametrize(
    "field, expected",
    [
        ("total_users", 5),
        ("total_movies", 7),
        ("total_ratings", 23),
        ("matrix_shape", (5, 7)),
        ("n_neighbors", 30),
        ("min_common", 3),
        ("shrinkage", 10.0),
        ("prediction_shrinkage", 2.0),
    ]
)
def test_model_statistics(model, field, expected):
    """Verify the model statistics."""

    assert model.get_model_stats()[field] == expected


def test_model_global_average(model, sample_datasets):
    """Verify the global rating average."""

    expected = sample_datasets["ratings"]["rating"].mean()

    assert model.global_average == pytest.approx(
        expected
    )


def test_model_density(model):
    """Verify rating matrix density."""

    expected = round(23 / 35 * 100, 4)

    assert (
        model.get_model_stats()["density_percent"]
        == expected
    )


def test_model_sparsity(model):
    """Verify rating matrix sparsity."""

    expected = round((1 - 23 / 35) * 100, 4)

    assert (
        model.get_model_stats()["sparsity_percent"]
        == expected
    )


def test_model_memory_reporting(model):
    """Verify reported array memory consumption."""

    total_bytes = (
        model.rating_matrix.nbytes
        + model.centered_matrix.nbytes
        + model.rated_mask.nbytes
        + model.user_means.nbytes
    )

    expected = round(
        total_bytes / (1024 ** 2), 2
    )

    assert model.get_model_stats()["memory_mb"] == expected


# ============================================================
# 05. USER PROFILES
# ============================================================

def test_get_user_ratings(model):
    """Verify historical rating retrieval."""

    assert model.get_user_ratings(1) == {
        1: 5.0,
        2: 4.0,
        3: 1.0,
    }


def test_get_user_ratings_handles_unknown_users(model):
    """Verify handling of unknown historical users."""

    assert model.get_user_ratings(999) == {}


def test_prepare_profile_returns_correct_positions(
    model, new_user_ratings
):
    """Verify profile encoding."""

    positions, values = model._prepare_profile(
        new_user_ratings
    )

    np.testing.assert_array_equal(
        positions,
        [0, 1, 2]
    )

    np.testing.assert_array_equal(
        values,
        [5.0, 4.0, 1.0]
    )


@pytest.mark.parametrize(
    "profile",
    [None, [], "invalid", 123]
)
def test_prepare_profile_rejects_invalid_types(
    model, profile
):
    """Verify dictionary-based profile validation."""

    with pytest.raises(
        ValueError,
        match="Ratings must be provided as a dictionary"
    ):
        model.recommend_from_ratings(profile)


@pytest.mark.parametrize(
    "movie_id",
    [0, -1, 1.5, "1", True]
)
def test_prepare_profile_rejects_invalid_movie_ids(
    model, movie_id
):
    """Verify movie identifier validation."""

    with pytest.raises(
        ValueError,
        match="Movie IDs"
    ):
        model.recommend_from_ratings({
            movie_id: 4.5
        })


def test_prepare_profile_rejects_unknown_movies(model):
    """Verify that unknown movies are rejected."""

    with pytest.raises(
        ValueError,
        match="Unknown movie ID"
    ):
        model.recommend_from_ratings({
            999: 4.5
        })


@pytest.mark.parametrize(
    "rating",
    [
        0.0, -1.0, 5.5, 3.7,
        float("nan"), float("inf"),
        "4.5", True, None,
    ]
)
def test_prepare_profile_rejects_invalid_ratings(
    model, rating
):
    """Verify rating scale and type validation."""

    with pytest.raises(
        ValueError,
        match="Ratings must be between"
    ):
        model.recommend_from_ratings({
            1: rating
        })


@pytest.mark.parametrize(
    "rating",
    [value / 2 for value in range(1, 11)]
)
def test_prepare_profile_accepts_valid_ratings(
    model, rating
):
    """Verify acceptance of all valid rating levels."""

    positions, values = model._prepare_profile({
        1: rating
    })

    assert positions.tolist() == [0]
    assert values.tolist() == [rating]


# ============================================================
# 06. USER SIMILARITY
# ============================================================

def test_get_similar_users_returns_expected_neighbors(model):
    """Verify identification of positively correlated users."""

    users = model.get_similar_users(1)

    assert {
        user["user_id"] for user in users
    } == {2, 3}


def test_get_similar_users_excludes_target_user(model):
    """Verify that a user cannot be their own neighbor."""

    users = model.get_similar_users(1)

    assert all(
        user["user_id"] != 1
        for user in users
    )


def test_get_similar_users_excludes_opposite_preferences(model):
    """Verify exclusion of negatively correlated users."""

    users = model.get_similar_users(1)

    assert 4 not in {
        user["user_id"] for user in users
    }


def test_get_similar_users_excludes_insufficient_overlap(model):
    """Verify minimum shared rating requirements."""

    users = model.get_similar_users(1)

    assert 5 not in {
        user["user_id"] for user in users
    }


def test_get_similar_users_reports_common_ratings(model):
    """Verify correct overlapping rating counts."""

    users = model.get_similar_users(1)

    assert all(
        user["common_ratings"] == 3
        for user in users
    )


def test_get_similar_users_scores_are_valid(model):
    """Verify positive similarity score boundaries."""

    users = model.get_similar_users(1)

    assert all(
        0 < user["similarity_score"] <= 1
        for user in users
    )


def test_get_similar_users_is_sorted(model):
    """Verify descending similarity ordering."""

    scores = [
        user["similarity_score"]
        for user in model.get_similar_users(1)
    ]

    assert scores == sorted(
        scores,
        reverse=True
    )


def test_get_similar_users_respects_limit(model):
    """Verify neighbor result limits."""

    assert len(
        model.get_similar_users(1, limit=1)
    ) == 1


def test_get_similar_users_handles_unknown_user(model):
    """Verify handling of unknown users."""

    assert model.get_similar_users(999) == []


def test_similarity_shrinkage_reduces_scores(database_path):
    """Verify confidence adjustment for overlapping ratings."""

    unregularized = CollaborativeRecommender(
        database_path,
        shrinkage=0.0
    )

    regularized = CollaborativeRecommender(
        database_path,
        shrinkage=10.0
    )

    original = {
        user["user_id"]: user["similarity_score"]
        for user in unregularized.get_similar_users(1)
    }

    adjusted = {
        user["user_id"]: user["similarity_score"]
        for user in regularized.get_similar_users(1)
    }

    assert original.keys() == adjusted.keys()

    for user_id in original:

        assert adjusted[user_id] < original[user_id]


# ============================================================
# 07. NEIGHBOR SELECTION
# ============================================================

def test_neighbor_selection_respects_configuration(
    database_path
):
    """Verify maximum nearest neighbor configuration."""

    model = CollaborativeRecommender(
        database_path,
        n_neighbors=1
    )

    assert len(
        model.get_similar_users(1)
    ) == 1


def test_neighbor_selection_ignores_nonpositive_scores(model):
    """Verify exclusion of nonpositive similarities."""

    similarities = np.array([
        0.0, 0.5, 0.8, -0.2, 0.0
    ])

    assert model._select_neighbors(
        similarities
    ) == [2, 1]


def test_neighbor_selection_resolves_ties(model):
    """Verify deterministic tie-breaking by user ID."""

    similarities = np.array([
        0.0, 0.5, 0.5, 0.0, 0.0
    ])

    assert model._select_neighbors(
        similarities
    ) == [1, 2]


def test_neighbor_selection_handles_no_neighbors(model):
    """Verify empty neighbor selection."""

    assert model._select_neighbors(
        np.zeros(5)
    ) == []


# ============================================================
# 08. RATING PREDICTION
# ============================================================

def test_recommend_returns_expected_movies(model):
    """Verify recommendations supported by similar users."""

    movies = model.recommend(1)

    assert {
        movie["movie_id"] for movie in movies
    } == {4, 5, 6}


def test_recommend_excludes_previously_rated_movies(model):
    """Verify that already rated movies are excluded."""

    rated_ids = set(
        model.get_user_ratings(1)
    )

    movies = model.recommend(1)

    recommended_ids = {
        movie["movie_id"] for movie in movies
    }

    assert rated_ids.isdisjoint(
        recommended_ids
    )


def test_recommend_excludes_movies_without_evidence(model):
    """Verify exclusion of movies without neighbor ratings."""

    movies = model.recommend(1)

    assert 7 not in {
        movie["movie_id"] for movie in movies
    }


def test_recommend_ranks_by_predicted_rating(model):
    """Verify descending predicted rating ordering."""

    movies = model.recommend(1)

    scores = [
        movie["predicted_rating"]
        for movie in movies
    ]

    assert scores == sorted(
        scores,
        reverse=True
    )


def test_recommend_prefers_positively_rated_movies(model):
    """Verify that positive neighbor preferences affect ranking."""

    movies = model.recommend(1)

    assert [
        movie["movie_id"] for movie in movies
    ] == [4, 6, 5]


def test_recommend_predictions_are_within_valid_range(model):
    """Verify valid rating prediction boundaries."""

    movies = model.recommend(1)

    assert all(
        0.5 <= movie["predicted_rating"] <= 5.0
        for movie in movies
    )


def test_recommend_reports_neighbor_support(model):
    """Verify supporting neighbor counts."""

    movies = model.recommend(1)

    assert all(
        movie["neighbor_support"] == 2
        for movie in movies
    )


def test_recommend_reports_positive_confidence(model):
    """Verify positive evidence weights."""

    movies = model.recommend(1)

    assert all(
        movie["confidence_score"] > 0
        for movie in movies
    )


def test_recommend_preserves_movie_metadata(model):
    """Verify preservation of movie metadata."""

    movie = model.recommend(1)[0]

    assert movie["movie_id"] == 4
    assert movie["title"] == "Delta"
    assert movie["release_year"] == 2015
    assert movie["genres"] == ["Action", "Sci-Fi"]
    assert movie["imdb_id"] == "tt0000004"
    assert movie["tmdb_id"] == 104


def test_recommend_returns_recommendation_type(model):
    """Verify recommendation method identification."""

    movies = model.recommend(1)

    assert all(
        movie["recommendation_type"] == "collaborative"
        for movie in movies
    )


def test_recommend_is_deterministic(model):
    """Verify reproducible recommendations."""

    assert model.recommend(1) == model.recommend(1)


# ============================================================
# 09. PREDICTION REGULARIZATION
# ============================================================

def test_prediction_matches_regularized_formula(model):
    """Verify the regularized prediction formula."""

    profile = model.get_user_ratings(1)

    positions, values = model._prepare_profile(
        profile
    )

    similarities, _ = model._calculate_similarities(
        positions,
        values,
        exclude_user_id=1
    )

    neighbors = model._select_neighbors(
        similarities
    )

    movie_position = model.movie_index[4]

    numerator = sum(
        similarities[index]
        * float(
            model.centered_matrix[index, movie_position]
        )
        for index in neighbors
        if model.rated_mask[index, movie_position]
    )

    denominator = sum(
        similarities[index]
        for index in neighbors
        if model.rated_mask[index, movie_position]
    )

    expected = np.clip(
        values.mean()
        + numerator / (
            denominator + model.prediction_shrinkage
        ),
        0.5,
        5.0
    )

    predictions, _, _ = model._predict_ratings(
        positions,
        values,
        exclude_user_id=1
    )

    assert predictions[movie_position] == pytest.approx(
        expected,
        abs=1e-6
    )


def test_prediction_shrinkage_reduces_positive_deviations(
    database_path
):
    """Verify moderation of positive rating predictions."""

    original = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=0.0
    )

    regularized = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=2.0
    )

    original_movies = {
        movie["movie_id"]: movie
        for movie in original.recommend(1)
    }

    regularized_movies = {
        movie["movie_id"]: movie
        for movie in regularized.recommend(1)
    }

    assert (
        regularized_movies[4]["predicted_rating"]
        < original_movies[4]["predicted_rating"]
    )


def test_prediction_shrinkage_reduces_negative_deviations(
    database_path
):
    """Verify moderation of negative rating predictions."""

    original = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=0.0
    )

    regularized = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=2.0
    )

    original_movies = {
        movie["movie_id"]: movie
        for movie in original.recommend(1)
    }

    regularized_movies = {
        movie["movie_id"]: movie
        for movie in regularized.recommend(1)
    }

    assert (
        regularized_movies[5]["predicted_rating"]
        > original_movies[5]["predicted_rating"]
    )


def test_stronger_regularization_approaches_user_mean(
    database_path
):
    """Verify that stronger priors moderate predictions."""

    weak = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=1.0
    )

    strong = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=10.0
    )

    user_mean = float(
        weak.user_means[weak.user_index[1]]
    )

    weak_movies = {
        movie["movie_id"]: movie["predicted_rating"]
        for movie in weak.recommend(1)
    }

    strong_movies = {
        movie["movie_id"]: movie["predicted_rating"]
        for movie in strong.recommend(1)
    }

    for movie_id in weak_movies:

        assert abs(
            strong_movies[movie_id] - user_mean
        ) < abs(
            weak_movies[movie_id] - user_mean
        )


def test_prediction_shrinkage_preserves_user_similarities(
    database_path
):
    """Verify separation of prediction and similarity shrinkage."""

    original = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=0.0
    )

    regularized = CollaborativeRecommender(
        database_path,
        prediction_shrinkage=2.0
    )

    assert original.get_similar_users(
        1
    ) == regularized.get_similar_users(1)


def test_prediction_without_evidence_is_nan(model):
    """Verify that unsupported movies have no prediction."""

    positions, values = model._prepare_profile(
        model.get_user_ratings(1)
    )

    predictions, _, _ = model._predict_ratings(
        positions,
        values,
        exclude_user_id=1
    )

    assert np.isnan(
        predictions[model.movie_index[7]]
    )


# ============================================================
# 10. NEW USER RECOMMENDATIONS
# ============================================================

def test_recommend_from_new_user_ratings(
    model, new_user_ratings
):
    """Verify recommendations for an external rating profile."""

    movies = model.recommend_from_ratings(
        new_user_ratings
    )

    assert len(movies) > 0


def test_new_user_recommendations_exclude_rated_movies(
    model, new_user_ratings
):
    """Verify exclusion of movies rated in the supplied profile."""

    movies = model.recommend_from_ratings(
        new_user_ratings
    )

    assert all(
        movie["movie_id"] not in new_user_ratings
        for movie in movies
    )


def test_new_user_profile_matches_historical_profile(
    model, new_user_ratings
):
    """Verify equivalent results for equivalent profiles."""

    historical = model.recommend(1)

    external = model.recommend_from_ratings(
        new_user_ratings,
        exclude_user_id=1
    )

    assert historical == external


def test_new_user_ratings_are_not_modified(
    model, new_user_ratings
):
    """Verify preservation of supplied user ratings."""

    original = new_user_ratings.copy()

    model.recommend_from_ratings(
        new_user_ratings
    )

    assert new_user_ratings == original


def test_recommend_handles_empty_profile(model):
    """Verify handling of new users without ratings."""

    assert model.recommend_from_ratings({}) == []


def test_recommend_handles_insufficient_ratings(model):
    """Verify minimum profile size requirements."""

    assert model.recommend_from_ratings({
        1: 5.0,
        2: 4.0,
    }) == []


def test_recommend_handles_constant_rating_profile(model):
    """Verify handling of profiles without rating variation."""

    assert model.recommend_from_ratings({
        1: 5.0,
        2: 5.0,
        3: 5.0,
    }) == []


# ============================================================
# 11. FILTERING
# ============================================================

def test_recommend_filters_by_genre(model):
    """Verify genre filtering."""

    movies = model.recommend(
        1,
        genre="Sci-Fi"
    )

    assert {
        movie["movie_id"] for movie in movies
    } == {4, 6}


def test_recommend_filters_genre_case_insensitively(model):
    """Verify case-insensitive genre matching."""

    assert model.recommend(
        1,
        genre="sci-fi"
    ) == model.recommend(
        1,
        genre="Sci-Fi"
    )


def test_recommend_strips_genre_whitespace(model):
    """Verify genre whitespace normalization."""

    assert model.recommend(
        1,
        genre="  Sci-Fi  "
    ) == model.recommend(
        1,
        genre="Sci-Fi"
    )


def test_recommend_handles_unknown_genres(model):
    """Verify that unknown genres return no results."""

    assert model.recommend(
        1,
        genre="Unknown Genre"
    ) == []


def test_recommend_filters_minimum_support(model):
    """Verify minimum neighbor support requirements."""

    assert model.recommend(
        1,
        min_support=3
    ) == []


def test_recommend_filters_minimum_votes(model):
    """Verify minimum global rating counts."""

    movies = model.recommend(
        1,
        min_votes=4
    )

    assert [
        movie["movie_id"] for movie in movies
    ] == [4]


def test_recommend_combines_filters(model):
    """Verify combined genre, support and vote filtering."""

    movies = model.recommend(
        1,
        genre="Sci-Fi",
        min_support=2,
        min_votes=4
    )

    assert [
        movie["movie_id"] for movie in movies
    ] == [4]


# ============================================================
# 12. PAGINATION
# ============================================================

def test_recommend_respects_limit(model):
    """Verify recommendation limits."""

    assert len(
        model.recommend(1, limit=1)
    ) == 1


def test_recommend_respects_offset(model):
    """Verify recommendation offsets."""

    all_movies = model.recommend(1)

    assert model.recommend(
        1,
        limit=1,
        offset=1
    ) == all_movies[1:2]


def test_recommend_pages_do_not_overlap(model):
    """Verify distinct paginated results."""

    first = model.recommend(
        1,
        limit=2
    )

    second = model.recommend(
        1,
        limit=2,
        offset=2
    )

    assert {
        movie["movie_id"] for movie in first
    }.isdisjoint({
        movie["movie_id"] for movie in second
    })


def test_recommend_handles_excessive_offset(model):
    """Verify offsets beyond available recommendations."""

    assert model.recommend(
        1,
        offset=100
    ) == []


# ============================================================
# 13. PARAMETER VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, 1.5, "10", True]
)
def test_recommend_rejects_invalid_limits(model, limit):
    """Verify pagination limit validation."""

    with pytest.raises(ValueError, match="Limit"):
        model.recommend(1, limit=limit)


@pytest.mark.parametrize(
    "offset",
    [-1, 1.5, "10", True]
)
def test_recommend_rejects_invalid_offsets(model, offset):
    """Verify pagination offset validation."""

    with pytest.raises(ValueError, match="Offset"):
        model.recommend(1, offset=offset)


@pytest.mark.parametrize(
    "value",
    [0, -1, 1.5, "3", True]
)
def test_recommend_rejects_invalid_support(model, value):
    """Verify neighbor support validation."""

    with pytest.raises(
        ValueError,
        match="Minimum support"
    ):
        model.recommend(
            1,
            min_support=value
        )


@pytest.mark.parametrize(
    "value",
    [-1, 1.5, "20", True]
)
def test_recommend_rejects_invalid_minimum_votes(
    model, value
):
    """Verify minimum vote validation."""

    with pytest.raises(
        ValueError,
        match="Minimum votes"
    ):
        model.recommend(
            1,
            min_votes=value
        )


# ============================================================
# 14. EDGE CASES AND DATA INTEGRITY
# ============================================================

def test_recommend_handles_unknown_user(model):
    """Verify handling of unknown historical users."""

    assert model.recommend(999) == []


def test_recommend_handles_insufficient_user_history(model):
    """Verify handling of users with too few ratings."""

    assert model.recommend(5) == []


def test_model_handles_empty_database(tmp_path):
    """Verify model behavior with an empty database."""

    path = tmp_path / "empty.db"

    initialize_database(path)

    model = CollaborativeRecommender(path)

    assert model.rating_matrix.shape == (0, 0)
    assert model.global_average is None
    assert model.get_model_stats()["total_users"] == 0
    assert model.recommend(1) == []


def test_recommend_preserves_model_matrices(model):
    """Verify that inference does not mutate model matrices."""

    original_ratings = model.rating_matrix.copy()
    original_centered = model.centered_matrix.copy()
    original_mask = model.rated_mask.copy()

    model.recommend(1)

    np.testing.assert_array_equal(
        original_ratings,
        model.rating_matrix
    )

    np.testing.assert_array_equal(
        original_centered,
        model.centered_matrix
    )

    np.testing.assert_array_equal(
        original_mask,
        model.rated_mask
    )


def test_recommend_preserves_cached_metadata(model):
    """Verify isolation of returned movie metadata."""

    movies = model.recommend(1)

    movie_id = movies[0]["movie_id"]

    movies[0]["genres"].append("Modified")

    assert "Modified" not in model.movies[movie_id]["genres"]


def test_recommend_preserves_database(model):
    """Verify that recommendation queries preserve catalog data."""

    before = model.repository.get_catalog_stats()

    model.recommend(1)
    model.get_similar_users(1)

    after = model.repository.get_catalog_stats()

    assert before == after


def test_new_user_does_not_create_database_records(
    model, new_user_ratings
):
    """Verify that external profiles are processed in memory."""

    path = model.repository.database_path

    with closing(get_connection(path)) as connection:

        before = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    model.recommend_from_ratings(
        new_user_ratings
    )

    with closing(get_connection(path)) as connection:

        after = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    assert before == after == 5
