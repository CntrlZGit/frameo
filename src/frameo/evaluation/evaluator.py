
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Offline evaluation of movie recommendation algorithms."""

import math
import time
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd

from frameo.storage.database import get_connection

from frameo.recommendations.hybrid import (
    HybridRecommender,
)

from frameo.evaluation.split import (
    validate_ratings_dataframe,
)

from frameo.evaluation.metrics import (
    DEFAULT_K,
    DEFAULT_RELEVANCE_THRESHOLD,
    validate_rating_values,
    validate_k,
    get_relevant_movies,
    aggregate_ranking_metrics,
    calculate_prediction_metrics,
    catalog_coverage,
)


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_MIN_VOTES = 0
DEFAULT_MIN_SUPPORT = 2
DEFAULT_RANDOM_STATE = 42

RANKING_MODELS = (
    "popularity",
    "content_based",
    "collaborative",
    "hybrid",
)

PREDICTION_MODELS = (
    "global_mean",
    "user_mean",
    "collaborative",
)


# ============================================================
# 02. MODEL EVALUATOR
# ============================================================

class ModelEvaluator:
    """Evaluate recommendation models on held-out ratings."""

    def __init__(
        self,
        database_path: str | Path,
        test_ratings: pd.DataFrame,
        k: int = DEFAULT_K,
        relevance_threshold: float = (
            DEFAULT_RELEVANCE_THRESHOLD
        ),
        min_votes: int = DEFAULT_MIN_VOTES,
        min_support: int = DEFAULT_MIN_SUPPORT,
        max_users: int | None = None,
        random_state: int = DEFAULT_RANDOM_STATE,
        hybrid_options: dict | None = None,
    ):
        """Initialize the offline evaluation environment."""

        validate_k(k)

        if k > 100:
            raise ValueError(
                "K cannot exceed 100."
            )

        validate_rating_values([
            relevance_threshold
        ])

        if (
            type(min_votes) is not int
            or min_votes < 0
        ):
            raise ValueError(
                "Minimum votes must be "
                "a nonnegative integer."
            )

        if (
            type(min_support) is not int
            or min_support <= 0
        ):
            raise ValueError(
                "Minimum support must be "
                "a positive integer."
            )

        if max_users is not None:

            if (
                type(max_users) is not int
                or max_users <= 0
            ):
                raise ValueError(
                    "Maximum users must be "
                    "a positive integer or None."
                )

        if (
            type(random_state) is not int
            or random_state < 0
        ):
            raise ValueError(
                "Random state must be "
                "a nonnegative integer."
            )

        if (
            hybrid_options is not None
            and not isinstance(hybrid_options, dict)
        ):
            raise ValueError(
                "Hybrid options must be a dictionary."
            )

        self.database_path = Path(database_path)

        if not self.database_path.is_file():
            raise FileNotFoundError(
                f"Training database not found: "
                f"{self.database_path}"
            )

        validate_ratings_dataframe(test_ratings)

        self.test_ratings = (
            test_ratings.copy(deep=True)
            .sort_values(["user_id", "movie_id"])
            .reset_index(drop=True)
        )

        self.k = k
        self.relevance_threshold = relevance_threshold
        self.min_votes = min_votes
        self.min_support = min_support
        self.max_users = max_users
        self.random_state = random_state

        self.hybrid_options = (
            dict(hybrid_options)
            if hybrid_options is not None
            else {}
        )

        self.train_profiles = {}
        self.test_profiles = {}

        self.catalog_movie_ids = []
        self.training_rating_count = 0

        # Validate the evaluation data before fitting models.
        self._load_evaluation_data()
        self._validate_data_isolation()

        self.evaluation_user_ids = (
            self._select_evaluation_users()
        )

        # Share component models to avoid duplicate matrices.
        self.hybrid_model = HybridRecommender(
            self.database_path,
            **self.hybrid_options,
        )

        self.popularity_model = (
            self.hybrid_model.popularity_model
        )

        self.content_model = (
            self.hybrid_model.content_model
        )

        self.collaborative_model = (
            self.hybrid_model.collaborative_model
        )

        self.eligible_movie_ids = (
            self._get_eligible_movie_ids()
        )

        self._eligible_movie_set = set(
            self.eligible_movie_ids
        )

        self._popularity_ranking = (
            self._build_popularity_ranking()
        )

    # ========================================================
    # 03. EVALUATION DATA EXTRACTION
    # ========================================================

    def _load_evaluation_data(self):
        """Load training and held-out user rating profiles."""

        with closing(
            get_connection(self.database_path)
        ) as connection:

            connection.execute(
                "PRAGMA query_only = ON"
            )

            movie_rows = connection.execute(
                """
                SELECT movie_id
                FROM movies
                ORDER BY movie_id
                """
            ).fetchall()

            rating_rows = connection.execute(
                """
                SELECT user_id, movie_id, rating
                FROM ratings
                ORDER BY user_id, movie_id
                """
            ).fetchall()

        self.catalog_movie_ids = [
            int(row["movie_id"])
            for row in movie_rows
        ]

        self.training_rating_count = len(
            rating_rows
        )

        if not rating_rows:
            raise ValueError(
                "Training database contains no ratings."
            )

        self.train_profiles = {}

        for row in rating_rows:

            user_id = int(row["user_id"])
            movie_id = int(row["movie_id"])
            rating = float(row["rating"])

            self.train_profiles.setdefault(
                user_id,
                {},
            )[movie_id] = rating

        self.test_profiles = {}

        for row in self.test_ratings.itertuples(
            index=False
        ):

            user_id = int(row.user_id)
            movie_id = int(row.movie_id)
            rating = float(row.rating)

            self.test_profiles.setdefault(
                user_id,
                {},
            )[movie_id] = rating

    # ========================================================
    # 04. DATA ISOLATION
    # ========================================================

    def _validate_data_isolation(self):
        """Prevent overlapping training and evaluation ratings."""

        catalog = set(
            self.catalog_movie_ids
        )

        for user_id, profile in (
            self.test_profiles.items()
        ):

            if user_id not in self.train_profiles:
                raise ValueError(
                    f"Test user {user_id} does not "
                    "exist in training data."
                )

            unknown_movies = set(profile) - catalog

            if unknown_movies:
                raise ValueError(
                    f"Unknown test movie IDs: "
                    f"{sorted(unknown_movies)}"
                )

            overlapping_movies = (
                set(profile)
                & set(self.train_profiles[user_id])
            )

            if overlapping_movies:
                raise ValueError(
                    f"Data leakage detected for user "
                    f"{user_id}: overlapping ratings "
                    f"{sorted(overlapping_movies)}"
                )

        with closing(
            get_connection(self.database_path)
        ) as connection:

            connection.execute(
                "PRAGMA query_only = ON"
            )

            tag_count = connection.execute(
                "SELECT COUNT(*) FROM tags"
            ).fetchone()[0]

        if tag_count != 0:
            raise ValueError(
                "Evaluation database must not contain "
                "user-generated tags."
            )

    # ========================================================
    # 05. EVALUATION USER SELECTION
    # ========================================================

    def _select_evaluation_users(self) -> list[int]:
        """Select a reproducible evaluation user sample."""

        user_ids = sorted(
            self.test_profiles
        )

        if (
            self.max_users is None
            or self.max_users >= len(user_ids)
        ):
            return user_ids

        rng = np.random.default_rng(
            self.random_state
        )

        selected = rng.choice(
            user_ids,
            size=self.max_users,
            replace=False,
        )

        return sorted(
            int(user_id)
            for user_id in selected
        )

    # ========================================================
    # 06. ELIGIBLE CANDIDATES
    # ========================================================

    def _get_eligible_movie_ids(self) -> list[int]:
        """Identify movies satisfying the rating count filter."""

        return [
            movie_id
            for movie_id in self.catalog_movie_ids
            if (
                self.hybrid_model.movies[
                    movie_id
                ]["rating_count"]
                >= self.min_votes
            )
        ]

    # ========================================================
    # 07. EVALUATION CONFIGURATION
    # ========================================================

    def get_evaluation_stats(self) -> dict:
        """Return evaluation dataset and configuration statistics."""

        selected_test_ratings = sum(
            len(self.test_profiles[user_id])
            for user_id in self.evaluation_user_ids
        )

        relevant_ratings = sum(
            len(
                get_relevant_movies(
                    self.test_profiles[user_id],
                    threshold=self.relevance_threshold,
                )
            )
            for user_id in self.evaluation_user_ids
        )

        relevant_users = sum(
            bool(
                get_relevant_movies(
                    self.test_profiles[user_id],
                    threshold=self.relevance_threshold,
                )
            )
            for user_id in self.evaluation_user_ids
        )

        return {
            "database_path": str(
                self.database_path
            ),

            "training_ratings": (
                self.training_rating_count
            ),

            "total_test_ratings": len(
                self.test_ratings
            ),

            "selected_test_ratings": (
                selected_test_ratings
            ),

            "training_users": len(
                self.train_profiles
            ),

            "total_test_users": len(
                self.test_profiles
            ),

            "selected_users": len(
                self.evaluation_user_ids
            ),

            "users_with_relevant_movies": (
                relevant_users
            ),

            "relevant_test_ratings": (
                relevant_ratings
            ),

            "catalog_movies": len(
                self.catalog_movie_ids
            ),

            "eligible_movies": len(
                self.eligible_movie_ids
            ),

            "overlapping_ratings": 0,

            "k": self.k,

            "relevance_threshold": (
                self.relevance_threshold
            ),

            "min_votes": self.min_votes,

            "min_support": self.min_support,

            "random_state": self.random_state,

            "hybrid_weights": (
                self.hybrid_model.weights.copy()
            ),
        }

    # ========================================================
    # 08. POPULARITY RANKING
    # ========================================================

    def _build_popularity_ranking(self) -> list[int]:
        """Build the shared popularity ranking from training data."""

        candidates = [
            movie_id
            for movie_id in self.eligible_movie_ids
            if movie_id in self.hybrid_model.popularity_scores
        ]

        candidates.sort(
            key=lambda movie_id: (
                -self.hybrid_model.popularity_scores[
                    movie_id
                ],
                -self.hybrid_model.movies[
                    movie_id
                ]["rating_count"],
                movie_id,
            )
        )

        return candidates

    def _rank_popularity(
        self,
        profile: dict[int, float],
    ) -> list[int]:
        """Recommend popular movies not rated in training."""

        return [
            movie_id
            for movie_id in self._popularity_ranking
            if movie_id not in profile
        ][:self.k]

    # ========================================================
    # 09. CONTENT-BASED RANKING
    # ========================================================

    def _rank_content(
        self,
        profile: dict[int, float],
    ) -> list[int]:
        """Rank movies by personalized content similarity."""

        # Use the same content profile construction as the
        # hybrid engine, without the other score components.
        scores = self.hybrid_model._get_content_scores(
            profile
        )

        candidates = [
            movie_id
            for movie_id, score in scores.items()
            if (
                score > 0
                and movie_id in self._eligible_movie_set
                and movie_id not in profile
            )
        ]

        candidates.sort(
            key=lambda movie_id: (
                -scores[movie_id],
                -self.hybrid_model.movies[
                    movie_id
                ]["rating_count"],
                -(
                    self.hybrid_model.movies[
                        movie_id
                    ]["average_rating"]
                    or 0.0
                ),
                movie_id,
            )
        )

        return candidates[:self.k]

    # ========================================================
    # 10. COLLABORATIVE RANKING
    # ========================================================

    def _rank_collaborative(
        self,
        user_id: int,
        profile: dict[int, float],
    ) -> list[int]:
        """Rank movies using predicted user ratings."""

        recommendations = (
            self.collaborative_model.recommend_from_ratings(
                ratings=profile,
                limit=self.k,
                min_support=self.min_support,
                min_votes=self.min_votes,
                exclude_user_id=user_id,
            )
        )

        return [
            movie["movie_id"]
            for movie in recommendations
        ]

    # ========================================================
    # 11. HYBRID RANKING
    # ========================================================

    def _rank_hybrid(
        self,
        user_id: int,
        profile: dict[int, float],
    ) -> list[int]:
        """Rank movies using the hybrid recommendation engine."""

        recommendations = (
            self.hybrid_model.recommend_from_ratings(
                ratings=profile,
                limit=self.k,
                min_votes=self.min_votes,
                min_support=self.min_support,
                exclude_user_id=user_id,
            )
        )

        return [
            movie["movie_id"]
            for movie in recommendations
        ]

    # ========================================================
    # 12. RANKING DISPATCH
    # ========================================================

    def _get_recommendations(
        self,
        model_name: str,
        user_id: int,
    ) -> list[int]:
        """Generate recommendations using training ratings only."""

        profile = self.train_profiles[user_id]

        if model_name == "popularity":

            recommendations = (
                self._rank_popularity(profile)
            )

        elif model_name == "content_based":

            recommendations = (
                self._rank_content(profile)
            )

        elif model_name == "collaborative":

            recommendations = (
                self._rank_collaborative(
                    user_id,
                    profile,
                )
            )

        elif model_name == "hybrid":

            recommendations = (
                self._rank_hybrid(
                    user_id,
                    profile,
                )
            )

        else:

            raise ValueError(
                f"Unknown ranking model: {model_name}"
            )

        # Verify that every model follows the evaluation protocol.
        if len(recommendations) > self.k:
            raise RuntimeError(
                "Recommendation count exceeds K."
            )

        if len(recommendations) != len(
            set(recommendations)
        ):
            raise RuntimeError(
                "Duplicate recommendations detected."
            )

        if set(recommendations) & set(profile):
            raise RuntimeError(
                "Previously rated training movies "
                "were recommended."
            )

        if not set(recommendations).issubset(
            self._eligible_movie_set
        ):
            raise RuntimeError(
                "Recommendations contain "
                "ineligible movie IDs."
            )

        return recommendations

    # ========================================================
    # 13. RELEVANT TEST MOVIES
    # ========================================================

    def _get_relevant_movies_by_user(self) -> dict:
        """Retrieve relevant held-out movies for each user."""

        return {
            user_id: get_relevant_movies(
                self.test_profiles[user_id],
                threshold=self.relevance_threshold,
            )
            for user_id in self.evaluation_user_ids
        }

    # ========================================================
    # 14. RANKING MODEL EVALUATION
    # ========================================================

    def evaluate_ranking(
        self,
        model_name: str,
        progress_every: int = 0,
    ) -> dict:
        """Evaluate a recommendation model using ranking metrics."""

        if model_name not in RANKING_MODELS:
            raise ValueError(
                f"Unknown ranking model: {model_name}"
            )

        if (
            type(progress_every) is not int
            or progress_every < 0
        ):
            raise ValueError(
                "Progress interval must be "
                "a nonnegative integer."
            )

        started_at = time.perf_counter()

        relevant_movies_by_user = (
            self._get_relevant_movies_by_user()
        )

        recommendations_by_user = {}

        total_users = len(
            self.evaluation_user_ids
        )

        for index, user_id in enumerate(
            self.evaluation_user_ids,
            start=1,
        ):

            # Skip users without relevant held-out movies.
            if relevant_movies_by_user[user_id]:

                recommendations_by_user[user_id] = (
                    self._get_recommendations(
                        model_name,
                        user_id,
                    )
                )

            if progress_every and (
                index % progress_every == 0
                or index == total_users
            ):

                print(
                    f"[{model_name}] "
                    f"{index}/{total_users} users processed"
                )

        metrics = aggregate_ranking_metrics(
            recommendations_by_user,
            relevant_movies_by_user,
            k=self.k,
        )

        metrics["model"] = model_name

        metrics["catalog_coverage"] = (
            catalog_coverage(
                recommendations_by_user,
                self.catalog_movie_ids,
            )
        )

        metrics["eligible_catalog_coverage"] = (
            catalog_coverage(
                recommendations_by_user,
                self.eligible_movie_ids,
            )
        )

        unique_movies = {
            movie_id
            for recommendations
            in recommendations_by_user.values()
            for movie_id in recommendations
        }

        metrics["unique_recommended_movies"] = len(
            unique_movies
        )

        metrics["execution_seconds"] = round(
            time.perf_counter() - started_at,
            4,
        )

        return metrics

    # ========================================================
    # 15. RATING PREDICTION BASELINES
    # ========================================================

    def _predict_global_mean(
        self,
        profile: dict[int, float],
        movie_ids: list[int],
    ) -> dict[int, float]:
        """Predict ratings using the training global mean."""

        global_mean = (
            self.collaborative_model.global_average
        )

        if global_mean is None:
            return {}

        return {
            movie_id: float(global_mean)
            for movie_id in movie_ids
        }

    def _predict_user_mean(
        self,
        profile: dict[int, float],
        movie_ids: list[int],
    ) -> dict[int, float]:
        """Predict ratings using the user's training mean."""

        if not profile:

            return self._predict_global_mean(
                profile,
                movie_ids,
            )

        user_mean = float(
            np.mean(list(profile.values()))
        )

        return {
            movie_id: user_mean
            for movie_id in movie_ids
        }

    # ========================================================
    # 16. COLLABORATIVE RATING PREDICTIONS
    # ========================================================

    def _predict_collaborative(
        self,
        user_id: int,
        profile: dict[int, float],
        movie_ids: list[int],
    ) -> dict[int, float]:
        """Predict held-out ratings using historical neighbors."""

        positions, values = (
            self.collaborative_model._prepare_profile(
                profile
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
                exclude_user_id=user_id,
            )
        )

        if result is None:
            return {}

        predictions, support_counts, _ = result

        output = {}

        for movie_id in movie_ids:

            if movie_id not in (
                self.collaborative_model.movie_index
            ):
                continue

            position = (
                self.collaborative_model.movie_index[
                    movie_id
                ]
            )

            prediction = predictions[position]

            if not np.isfinite(prediction):
                continue

            if (
                support_counts[position]
                < self.min_support
            ):
                continue

            output[movie_id] = float(
                prediction
            )

        return output

    # ========================================================
    # 17. RATING PREDICTION DISPATCH
    # ========================================================

    def _get_predictions(
        self,
        model_name: str,
        user_id: int,
        movie_ids: list[int],
    ) -> dict[int, float]:
        """Generate predictions without accessing test ratings."""

        profile = self.train_profiles[user_id]

        if model_name == "global_mean":

            return self._predict_global_mean(
                profile,
                movie_ids,
            )

        if model_name == "user_mean":

            return self._predict_user_mean(
                profile,
                movie_ids,
            )

        if model_name == "collaborative":

            return self._predict_collaborative(
                user_id,
                profile,
                movie_ids,
            )

        raise ValueError(
            f"Unknown prediction model: {model_name}"
        )

    # ========================================================
    # 18. RATING PREDICTION EVALUATION
    # ========================================================

    def evaluate_predictions(
        self,
        model_name: str,
        progress_every: int = 0,
    ) -> dict:
        """Evaluate rating prediction accuracy and coverage."""

        if model_name not in PREDICTION_MODELS:
            raise ValueError(
                f"Unknown prediction model: {model_name}"
            )

        if (
            type(progress_every) is not int
            or progress_every < 0
        ):
            raise ValueError(
                "Progress interval must be "
                "a nonnegative integer."
            )

        started_at = time.perf_counter()

        actual_values = []
        predicted_values = []

        requested_count = 0

        # Store baseline predictions for the exact same
        # interactions supported by the evaluated model.
        matched_global_predictions = []
        matched_user_predictions = []

        total_users = len(
            self.evaluation_user_ids
        )

        for index, user_id in enumerate(
            self.evaluation_user_ids,
            start=1,
        ):

            test_profile = (
                self.test_profiles[user_id]
            )

            movie_ids = list(
                test_profile
            )

            requested_count += len(movie_ids)

            predictions = self._get_predictions(
                model_name,
                user_id,
                movie_ids,
            )

            global_predictions = (
                self._predict_global_mean(
                    self.train_profiles[user_id],
                    movie_ids,
                )
            )

            user_predictions = (
                self._predict_user_mean(
                    self.train_profiles[user_id],
                    movie_ids,
                )
            )

            if not set(predictions).issubset(
                test_profile
            ):
                raise RuntimeError(
                    "Unexpected movie IDs in predictions."
                )

            for movie_id in movie_ids:

                if movie_id not in predictions:
                    continue

                actual_values.append(
                    test_profile[movie_id]
                )

                predicted_values.append(
                    predictions[movie_id]
                )

                matched_global_predictions.append(
                    global_predictions[movie_id]
                )

                matched_user_predictions.append(
                    user_predictions[movie_id]
                )

            if progress_every and (
                index % progress_every == 0
                or index == total_users
            ):

                print(
                    f"[{model_name}] "
                    f"{index}/{total_users} users processed"
                )

        metrics = calculate_prediction_metrics(
            actual_values,
            predicted_values,
            requested_count=requested_count,
        )

        metrics["model"] = model_name

        metrics["evaluated_users"] = (
            total_users
        )

        # Compare models on exactly the same predicted records.
        metrics["matched_global_mean"] = (
            calculate_prediction_metrics(
                actual_values,
                matched_global_predictions,
            )
        )

        metrics["matched_user_mean"] = (
            calculate_prediction_metrics(
                actual_values,
                matched_user_predictions,
            )
        )

        metrics["execution_seconds"] = round(
            time.perf_counter() - started_at,
            4,
        )

        return metrics

    # ========================================================
    # 19. COMPLETE RANKING EXPERIMENT
    # ========================================================

    def evaluate_all_rankings(
        self,
        progress_every: int = 0,
    ) -> dict:
        """Compare all supported ranking strategies."""

        return {
            model_name: self.evaluate_ranking(
                model_name,
                progress_every=progress_every,
            )
            for model_name in RANKING_MODELS
        }

    # ========================================================
    # 20. COMPLETE PREDICTION EXPERIMENT
    # ========================================================

    def evaluate_all_predictions(
        self,
        progress_every: int = 0,
    ) -> dict:
        """Compare rating prediction models and baselines."""

        return {
            model_name: self.evaluate_predictions(
                model_name,
                progress_every=progress_every,
            )
            for model_name in PREDICTION_MODELS
        }

    # ========================================================
    # 21. COMPLETE MODEL EVALUATION
    # ========================================================

    def evaluate_all(
        self,
        progress_every: int = 0,
    ) -> dict:
        """Run the complete offline model evaluation."""

        started_at = time.perf_counter()

        result = {
            "configuration": (
                self.get_evaluation_stats()
            ),

            "prediction_metrics": (
                self.evaluate_all_predictions(
                    progress_every=progress_every,
                )
            ),

            "ranking_metrics": (
                self.evaluate_all_rankings(
                    progress_every=progress_every,
                )
            ),
        }

        result["total_execution_seconds"] = round(
            time.perf_counter() - started_at,
            4,
        )

        return result
