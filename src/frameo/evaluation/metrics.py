
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Evaluation metrics for movie recommendation systems."""

import math

import numpy as np


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_K = 10
DEFAULT_RELEVANCE_THRESHOLD = 4.0

MIN_RATING = 0.5
MAX_RATING = 5.0


# ============================================================
# 02. PARAMETER VALIDATION
# ============================================================

def validate_k(k: int) -> None:
    """Validate the recommendation cutoff."""

    if type(k) is not int or k <= 0:
        raise ValueError(
            "K must be a positive integer."
        )


def validate_movie_ids(movie_ids) -> list[int]:
    """Validate a collection of unique movie identifiers."""

    if not isinstance(
        movie_ids,
        (list, tuple, set, np.ndarray),
    ):
        raise ValueError(
            "Movie IDs must be provided as a collection."
        )

    if (
        isinstance(movie_ids, np.ndarray)
        and movie_ids.ndim != 1
    ):
        raise ValueError(
            "Movie IDs must be one-dimensional."
        )

    values = list(movie_ids)

    for movie_id in values:

        if (
            isinstance(movie_id, (bool, np.bool_))
            or not isinstance(
                movie_id, (int, np.integer)
            )
            or movie_id <= 0
        ):
            raise ValueError(
                "Movie IDs must be positive integers."
            )

    values = [
        int(movie_id)
        for movie_id in values
    ]

    if len(values) != len(set(values)):
        raise ValueError(
            "Duplicate movie IDs are not allowed."
        )

    return values


def validate_recommendations(
    recommendations,
) -> list[int]:
    """Validate an ordered recommendation sequence."""

    if not isinstance(
        recommendations,
        (list, tuple, np.ndarray),
    ):
        raise ValueError(
            "Recommendations must be an ordered sequence."
        )

    return validate_movie_ids(
        recommendations
    )


def validate_rating_values(values) -> np.ndarray:
    """Validate numeric rating values."""

    try:

        original = np.asarray(
            values,
            dtype=object,
        )

    except (TypeError, ValueError) as error:

        raise ValueError(
            "Ratings must contain numeric values."
        ) from error

    if original.ndim != 1:
        raise ValueError(
            "Ratings must be one-dimensional."
        )

    for value in original:

        if (
            isinstance(value, (bool, np.bool_))
            or not isinstance(
                value,
                (int, float, np.integer, np.floating),
            )
        ):
            raise ValueError(
                "Ratings must contain numeric values."
            )

    array = original.astype(
        np.float64
    )

    if not np.isfinite(array).all():
        raise ValueError(
            "Ratings must contain finite values."
        )

    if np.any(
        (array < MIN_RATING)
        | (array > MAX_RATING)
    ):
        raise ValueError(
            "Ratings must be between 0.5 and 5.0."
        )

    return array


def validate_rating_pairs(
    actual,
    predicted,
) -> tuple[np.ndarray, np.ndarray]:
    """Validate matching actual and predicted ratings."""

    actual_values = validate_rating_values(
        actual
    )

    predicted_values = validate_rating_values(
        predicted
    )

    if len(actual_values) != len(predicted_values):
        raise ValueError(
            "Actual and predicted ratings must "
            "have the same length."
        )

    if len(actual_values) == 0:
        raise ValueError(
            "Rating collections cannot be empty."
        )

    return actual_values, predicted_values


# ============================================================
# 03. MEAN ABSOLUTE ERROR
# ============================================================

def mean_absolute_error(
    actual,
    predicted,
) -> float:
    """Calculate the mean absolute prediction error."""

    actual_values, predicted_values = (
        validate_rating_pairs(
            actual,
            predicted,
        )
    )

    errors = np.abs(
        actual_values - predicted_values
    )

    return float(
        np.mean(errors)
    )


# ============================================================
# 04. ROOT MEAN SQUARED ERROR
# ============================================================

def root_mean_squared_error(
    actual,
    predicted,
) -> float:
    """Calculate the root mean squared prediction error."""

    actual_values, predicted_values = (
        validate_rating_pairs(
            actual,
            predicted,
        )
    )

    squared_errors = np.square(
        actual_values - predicted_values
    )

    return float(
        np.sqrt(
            np.mean(squared_errors)
        )
    )


# ============================================================
# 05. RELEVANT MOVIE EXTRACTION
# ============================================================

def get_relevant_movies(
    ratings: dict[int, float],
    threshold: float = DEFAULT_RELEVANCE_THRESHOLD,
) -> set[int]:
    """Identify movies with ratings above the relevance threshold."""

    if not isinstance(ratings, dict):
        raise ValueError(
            "Ratings must be provided as a dictionary."
        )

    validate_movie_ids(
        list(ratings.keys())
    )

    validate_rating_values(
        [threshold]
    )

    validate_rating_values(
        list(ratings.values())
    )

    return {
        int(movie_id)
        for movie_id, rating in ratings.items()
        if rating >= threshold
    }


# ============================================================
# 06. PRECISION AT K
# ============================================================

def precision_at_k(
    recommendations,
    relevant_movies,
    k: int = DEFAULT_K,
) -> float:
    """Calculate the proportion of relevant top-K recommendations."""

    validate_k(k)

    ranked = validate_recommendations(
        recommendations
    )[:k]

    relevant = set(
        validate_movie_ids(
            relevant_movies
        )
    )

    hits = sum(
        movie_id in relevant
        for movie_id in ranked
    )

    # Missing recommendation positions count as misses.
    return float(
        hits / k
    )


# ============================================================
# 07. RECALL AT K
# ============================================================

def recall_at_k(
    recommendations,
    relevant_movies,
    k: int = DEFAULT_K,
) -> float:
    """Calculate the proportion of relevant movies recovered."""

    validate_k(k)

    ranked = validate_recommendations(
        recommendations
    )[:k]

    relevant = set(
        validate_movie_ids(
            relevant_movies
        )
    )

    if not relevant:
        return 0.0

    hits = sum(
        movie_id in relevant
        for movie_id in ranked
    )

    return float(
        hits / len(relevant)
    )


# ============================================================
# 08. DISCOUNTED CUMULATIVE GAIN
# ============================================================

def dcg_at_k(
    recommendations,
    relevant_movies,
    k: int = DEFAULT_K,
) -> float:
    """Calculate binary discounted cumulative gain."""

    validate_k(k)

    ranked = validate_recommendations(
        recommendations
    )[:k]

    relevant = set(
        validate_movie_ids(
            relevant_movies
        )
    )

    gain = 0.0

    for rank, movie_id in enumerate(
        ranked,
        start=1,
    ):

        if movie_id in relevant:

            gain += (
                1.0 / math.log2(rank + 1)
            )

    return float(gain)


# ============================================================
# 09. NORMALIZED DISCOUNTED CUMULATIVE GAIN
# ============================================================

def ndcg_at_k(
    recommendations,
    relevant_movies,
    k: int = DEFAULT_K,
) -> float:
    """Calculate normalized discounted cumulative gain."""

    validate_k(k)

    ranked = validate_recommendations(
        recommendations
    )

    relevant = set(
        validate_movie_ids(
            relevant_movies
        )
    )

    if not relevant:
        return 0.0

    actual_dcg = dcg_at_k(
        ranked,
        relevant,
        k,
    )

    ideal_count = min(
        len(relevant),
        k,
    )

    ideal_dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank in range(
            1,
            ideal_count + 1,
        )
    )

    if ideal_dcg == 0:
        return 0.0

    return float(
        np.clip(
            actual_dcg / ideal_dcg,
            0.0,
            1.0,
        )
    )


# ============================================================
# 10. HIT RATE AT K
# ============================================================

def hit_rate_at_k(
    recommendations,
    relevant_movies,
    k: int = DEFAULT_K,
) -> float:
    """Return whether at least one relevant movie was recommended."""

    validate_k(k)

    ranked = validate_recommendations(
        recommendations
    )[:k]

    relevant = set(
        validate_movie_ids(
            relevant_movies
        )
    )

    return float(
        any(
            movie_id in relevant
            for movie_id in ranked
        )
    )


# ============================================================
# 11. CATALOG COVERAGE
# ============================================================

def catalog_coverage(
    recommendations_by_user: dict,
    catalog_movie_ids,
) -> float:
    """Calculate the proportion of the catalog recommended."""

    if not isinstance(
        recommendations_by_user,
        dict,
    ):
        raise ValueError(
            "Recommendations must be grouped by user."
        )

    catalog = set(
        validate_movie_ids(
            catalog_movie_ids
        )
    )

    recommended_movies = set()

    for recommendations in recommendations_by_user.values():

        ranked = validate_recommendations(
            recommendations
        )

        recommended_movies.update(
            ranked
        )

    if not recommended_movies.issubset(catalog):
        raise ValueError(
            "Recommendations contain movies "
            "outside the catalog."
        )

    if not catalog:
        return 0.0

    return float(
        len(recommended_movies)
        / len(catalog)
    )


# ============================================================
# 12. PREDICTION COVERAGE
# ============================================================

def prediction_coverage(
    predicted_count: int,
    requested_count: int,
) -> float:
    """Calculate the proportion of ratings with valid predictions."""

    if (
        type(predicted_count) is not int
        or predicted_count < 0
    ):
        raise ValueError(
            "Predicted count must be "
            "a nonnegative integer."
        )

    if (
        type(requested_count) is not int
        or requested_count < 0
    ):
        raise ValueError(
            "Requested count must be "
            "a nonnegative integer."
        )

    if predicted_count > requested_count:
        raise ValueError(
            "Predicted count cannot exceed "
            "requested count."
        )

    if requested_count == 0:
        return 0.0

    return float(
        predicted_count / requested_count
    )


# ============================================================
# 13. INDIVIDUAL RANKING METRICS
# ============================================================

def calculate_ranking_metrics(
    recommendations,
    relevant_movies,
    k: int = DEFAULT_K,
) -> dict:
    """Calculate all ranking metrics for one user."""

    validate_k(k)

    ranked = validate_recommendations(
        recommendations
    )[:k]

    relevant = set(
        validate_movie_ids(
            relevant_movies
        )
    )

    hits = sum(
        movie_id in relevant
        for movie_id in ranked
    )

    return {
        "k": k,

        "recommended_count": len(ranked),

        "relevant_count": len(relevant),

        "hits": hits,

        "precision": precision_at_k(
            ranked,
            relevant,
            k,
        ),

        "recall": recall_at_k(
            ranked,
            relevant,
            k,
        ),

        "ndcg": ndcg_at_k(
            ranked,
            relevant,
            k,
        ),

        "hit_rate": hit_rate_at_k(
            ranked,
            relevant,
            k,
        ),
    }


# ============================================================
# 14. AGGREGATED RANKING METRICS
# ============================================================

def aggregate_ranking_metrics(
    recommendations_by_user: dict,
    relevant_movies_by_user: dict,
    k: int = DEFAULT_K,
) -> dict:
    """Calculate macro-averaged ranking metrics across users."""

    validate_k(k)

    if not isinstance(
        recommendations_by_user,
        dict,
    ):
        raise ValueError(
            "Recommendations must be grouped by user."
        )

    if not isinstance(
        relevant_movies_by_user,
        dict,
    ):
        raise ValueError(
            "Relevant movies must be grouped by user."
        )

    unknown_users = (
        set(recommendations_by_user)
        - set(relevant_movies_by_user)
    )

    if unknown_users:
        raise ValueError(
            "Recommendations contain unknown evaluation users."
        )

    user_metrics = []

    skipped_users = 0

    users_without_recommendations = 0

    for user_id, relevant_movies in (
        relevant_movies_by_user.items()
    ):

        relevant = set(
            validate_movie_ids(
                relevant_movies
            )
        )

        recommendations = validate_recommendations(
            recommendations_by_user.get(
                user_id,
                [],
            )
        )

        # Ranking metrics require at least one relevant movie.
        if not relevant:

            skipped_users += 1

            continue

        if not recommendations:

            users_without_recommendations += 1

        metrics = calculate_ranking_metrics(
            recommendations,
            relevant,
            k,
        )

        user_metrics.append(
            metrics
        )

    evaluated_users = len(
        user_metrics
    )

    def average_metric(name: str):
        """Return a macro-average for the selected metric."""

        if not user_metrics:
            return None

        return float(
            np.mean([
                metrics[name]
                for metrics in user_metrics
            ])
        )

    return {
        "k": k,

        "total_users": len(
            relevant_movies_by_user
        ),

        "evaluated_users": evaluated_users,

        "skipped_users": skipped_users,

        "users_without_recommendations": (
            users_without_recommendations
        ),

        "precision_at_k": average_metric(
            "precision"
        ),

        "recall_at_k": average_metric(
            "recall"
        ),

        "ndcg_at_k": average_metric(
            "ndcg"
        ),

        "hit_rate_at_k": average_metric(
            "hit_rate"
        ),

        "average_recommendation_count": (
            average_metric(
                "recommended_count"
            )
        ),

        "average_relevant_count": (
            average_metric(
                "relevant_count"
            )
        ),

        "total_hits": sum(
            metrics["hits"]
            for metrics in user_metrics
        ),
    }


# ============================================================
# 15. AGGREGATED PREDICTION METRICS
# ============================================================

def calculate_prediction_metrics(
    actual,
    predicted,
    requested_count: int | None = None,
) -> dict:
    """Calculate prediction errors and prediction coverage."""

    actual_values = validate_rating_values(
        actual
    )

    predicted_values = validate_rating_values(
        predicted
    )

    if len(actual_values) != len(predicted_values):
        raise ValueError(
            "Actual and predicted ratings must "
            "have the same length."
        )

    predicted_count = len(
        predicted_values
    )

    if requested_count is None:

        requested_count = predicted_count

    coverage = prediction_coverage(
        predicted_count,
        requested_count,
    )

    if predicted_count == 0:

        return {
            "mae": None,
            "rmse": None,
            "predicted_count": 0,
            "requested_count": requested_count,
            "prediction_coverage": coverage,
        }

    return {
        "mae": mean_absolute_error(
            actual_values,
            predicted_values,
        ),

        "rmse": root_mean_squared_error(
            actual_values,
            predicted_values,
        ),

        "predicted_count": predicted_count,

        "requested_count": requested_count,

        "prediction_coverage": coverage,
    }
