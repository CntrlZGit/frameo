
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Hybrid recommendation engine combining multiple algorithms."""

import math
from pathlib import Path

import numpy as np

from frameo.storage.repository import MovieRepository

from frameo.recommendations.popularity import (
    PopularityRecommender,
)

from frameo.recommendations.content_based import (
    ContentBasedRecommender,
)

from frameo.recommendations.collaborative import (
    CollaborativeRecommender,
)


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_LIMIT = 20
DEFAULT_MIN_VOTES = 10
DEFAULT_MIN_SUPPORT = 2

DEFAULT_COLLABORATIVE_WEIGHT = 0.20
DEFAULT_CONTENT_WEIGHT = 0.20
DEFAULT_POPULARITY_WEIGHT = 0.60

DEFAULT_POSITIVE_THRESHOLD = 4.0
DEFAULT_NEGATIVE_THRESHOLD = 2.5

DEFAULT_NEGATIVE_PENALTY = 0.50

MIN_RATING = 0.5
MAX_RATING = 5.0


# ============================================================
# 02. SCORE NORMALIZATION
# ============================================================

def normalize_rating(rating: float) -> float:
    """Normalize a MovieLens rating to a zero-to-one scale."""

    if (
        isinstance(rating, bool)
        or not isinstance(rating, (int, float))
        or not math.isfinite(rating)
        or not MIN_RATING <= rating <= MAX_RATING
    ):
        raise ValueError(
            "Rating must be between 0.5 and 5.0."
        )

    return (
        (rating - MIN_RATING)
        / (MAX_RATING - MIN_RATING)
    )


def normalize_weights(
    collaborative_weight: float,
    content_weight: float,
    popularity_weight: float,
) -> dict[str, float]:
    """Normalize nonnegative recommendation weights."""

    weights = {
        "collaborative": collaborative_weight,
        "content": content_weight,
        "popularity": popularity_weight,
    }

    for weight in weights.values():

        if (
            isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or not math.isfinite(weight)
            or weight < 0
        ):
            raise ValueError(
                "Recommendation weights must be finite "
                "and nonnegative."
            )

    total = sum(weights.values())

    if not math.isfinite(total) or total <= 0:
        raise ValueError(
            "At least one recommendation weight "
            "must be positive and the total must be finite."
        )

    return {
        name: weight / total
        for name, weight in weights.items()
    }


# ============================================================
# 03. HYBRID RECOMMENDER
# ============================================================

class HybridRecommender:
    """Combine popularity, content and collaborative scores."""

    def __init__(
        self,
        database_path: str | Path,
        collaborative_weight: float = (
            DEFAULT_COLLABORATIVE_WEIGHT
        ),
        content_weight: float = (
            DEFAULT_CONTENT_WEIGHT
        ),
        popularity_weight: float = (
            DEFAULT_POPULARITY_WEIGHT
        ),
        positive_threshold: float = (
            DEFAULT_POSITIVE_THRESHOLD
        ),
        negative_threshold: float = (
            DEFAULT_NEGATIVE_THRESHOLD
        ),
        negative_penalty: float = (
            DEFAULT_NEGATIVE_PENALTY
        ),
    ):
        """Initialize the hybrid recommendation engine."""

        self.weights = normalize_weights(
            collaborative_weight,
            content_weight,
            popularity_weight,
        )

        normalize_rating(positive_threshold)
        normalize_rating(negative_threshold)

        if negative_threshold >= positive_threshold:
            raise ValueError(
                "Negative threshold must be lower "
                "than positive threshold."
            )

        if (
            isinstance(negative_penalty, bool)
            or not isinstance(
                negative_penalty, (int, float)
            )
            or not math.isfinite(negative_penalty)
            or not 0 <= negative_penalty <= 1
        ):
            raise ValueError(
                "Negative penalty must be between 0 and 1."
            )

        self.database_path = Path(database_path)

        self.repository = MovieRepository(
            self.database_path
        )

        self.positive_threshold = positive_threshold
        self.negative_threshold = negative_threshold
        self.negative_penalty = negative_penalty

        self.popularity_model = PopularityRecommender(
            self.database_path
        )

        self.content_model = ContentBasedRecommender(
            self.database_path
        )

        self.collaborative_model = CollaborativeRecommender(
            self.database_path
        )

        self.movies = {}
        self.movie_ids = []
        self.movie_index = {}

        self.popularity_scores = {}

        self._build_catalog()
        self._build_popularity_scores()

    # ========================================================
    # 04. CATALOG PREPARATION
    # ========================================================

    def _build_catalog(self):
        """Build a shared movie catalog."""

        self.movies = {
            movie_id: {
                **movie,
                "genres": list(movie["genres"]),
            }
            for movie_id, movie
            in self.content_model.movies.items()
        }

        self.movie_ids = list(
            self.content_model.movie_ids
        )

        self.movie_index = {
            movie_id: index
            for index, movie_id
            in enumerate(self.movie_ids)
        }

    def _build_popularity_scores(self):
        """Cache weighted popularity scores for rated movies."""

        self.popularity_scores = {}

        global_average = (
            self.popularity_model.get_global_average()
        )

        if global_average is None:
            return

        prior_weight = self.popularity_model.prior_weight

        # Calculate exact rating aggregates from observed ratings.
        rating_counts = (
            self.collaborative_model.rated_mask.sum(axis=0)
        )

        rating_sums = (
            self.collaborative_model.rating_matrix.sum(
                axis=0,
                dtype=np.float64
            )
        )

        for movie_id, count, rating_sum in zip(
            self.collaborative_model.movie_ids,
            rating_counts,
            rating_sums,
        ):

            if count <= 0:
                continue

            weighted_rating = (
                float(rating_sum)
                + prior_weight * global_average
            ) / (
                int(count) + prior_weight
            )

            weighted_rating = float(
                np.clip(
                    weighted_rating,
                    MIN_RATING,
                    MAX_RATING
                )
            )

            self.popularity_scores[movie_id] = (
                normalize_rating(weighted_rating)
            )

    # ========================================================
    # 05. MODEL STATISTICS
    # ========================================================

    def get_model_stats(self) -> dict:
        """Return hybrid engine configuration and statistics."""

        return {
            "total_movies": len(self.movie_ids),

            "total_users": len(
                self.collaborative_model.user_ids
            ),

            "popularity_candidates": len(
                self.popularity_scores
            ),

            "weights": self.weights.copy(),

            "positive_threshold": (
                self.positive_threshold
            ),

            "negative_threshold": (
                self.negative_threshold
            ),

            "negative_penalty": self.negative_penalty,

            "content_model": (
                self.content_model.get_model_stats()
            ),

            "collaborative_model": (
                self.collaborative_model.get_model_stats()
            ),
        }

    # ========================================================
    # 06. USER PROFILE PREPARATION
    # ========================================================

    def _validate_profile(
        self,
        ratings: dict[int, float],
    ):
        """Validate movie identifiers and rating values."""

        self.collaborative_model._prepare_profile(
            ratings
        )

    def _split_preferences(
        self,
        ratings: dict[int, float],
    ) -> tuple[dict, dict]:
        """Separate positive and negative user preferences."""

        positive = {}
        negative = {}

        for movie_id, rating in ratings.items():

            if rating >= self.positive_threshold:

                positive[movie_id] = float(rating)

            elif rating <= self.negative_threshold:

                negative[movie_id] = float(rating)

        return positive, negative

    # ========================================================
    # 07. CONTENT PROFILE CONSTRUCTION
    # ========================================================

    def _build_preference_vector(
        self,
        ratings: dict[int, float],
        negative: bool = False,
    ) -> np.ndarray | None:
        """Build a normalized movie feature preference vector."""

        matrix = self.content_model.feature_matrix

        if not ratings or matrix.shape[1] == 0:
            return None

        vector = np.zeros(
            matrix.shape[1],
            dtype=np.float64
        )

        for movie_id, rating in ratings.items():

            if movie_id not in self.movie_index:
                continue

            index = self.movie_index[movie_id]

            features = matrix[index]

            if not np.any(features):
                continue

            if negative:

                weight = (
                    MAX_RATING - rating
                ) / (
                    MAX_RATING - MIN_RATING
                )

            else:

                weight = normalize_rating(rating)

            vector += features * weight

        norm = np.linalg.norm(vector)

        if norm == 0:
            return None

        return vector / norm

    # ========================================================
    # 08. CONTENT-BASED SCORING
    # ========================================================

    def _get_content_scores(
        self,
        ratings: dict[int, float],
    ) -> dict[int, float]:
        """Score movies against positive and negative preferences."""

        positive, negative = (
            self._split_preferences(ratings)
        )

        positive_vector = (
            self._build_preference_vector(
                positive
            )
        )

        if positive_vector is None:
            return {}

        matrix = self.content_model.feature_matrix

        positive_scores = np.clip(
            np.einsum(
                "ij,j->i", matrix, positive_vector, dtype=np.float64
            ),
            0.0,
            1.0
        )

        negative_vector = (
            self._build_preference_vector(
                negative,
                negative=True
            )
        )

        if negative_vector is not None:

            negative_scores = np.clip(
                np.einsum(
                    "ij,j->i", matrix, negative_vector, dtype=np.float64
                ),
                0.0,
                1.0
            )

            positive_scores = (
                positive_scores
                * (
                    1.0
                    - self.negative_penalty
                    * negative_scores
                )
            )

        final_scores = np.clip(
            positive_scores,
            0.0,
            1.0
        )

        # Movies without features have no content evidence.
        has_features = np.any(
            matrix,
            axis=1
        )

        return {
            movie_id: float(final_scores[index])
            for index, movie_id
            in enumerate(self.movie_ids)
            if (
                movie_id not in ratings
                and has_features[index]
            )
        }

    # ========================================================
    # 09. COLLABORATIVE SCORING
    # ========================================================

    def _get_collaborative_scores(
        self,
        ratings: dict[int, float],
        min_support: int,
        exclude_user_id: int | None = None,
    ) -> dict[int, dict]:
        """Retrieve collaborative scores and supporting evidence."""

        positions, values = (
            self.collaborative_model._prepare_profile(
                ratings
            )
        )

        if (
            len(positions)
            < self.collaborative_model.min_common
        ):
            return {}

        result = (
            self.collaborative_model._predict_ratings(
                positions,
                values,
                exclude_user_id=exclude_user_id
            )
        )

        if result is None:
            return {}

        predictions, support_counts, confidence = result

        scores = {}

        valid_indices = np.flatnonzero(
            np.isfinite(predictions) & (support_counts >= min_support)
        )

        for index in valid_indices:

            prediction = predictions[index]

            movie_id = (
                self.collaborative_model.movie_ids[index]
            )

            scores[movie_id] = {
                "score": normalize_rating(
                    float(prediction)
                ),

                "predicted_rating": float(
                    prediction
                ),

                "neighbor_support": int(
                    support_counts[index]
                ),

                "confidence_score": float(
                    confidence[index]
                ),
            }

        return scores

    # ========================================================
    # 10. ACTIVE WEIGHT SELECTION
    # ========================================================

    def _get_active_weights(
        self,
        has_collaborative: bool,
        has_content: bool,
        has_popularity: bool,
    ) -> dict[str, float]:
        """Redistribute weights across available algorithms."""

        available = {
            "collaborative": has_collaborative,
            "content": has_content,
            "popularity": has_popularity,
        }

        weights = {
            name: (
                self.weights[name]
                if available[name]
                else 0.0
            )
            for name in self.weights
        }

        total = sum(weights.values())

        if total <= 0:

            # Use popularity as the final cold-start fallback.
            if has_popularity:
                return {
                    "collaborative": 0.0,
                    "content": 0.0,
                    "popularity": 1.0,
                }

            return {
                "collaborative": 0.0,
                "content": 0.0,
                "popularity": 0.0,
            }

        return {
            name: weight / total
            for name, weight in weights.items()
        }

    # ========================================================
    # 11. HYBRID SCORE CALCULATION
    # ========================================================

    def _calculate_hybrid_score(
        self,
        collaborative_score: float | None,
        content_score: float | None,
        popularity_score: float | None,
        active_weights: dict[str, float],
    ) -> float:
        """Calculate a weighted score using available evidence."""

        scores = {
            "collaborative": collaborative_score,
            "content": content_score,
            "popularity": popularity_score,
        }

        # Missing candidate-level evidence contributes no score.
        # Weights remain consistent across the candidate catalog.
        score = sum(
            active_weights[name]
            * (
                value
                if value is not None
                else 0.0
            )
            for name, value in scores.items()
        )

        # Scalar clipping avoids allocating NumPy temporaries.
        if score < 0.0:
            return 0.0

        if score > 1.0:
            return 1.0

        return float(score)

    # ========================================================
    # 12. RECOMMENDATION EXPLANATIONS
    # ========================================================

    def _get_recommendation_reason(
        self,
        collaborative_score: float | None,
        content_score: float | None,
        popularity_score: float | None,
        active_weights: dict[str, float],
    ) -> str:
        """Generate a deterministic recommendation explanation."""

        scores = {
            "collaborative": collaborative_score,
            "content": content_score,
            "popularity": popularity_score,
        }

        contributions = {
            name: (
                score * active_weights[name]
                if score is not None
                else 0.0
            )
            for name, score in scores.items()
        }

        dominant = max(
            contributions,
            key=contributions.get
        )

        if contributions[dominant] <= 0:
            return "Matches the selected catalog filters."

        reasons = {
            "collaborative": (
                "Recommended by users with similar "
                "rating preferences."
            ),

            "content": (
                "Matches characteristics of movies "
                "you have rated positively."
            ),

            "popularity": (
                "Well-rated by the MovieLens community, "
                "with rating volume taken into account."
            ),
        }

        return reasons[dominant]

    # ========================================================
    # 13. RECOMMENDATION TYPE
    # ========================================================

    def _get_recommendation_type(
        self,
        active_weights: dict[str, float],
    ) -> str:
        """Identify the active recommendation strategy."""

        active = [
            name
            for name, weight in active_weights.items()
            if weight > 0
        ]

        if len(active) > 1:
            return "hybrid"

        if active == ["content"]:
            return "content_based"

        if active == ["collaborative"]:
            return "collaborative"

        if active == ["popularity"]:
            return "popularity"

        return "unavailable"

    # ========================================================
    # 14. HYBRID RECOMMENDATION GENERATION
    # ========================================================

    def recommend_from_ratings(
        self,
        ratings: dict[int, float],
        limit: int = DEFAULT_LIMIT,
        min_votes: int = DEFAULT_MIN_VOTES,
        min_support: int = DEFAULT_MIN_SUPPORT,
        genre: str | None = None,
        offset: int = 0,
        exclude_user_id: int | None = None,
    ) -> list[dict]:
        """Generate personalized hybrid movie recommendations."""

        self.repository._validate_pagination(
            limit,
            offset
        )

        if type(min_votes) is not int or min_votes < 0:
            raise ValueError(
                "Minimum votes must be a nonnegative integer."
            )

        if type(min_support) is not int or min_support <= 0:
            raise ValueError(
                "Minimum support must be a positive integer."
            )

        if genre is not None and not isinstance(genre, str):
            raise ValueError(
                "Genre must be a string or None."
            )

        self._validate_profile(ratings)

        normalized_genre = (
            genre.strip().casefold()
            if genre and genre.strip()
            else None
        )

        # Select eligible movies before combining scores.
        eligible_movies = {}

        for movie_id, movie in self.movies.items():

            if movie_id in ratings:
                continue

            if movie["rating_count"] < min_votes:
                continue

            if normalized_genre is not None:

                movie_genres = {
                    name.casefold()
                    for name in movie["genres"]
                }

                if normalized_genre not in movie_genres:
                    continue

            eligible_movies[movie_id] = movie

        if not eligible_movies:
            return []

        # Generate personalized scores.
        content_scores = (
            self._get_content_scores(ratings)
            if self.weights["content"] > 0
            else {}
        )

        collaborative_scores = (
            self._get_collaborative_scores(
                ratings,
                min_support=min_support,
                exclude_user_id=exclude_user_id
            )
            if self.weights["collaborative"] > 0
            else {}
        )

        # Determine whether each algorithm provides evidence
        # within the eligible candidate catalog.
        has_collaborative = any(
            movie_id in collaborative_scores
            for movie_id in eligible_movies
        )

        has_content = any(
            content_scores.get(movie_id, 0.0) > 0
            for movie_id in eligible_movies
        )

        has_popularity = any(
            movie_id in self.popularity_scores
            for movie_id in eligible_movies
        )

        active_weights = self._get_active_weights(
            has_collaborative=has_collaborative,
            has_content=has_content,
            has_popularity=has_popularity,
        )

        recommendation_type = (
            self._get_recommendation_type(
                active_weights
            )
        )

        if recommendation_type == "unavailable":
            return []

        ranked_candidates = []

        for movie_id, movie in eligible_movies.items():

            collaborative_data = (
                collaborative_scores.get(movie_id)
            )

            collaborative_score = (
                collaborative_data["score"]
                if collaborative_data is not None
                else None
            )

            content_score = content_scores.get(
                movie_id
            )

            popularity_score = (
                self.popularity_scores.get(movie_id)
            )

            hybrid_score = self._calculate_hybrid_score(
                collaborative_score=collaborative_score,
                content_score=content_score,
                popularity_score=popularity_score,
                active_weights=active_weights,
            )

            if hybrid_score <= 0:
                continue

            ranked_candidates.append((
                movie_id,
                hybrid_score,
                collaborative_data,
                collaborative_score,
                content_score,
                popularity_score,
            ))

        # Rank raw scores before constructing response dictionaries.
        ranked_candidates.sort(
            key=lambda candidate: (
                -candidate[1],
                -eligible_movies[candidate[0]]["rating_count"],
                -(eligible_movies[candidate[0]]["average_rating"] or 0.0),
                candidate[0],
            )
        )

        results = []

        for (
            movie_id,
            hybrid_score,
            collaborative_data,
            collaborative_score,
            content_score,
            popularity_score,
        ) in ranked_candidates[offset:offset + limit]:

            movie = eligible_movies[movie_id]

            recommendation = {
                **movie,
                "genres": list(movie["genres"]),
            }

            recommendation["hybrid_score"] = (
                hybrid_score
            )

            recommendation["collaborative_score"] = (
                collaborative_score
            )

            recommendation["content_score"] = (
                content_score
            )

            recommendation["popularity_score"] = (
                popularity_score
            )

            recommendation["predicted_rating"] = (
                collaborative_data["predicted_rating"]
                if collaborative_data is not None
                else None
            )

            recommendation["neighbor_support"] = (
                collaborative_data["neighbor_support"]
                if collaborative_data is not None
                else 0
            )

            recommendation["confidence_score"] = (
                collaborative_data["confidence_score"]
                if collaborative_data is not None
                else 0.0
            )

            recommendation["active_weights"] = (
                active_weights.copy()
            )

            recommendation["recommendation_type"] = (
                recommendation_type
            )

            recommendation["recommendation_reason"] = (
                self._get_recommendation_reason(
                    collaborative_score=collaborative_score,
                    content_score=content_score,
                    popularity_score=popularity_score,
                    active_weights=active_weights,
                )
            )

            results.append(recommendation)

        # Round scores only after ranking and pagination.
        score_fields = [
            "hybrid_score",
            "collaborative_score",
            "content_score",
            "popularity_score",
            "predicted_rating",
            "confidence_score",
        ]

        for movie in results:

            for field in score_fields:

                if movie[field] is not None:

                    movie[field] = round(
                        float(movie[field]),
                        4
                    )

        return results

    # ========================================================
    # 15. HISTORICAL USER RECOMMENDATIONS
    # ========================================================

    def recommend(
        self,
        user_id: int,
        limit: int = DEFAULT_LIMIT,
        min_votes: int = DEFAULT_MIN_VOTES,
        min_support: int = DEFAULT_MIN_SUPPORT,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Recommend movies to a historical MovieLens user."""

        ratings = (
            self.collaborative_model.get_user_ratings(
                user_id
            )
        )

        return self.recommend_from_ratings(
            ratings=ratings,
            limit=limit,
            min_votes=min_votes,
            min_support=min_support,
            genre=genre,
            offset=offset,
            exclude_user_id=user_id,
        )

    # ========================================================
    # 16. COLD-START RECOMMENDATIONS
    # ========================================================

    def recommend_cold_start(
        self,
        limit: int = DEFAULT_LIMIT,
        min_votes: int = DEFAULT_MIN_VOTES,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Recommend movies to users without rating history."""

        return self.recommend_from_ratings(
            ratings={},
            limit=limit,
            min_votes=min_votes,
            genre=genre,
            offset=offset,
        )
