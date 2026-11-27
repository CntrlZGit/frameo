
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Content-based movie recommendations using cosine similarity."""

import math
from collections import Counter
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

DEFAULT_GENRE_WEIGHT = 5.0
DEFAULT_TAG_WEIGHT = 0.5
DEFAULT_LIMIT = 20
DEFAULT_MIN_SIMILARITY = 0.1

# ============================================================
# 02. COSINE SIMILARITY
# ============================================================

def cosine_similarity(
    vector_a: np.ndarray,
    vector_b: np.ndarray,
) -> float:
    """Calculate cosine similarity between two vectors."""

    vector_a = np.asarray(vector_a, dtype=np.float64)
    vector_b = np.asarray(vector_b, dtype=np.float64)

    if vector_a.ndim != 1 or vector_b.ndim != 1:
        raise ValueError(
            "Vectors must be one-dimensional."
        )

    if vector_a.shape != vector_b.shape:
        raise ValueError(
            "Vectors must have the same shape."
        )

    if (
        not np.isfinite(vector_a).all()
        or not np.isfinite(vector_b).all()
    ):
        raise ValueError(
            "Vectors must contain finite values."
        )

    norm_a = np.linalg.norm(vector_a)
    norm_b = np.linalg.norm(vector_b)

    if norm_a == 0 or norm_b == 0:
        return 0.0

    similarity = np.dot(
        vector_a / norm_a,
        vector_b / norm_b
    )

    return float(
        np.clip(similarity, -1.0, 1.0)
    )


# ============================================================
# 03. CONTENT-BASED RECOMMENDER
# ============================================================

class ContentBasedRecommender:
    """Recommend movies using genre and tag similarity."""

    def __init__(
        self,
        database_path: str | Path,
        genre_weight: float = DEFAULT_GENRE_WEIGHT,
        tag_weight: float = DEFAULT_TAG_WEIGHT,
    ):
        """Initialize the content-based recommendation model."""

        if (
            not math.isfinite(genre_weight)
            or genre_weight < 0
        ):
            raise ValueError(
                "Genre weight must be finite and nonnegative."
            )

        if (
            not math.isfinite(tag_weight)
            or tag_weight < 0
        ):
            raise ValueError(
                "Tag weight must be finite and nonnegative."
            )

        if genre_weight == 0 and tag_weight == 0:
            raise ValueError(
                "At least one feature weight must be positive."
            )

        self.repository = MovieRepository(database_path)

        self.genre_weight = genre_weight
        self.tag_weight = tag_weight

        self.movies = {}
        self.movie_ids = []
        self.movie_index = {}

        self.feature_names = []

        self.feature_matrix = np.empty(
            (0, 0),
            dtype=np.float32
        )

        self.fit()

    # ========================================================
    # 04. FEATURE EXTRACTION
    # ========================================================

    def _load_catalog(self) -> tuple[list[dict], list]:
        """Retrieve movie metadata and aggregated tags."""

        query = (
            MOVIE_QUERY
            + MOVIE_GROUP_BY
            + " ORDER BY m.movie_id ASC"
        )

        with closing(self.repository._connect()) as connection:

            movie_rows = connection.execute(
                query
            ).fetchall()

            tag_rows = connection.execute(
                """
                SELECT
                    movie_id,
                    tag,
                    COUNT(*) AS frequency
                FROM tags
                GROUP BY movie_id, tag
                ORDER BY movie_id, tag
                """
            ).fetchall()

        movies = [
            format_movie(row)
            for row in movie_rows
        ]

        return movies, tag_rows

    # ========================================================
    # 05. MODEL TRAINING
    # ========================================================

    def fit(self):
        """Build and normalize the movie feature matrix."""

        movies, tag_rows = self._load_catalog()

        self.movies = {
            movie["movie_id"]: movie
            for movie in movies
        }

        self.movie_ids = [
            movie["movie_id"]
            for movie in movies
        ]

        self.movie_index = {
            movie_id: index
            for index, movie_id in enumerate(self.movie_ids)
        }

        # Extract the genre vocabulary
        genres = sorted({
            genre
            for movie in movies
            for genre in movie["genres"]
        })

        # Extract the tag vocabulary
        tags = sorted({
            row["tag"]
            for row in tag_rows
        })

        # Keep genre and tag features in separate namespaces
        genre_features = [
            f"genre:{genre}"
            for genre in genres
        ] if self.genre_weight > 0 else []

        tag_features = [
            f"tag:{tag}"
            for tag in tags
        ] if self.tag_weight > 0 else []

        self.feature_names = (
            genre_features + tag_features
        )

        feature_index = {
            feature: index
            for index, feature in enumerate(
                self.feature_names
            )
        }

        matrix = np.zeros(
            (
                len(self.movie_ids),
                len(self.feature_names)
            ),
            dtype=np.float32
        )

        # Encode genres as binary features
        if self.genre_weight > 0:

            for movie in movies:

                row_index = self.movie_index[
                    movie["movie_id"]
                ]

                for genre in movie["genres"]:

                    column_index = feature_index[
                        f"genre:{genre}"
                    ]

                    matrix[
                        row_index, column_index
                    ] = self.genre_weight

        # Encode tags using TF-IDF weighting
        if self.tag_weight > 0:

            document_frequency = Counter(
                row["tag"]
                for row in tag_rows
            )

            total_movies = len(self.movie_ids)

            for row in tag_rows:

                row_index = self.movie_index[
                    row["movie_id"]
                ]

                column_index = feature_index[
                    f'tag:{row["tag"]}'
                ]

                term_frequency = (
                    1.0 + math.log(row["frequency"])
                )

                inverse_document_frequency = (
                    math.log(
                        (1.0 + total_movies)
                        / (
                            1.0
                            + document_frequency[row["tag"]]
                        )
                    )
                    + 1.0
                )

                matrix[row_index, column_index] = (
                    self.tag_weight
                    * term_frequency
                    * inverse_document_frequency
                )

        # Normalize each movie vector
        norms = np.linalg.norm(
            matrix,
            axis=1,
            keepdims=True
        )

        np.divide(
            matrix,
            norms,
            out=matrix,
            where=norms > 0
        )

        self.feature_matrix = matrix

        return self

    # ========================================================
    # 06. MODEL STATISTICS
    # ========================================================

    def get_model_stats(self) -> dict:
        """Return information about the fitted model."""

        return {
            "total_movies": len(self.movie_ids),

            "total_features": len(self.feature_names),

            "genre_features": sum(
                name.startswith("genre:")
                for name in self.feature_names
            ),

            "tag_features": sum(
                name.startswith("tag:")
                for name in self.feature_names
            ),

            "movies_with_features": int(
                np.count_nonzero(
                    np.any(
                        self.feature_matrix != 0,
                        axis=1
                    )
                )
            ),

            "matrix_shape": self.feature_matrix.shape,

            "memory_mb": round(
                self.feature_matrix.nbytes / (1024 ** 2),
                2
            ),

            "genre_weight": self.genre_weight,
            "tag_weight": self.tag_weight,
        }

    # ========================================================
    # 07. MOVIE SIMILARITY
    # ========================================================

    def get_similarity(
        self,
        movie_id_a: int,
        movie_id_b: int,
    ) -> float | None:
        """Calculate content similarity between two movies."""

        if (
            movie_id_a not in self.movie_index
            or movie_id_b not in self.movie_index
        ):
            return None

        index_a = self.movie_index[movie_id_a]
        index_b = self.movie_index[movie_id_b]

        vector_a = self.feature_matrix[index_a]
        vector_b = self.feature_matrix[index_b]

        similarity = cosine_similarity(
            vector_a,
            vector_b
        )

        return round(similarity, 4)

    # ========================================================
    # 08. SIMILAR MOVIE RECOMMENDATIONS
    # ========================================================

    def recommend(
        self,
        movie_id: int,
        limit: int = DEFAULT_LIMIT,
        min_similarity: float = DEFAULT_MIN_SIMILARITY,
        min_votes: int = 0,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Recommend movies similar to a selected movie."""

        self.repository._validate_pagination(
            limit,
            offset
        )

        if (
            not math.isfinite(min_similarity)
            or not 0.0 <= min_similarity <= 1.0
        ):
            raise ValueError(
                "Minimum similarity must be between 0 and 1."
            )

        if type(min_votes) is not int or min_votes < 0:
            raise ValueError(
                "Minimum votes must be a nonnegative integer."
            )

        if movie_id not in self.movie_index:
            return []

        source_index = self.movie_index[movie_id]

        source_vector = self.feature_matrix[
            source_index
        ]

        # Movies without features cannot produce matches
        if not np.any(source_vector):
            return []

        # Calculate similarity against the complete catalog
        scores = self.feature_matrix @ source_vector

        scores = np.clip(
            scores,
            0.0,
            1.0
        )

        source_movie = self.movies[movie_id]

        source_genres = set(
            source_movie["genres"]
        )

        recommendations = []

        # Filter candidate movies
        for index, score in enumerate(scores):

            candidate_id = self.movie_ids[index]

            # Exclude the original movie
            if candidate_id == movie_id:
                continue

            if score <= 0 or score < min_similarity:
                continue

            candidate = self.movies[candidate_id]

            if candidate["rating_count"] < min_votes:
                continue

            if genre and genre.strip():

                candidate_genres = {
                    name.casefold()
                    for name in candidate["genres"]
                }

                if genre.strip().casefold() not in candidate_genres:
                    continue

            movie = candidate.copy()

            movie["genres"] = list(
                candidate["genres"]
            )

            movie["similarity_score"] = float(score)

            movie["shared_genres"] = sorted(
                source_genres.intersection(
                    movie["genres"]
                )
            )

            movie["source_movie_id"] = movie_id

            movie["recommendation_type"] = (
                "content_based"
            )

            recommendations.append(movie)

        # Rank by similarity with deterministic tie-breaking
        recommendations.sort(
            key=lambda movie: (
                -movie["similarity_score"],
                -movie["rating_count"],
                -(
                    movie["average_rating"]
                    if movie["average_rating"] is not None
                    else 0.0
                ),
                movie["movie_id"],
            )
        )

        # Apply pagination
        results = recommendations[
            offset:offset + limit
        ]

        # Round similarity scores for presentation
        for movie in results:

            movie["similarity_score"] = round(
                movie["similarity_score"],
                4
            )

        return results
