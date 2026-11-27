
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""User-based collaborative filtering for movie recommendations."""

import math
from contextlib import closing
from pathlib import Path

import numpy as np

from frameo.storage.repository import (
    MovieRepository,
    MOVIE_QUERY,
    MOVIE_GROUP_BY,
    format_movie,
)


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_LIMIT = 20
DEFAULT_NEIGHBORS = 30
DEFAULT_MIN_COMMON = 3
DEFAULT_SHRINKAGE = 10.0
DEFAULT_MIN_SUPPORT = 2
DEFAULT_PREDICTION_SHRINKAGE = 2.0


# ============================================================
# 02. COLLABORATIVE RECOMMENDER
# ============================================================

class CollaborativeRecommender:
    """Recommend movies using historical user rating patterns."""

    def __init__(
        self,
        database_path: str | Path,
        n_neighbors: int = DEFAULT_NEIGHBORS,
        min_common: int = DEFAULT_MIN_COMMON,
        shrinkage: float = DEFAULT_SHRINKAGE,
        prediction_shrinkage: float = DEFAULT_PREDICTION_SHRINKAGE,
    ):
        """Initialize and fit the collaborative filtering model."""

        if type(n_neighbors) is not int or n_neighbors <= 0:
            raise ValueError(
                "Number of neighbors must be a positive integer."
            )

        if type(min_common) is not int or min_common < 2:
            raise ValueError(
                "Minimum common ratings must be at least 2."
            )

        if not math.isfinite(shrinkage) or shrinkage < 0:
            raise ValueError(
                "Shrinkage must be finite and nonnegative."
            )

        if (
            not math.isfinite(prediction_shrinkage)
            or prediction_shrinkage < 0
        ):
            raise ValueError(
                "Prediction shrinkage must be finite and nonnegative."
            )

        self.repository = MovieRepository(database_path)

        self.n_neighbors = n_neighbors
        self.min_common = min_common
        self.shrinkage = shrinkage
        self.prediction_shrinkage = prediction_shrinkage

        self.movies = {}
        self.movie_ids = []
        self.user_ids = []

        self.movie_index = {}
        self.user_index = {}

        self.rating_matrix = np.empty(
            (0, 0),
            dtype=np.float32
        )

        self.centered_matrix = np.empty(
            (0, 0),
            dtype=np.float32
        )

        self.rated_mask = np.empty(
            (0, 0),
            dtype=bool
        )

        self.user_means = np.empty(
            0,
            dtype=np.float32
        )

        self.global_average = None

        self.fit()

    # ========================================================
    # 03. DATA EXTRACTION
    # ========================================================

    def _load_data(self):
        """Retrieve movie metadata and historical ratings."""

        movie_query = (
            MOVIE_QUERY
            + MOVIE_GROUP_BY
            + " ORDER BY m.movie_id ASC"
        )

        with closing(self.repository._connect()) as connection:

            movie_rows = connection.execute(
                movie_query
            ).fetchall()

            rating_rows = connection.execute(
                """
                SELECT user_id, movie_id, rating
                FROM ratings
                ORDER BY user_id, movie_id
                """
            ).fetchall()

        movies = [
            format_movie(row)
            for row in movie_rows
        ]

        return movies, rating_rows

    # ========================================================
    # 04. MODEL TRAINING
    # ========================================================

    def fit(self):
        """Build the user-item rating and centered matrices."""

        movies, rating_rows = self._load_data()

        self.movies = {
            movie["movie_id"]: movie
            for movie in movies
        }

        self.movie_ids = [
            movie["movie_id"]
            for movie in movies
        ]

        self.user_ids = sorted({
            row["user_id"]
            for row in rating_rows
        })

        self.movie_index = {
            movie_id: index
            for index, movie_id in enumerate(self.movie_ids)
        }

        self.user_index = {
            user_id: index
            for index, user_id in enumerate(self.user_ids)
        }

        # Build the user-item rating matrix
        matrix = np.zeros(
            (
                len(self.user_ids),
                len(self.movie_ids)
            ),
            dtype=np.float32
        )

        for row in rating_rows:

            user_position = self.user_index[
                row["user_id"]
            ]

            movie_position = self.movie_index[
                row["movie_id"]
            ]

            matrix[
                user_position,
                movie_position
            ] = row["rating"]

        self.rating_matrix = matrix

        # Zero represents an unobserved rating
        self.rated_mask = matrix > 0

        rating_counts = self.rated_mask.sum(axis=1)

        rating_sums = matrix.sum(
            axis=1,
            dtype=np.float64
        )

        # Calculate each user's average rating
        self.user_means = np.divide(
            rating_sums,
            rating_counts,
            out=np.zeros(
                len(self.user_ids),
                dtype=np.float64
            ),
            where=rating_counts > 0
        ).astype(np.float32)

        # Center observed ratings around each user's mean
        self.centered_matrix = np.where(
            self.rated_mask,
            matrix - self.user_means[:, None],
            0.0
        ).astype(np.float32)

        total_ratings = int(
            self.rated_mask.sum()
        )

        self.global_average = (
            float(rating_sums.sum() / total_ratings)
            if total_ratings > 0
            else None
        )

        return self

    # ========================================================
    # 05. MODEL STATISTICS
    # ========================================================

    def get_model_stats(self) -> dict:
        """Return information about the collaborative model."""

        total_ratings = int(
            self.rated_mask.sum()
        )

        total_cells = self.rating_matrix.size

        density = (
            total_ratings / total_cells
            if total_cells > 0
            else 0.0
        )

        memory_bytes = (
            self.rating_matrix.nbytes
            + self.centered_matrix.nbytes
            + self.rated_mask.nbytes
            + self.user_means.nbytes
        )

        return {
            "total_users": len(self.user_ids),

            "total_movies": len(self.movie_ids),

            "total_ratings": total_ratings,

            "matrix_shape": self.rating_matrix.shape,

            "density_percent": round(
                density * 100, 4
            ),

            "sparsity_percent": round(
                (1.0 - density) * 100, 4
            ) if total_cells > 0 else 0.0,

            "global_average": (
                round(self.global_average, 4)
                if self.global_average is not None
                else None
            ),

            "memory_mb": round(
                memory_bytes / (1024 ** 2), 2
            ),

            "n_neighbors": self.n_neighbors,

            "min_common": self.min_common,

            "shrinkage": self.shrinkage,

            "prediction_shrinkage": self.prediction_shrinkage,
        }

    # ========================================================
    # 06. USER PROFILE EXTRACTION
    # ========================================================

    def get_user_ratings(
        self,
        user_id: int
    ) -> dict[int, float]:
        """Return historical ratings for a MovieLens user."""

        if user_id not in self.user_index:
            return {}

        index = self.user_index[user_id]

        rated_positions = np.flatnonzero(
            self.rated_mask[index]
        )

        return {
            self.movie_ids[position]: float(
                self.rating_matrix[index, position]
            )
            for position in rated_positions
        }

    def _prepare_profile(
        self,
        ratings: dict[int, float],
    ):
        """Validate and encode a user rating profile."""

        if not isinstance(ratings, dict):
            raise ValueError(
                "Ratings must be provided as a dictionary."
            )

        positions = []
        values = []

        for movie_id, rating in ratings.items():

            if type(movie_id) is not int or movie_id <= 0:
                raise ValueError(
                    "Movie IDs must be positive integers."
                )

            if movie_id not in self.movie_index:
                raise ValueError(
                    f"Unknown movie ID: {movie_id}"
                )

            if (
                isinstance(rating, bool)
                or not isinstance(rating, (int, float))
                or not math.isfinite(rating)
                or not 0.5 <= rating <= 5.0
                or rating * 2 != round(rating * 2)
            ):
                raise ValueError(
                    "Ratings must be between 0.5 and 5.0 "
                    "in increments of 0.5."
                )

            positions.append(
                self.movie_index[movie_id]
            )

            values.append(float(rating))

        return (
            np.asarray(positions, dtype=np.int64),
            np.asarray(values, dtype=np.float64),
        )

    # ========================================================
    # 07. USER SIMILARITY
    # ========================================================

    def _calculate_similarities(
        self,
        positions: np.ndarray,
        values: np.ndarray,
        exclude_user_id: int | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Calculate adjusted cosine similarities."""

        total_users = len(self.user_ids)

        if len(positions) < self.min_common:

            return (
                np.zeros(total_users, dtype=np.float64),
                np.zeros(total_users, dtype=np.int64),
            )

        # Center the target profile
        centered_profile = (
            values - values.mean()
        )

        # Select only movies rated by the target profile
        overlap_mask = self.rated_mask[
            :, positions
        ]

        historical_values = self.centered_matrix[
            :, positions
        ].astype(np.float64)

        common_counts = overlap_mask.sum(axis=1)

        # Restrict comparisons to co-rated movies
        target_values = (
            overlap_mask
            * centered_profile[None, :]
        )

        numerators = np.sum(
            historical_values * target_values,
            axis=1
        )

        historical_norms = np.linalg.norm(
            historical_values,
            axis=1
        )

        target_norms = np.linalg.norm(
            target_values,
            axis=1
        )

        denominators = (
            historical_norms * target_norms
        )

        similarities = np.divide(
            numerators,
            denominators,
            out=np.zeros(
                total_users,
                dtype=np.float64
            ),
            where=denominators > 0
        )

        similarities = np.clip(
            similarities,
            -1.0,
            1.0
        )

        # Reduce confidence when few ratings overlap
        confidence = np.divide(
            common_counts,
            common_counts + self.shrinkage,
            out=np.zeros(
                total_users,
                dtype=np.float64
            ),
            where=(
                common_counts + self.shrinkage
            ) > 0
        )

        similarities *= confidence

        # Ignore users with insufficient shared ratings
        similarities[
            common_counts < self.min_common
        ] = 0.0

        # Use only positively correlated neighbors
        similarities[
            similarities <= 0
        ] = 0.0

        # Exclude the historical target user
        if exclude_user_id in self.user_index:

            similarities[
                self.user_index[exclude_user_id]
            ] = 0.0

        return similarities, common_counts

    # ========================================================
    # 08. NEIGHBOR SELECTION
    # ========================================================

    def _select_neighbors(
        self,
        similarities: np.ndarray,
    ) -> list[int]:
        """Select the most similar historical users."""

        candidates = np.flatnonzero(
            similarities > 0
        ).tolist()

        candidates.sort(
            key=lambda index: (
                -float(similarities[index]),
                self.user_ids[index],
            )
        )

        return candidates[:self.n_neighbors]

    def get_similar_users(
        self,
        user_id: int,
        limit: int = 10,
    ) -> list[dict]:
        """Retrieve similar historical MovieLens users."""

        self.repository._validate_pagination(
            limit, 0
        )

        ratings = self.get_user_ratings(
            user_id
        )

        if not ratings:
            return []

        positions, values = self._prepare_profile(
            ratings
        )

        similarities, common_counts = (
            self._calculate_similarities(
                positions,
                values,
                exclude_user_id=user_id
            )
        )

        neighbors = self._select_neighbors(
            similarities
        )

        return [
            {
                "user_id": self.user_ids[index],

                "similarity_score": round(
                    float(similarities[index]), 4
                ),

                "common_ratings": int(
                    common_counts[index]
                ),
            }
            for index in neighbors[:limit]
        ]

    # ========================================================
    # 09. RATING PREDICTION
    # ========================================================

    def _predict_ratings(
        self,
        positions: np.ndarray,
        values: np.ndarray,
        exclude_user_id: int | None = None,
    ):
        """Predict unseen movie ratings from similar users."""

        similarities, _ = (
            self._calculate_similarities(
                positions,
                values,
                exclude_user_id=exclude_user_id
            )
        )

        neighbors = self._select_neighbors(
            similarities
        )

        if not neighbors:
            return None

        # Retrieve the selected neighbor profiles
        weights = similarities[neighbors]

        neighbor_ratings = (
            self.centered_matrix[neighbors]
        )

        neighbor_mask = (
            self.rated_mask[neighbors]
        )

        # Weighted rating deviations
        numerators = (
            weights @ neighbor_ratings
        )

        denominators = (
            weights @ neighbor_mask
        )

        support_counts = neighbor_mask.sum(
            axis=0
        )

        # Regularize predictions to reduce extreme estimates
        deviations = np.divide(
            numerators,
            denominators + self.prediction_shrinkage,
            out=np.zeros(
                len(self.movie_ids),
                dtype=np.float64
            ),
            where=denominators > 0
        )

        # Adjust predictions to the target user's rating scale
        predictions = np.clip(
            values.mean() + deviations,
            0.5,
            5.0
        )

        # Exclude movies with no neighbor evidence
        predictions[
            denominators <= 0
        ] = np.nan

        # Exclude movies already rated by the target user
        predictions[positions] = np.nan

        return (
            predictions,
            support_counts,
            denominators,
        )

    # ========================================================
    # 10. RECOMMENDATION GENERATION
    # ========================================================

    def recommend_from_ratings(
        self,
        ratings: dict[int, float],
        limit: int = DEFAULT_LIMIT,
        min_support: int = DEFAULT_MIN_SUPPORT,
        min_votes: int = 0,
        genre: str | None = None,
        offset: int = 0,
        exclude_user_id: int | None = None,
    ) -> list[dict]:
        """Recommend movies using a supplied user rating profile."""

        self.repository._validate_pagination(
            limit, offset
        )

        if type(min_support) is not int or min_support <= 0:
            raise ValueError(
                "Minimum support must be a positive integer."
            )

        if type(min_votes) is not int or min_votes < 0:
            raise ValueError(
                "Minimum votes must be a nonnegative integer."
            )

        positions, values = self._prepare_profile(
            ratings
        )

        if len(positions) < self.min_common:
            return []

        result = self._predict_ratings(
            positions,
            values,
            exclude_user_id
        )

        if result is None:
            return []

        predictions, support_counts, confidence = result

        recommendations = []

        normalized_genre = (
            genre.strip().casefold()
            if genre and genre.strip()
            else None
        )

        for index, prediction in enumerate(predictions):

            if not np.isfinite(prediction):
                continue

            if support_counts[index] < min_support:
                continue

            movie_id = self.movie_ids[index]

            candidate = self.movies[movie_id]

            if candidate["rating_count"] < min_votes:
                continue

            if normalized_genre is not None:

                candidate_genres = {
                    name.casefold()
                    for name in candidate["genres"]
                }

                if normalized_genre not in candidate_genres:
                    continue

            movie = candidate.copy()

            movie["genres"] = list(
                candidate["genres"]
            )

            movie["predicted_rating"] = float(
                prediction
            )

            movie["neighbor_support"] = int(
                support_counts[index]
            )

            movie["confidence_score"] = float(
                confidence[index]
            )

            movie["recommendation_type"] = (
                "collaborative"
            )

            recommendations.append(movie)

        # Rank predictions with confidence-based tie-breaking
        recommendations.sort(
            key=lambda movie: (
                -movie["predicted_rating"],
                -movie["confidence_score"],
                -movie["neighbor_support"],
                -movie["rating_count"],
                movie["movie_id"],
            )
        )

        results = recommendations[
            offset:offset + limit
        ]

        # Round scores only for presentation
        for movie in results:

            movie["predicted_rating"] = round(
                movie["predicted_rating"], 4
            )

            movie["confidence_score"] = round(
                movie["confidence_score"], 4
            )

        return results

    # ========================================================
    # 11. HISTORICAL USER RECOMMENDATIONS
    # ========================================================

    def recommend(
        self,
        user_id: int,
        limit: int = DEFAULT_LIMIT,
        min_support: int = DEFAULT_MIN_SUPPORT,
        min_votes: int = 0,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Recommend unseen movies to a historical MovieLens user."""

        ratings = self.get_user_ratings(
            user_id
        )

        return self.recommend_from_ratings(
            ratings=ratings,
            limit=limit,
            min_support=min_support,
            min_votes=min_votes,
            genre=genre,
            offset=offset,
            exclude_user_id=user_id,
        )
