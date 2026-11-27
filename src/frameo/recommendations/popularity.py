
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Popularity-based movie recommendations using weighted ratings."""

import math
from contextlib import closing
from pathlib import Path

from frameo.storage.repository import (
    MovieRepository,
    MOVIE_QUERY,
    MOVIE_GROUP_BY,
    format_movie,
)


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_PRIOR_WEIGHT = 50
DEFAULT_MIN_VOTES = 10
DEFAULT_LIMIT = 20


# ============================================================
# 02. WEIGHTED RATING
# ============================================================

def calculate_weighted_rating(
    average_rating: float,
    rating_count: int,
    global_average: float,
    prior_weight: int = DEFAULT_PRIOR_WEIGHT,
) -> float:
    """Calculate a Bayesian weighted movie rating."""

    if (
        not math.isfinite(average_rating)
        or not 0.5 <= average_rating <= 5.0
    ):
        raise ValueError(
            "Average rating must be between 0.5 and 5.0."
        )

    if (
        not math.isfinite(global_average)
        or not 0.5 <= global_average <= 5.0
    ):
        raise ValueError(
            "Global average must be between 0.5 and 5.0."
        )

    if type(rating_count) is not int or rating_count < 0:
        raise ValueError(
            "Rating count must be a nonnegative integer."
        )

    if type(prior_weight) is not int or prior_weight <= 0:
        raise ValueError(
            "Prior weight must be a positive integer."
        )

    total_weight = rating_count + prior_weight

    weighted_rating = (
        (rating_count / total_weight) * average_rating
        + (prior_weight / total_weight) * global_average
    )

    return weighted_rating


# ============================================================
# 03. POPULARITY RECOMMENDER
# ============================================================

class PopularityRecommender:
    """Recommend movies using popularity and rating confidence."""

    def __init__(
        self,
        database_path: str | Path,
        prior_weight: int = DEFAULT_PRIOR_WEIGHT,
    ):
        """Initialize the recommender."""

        if type(prior_weight) is not int or prior_weight <= 0:
            raise ValueError(
                "Prior weight must be a positive integer."
            )

        self.repository = MovieRepository(database_path)
        self.prior_weight = prior_weight

    # ========================================================
    # 04. GLOBAL RATING AVERAGE
    # ========================================================

    def get_global_average(self) -> float | None:
        """Retrieve the unrounded global average rating."""

        with closing(self.repository._connect()) as connection:

            result = connection.execute(
                "SELECT AVG(rating) FROM ratings"
            ).fetchone()[0]

        return result

    # ========================================================
    # 05. MOVIE RECOMMENDATIONS
    # ========================================================

    def recommend(
        self,
        limit: int = DEFAULT_LIMIT,
        min_votes: int = DEFAULT_MIN_VOTES,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Return movies ranked by Bayesian weighted ratings."""

        self.repository._validate_pagination(limit, offset)

        if type(min_votes) is not int or min_votes < 0:
            raise ValueError(
                "Minimum votes must be a nonnegative integer."
            )

        parameters = []

        query = MOVIE_QUERY.replace(
            "ROUND(AVG(r.rating), 2) AS average_rating",
            "AVG(r.rating) AS average_rating"
        )

        # Apply optional genre filtering
        if genre and genre.strip():

            query += """
                WHERE EXISTS (
                    SELECT 1
                    FROM movie_genres AS mg
                    JOIN genres AS g
                        ON mg.genre_id = g.genre_id
                    WHERE mg.movie_id = m.movie_id
                        AND g.name = ? COLLATE NOCASE
                )
            """

            parameters.append(genre.strip())

        query += MOVIE_GROUP_BY

        # Exclude unrated movies and enforce minimum votes
        query += """
            HAVING COUNT(r.rating) >= ?
        """

        parameters.append(max(1, min_votes))

        # Retrieve catalog statistics and candidate movies
        with closing(self.repository._connect()) as connection:

            global_average = connection.execute(
                "SELECT AVG(rating) FROM ratings"
            ).fetchone()[0]

            if global_average is None:
                return []

            rows = connection.execute(
                query,
                parameters
            ).fetchall()

        recommendations = []

        # Calculate weighted scores
        for row in rows:

            movie = format_movie(row)

            weighted_rating = calculate_weighted_rating(
                average_rating=movie["average_rating"],
                rating_count=movie["rating_count"],
                global_average=global_average,
                prior_weight=self.prior_weight,
            )

            movie["weighted_rating"] = weighted_rating
            movie["recommendation_type"] = "popularity"

            recommendations.append(movie)

        # Rank movies using unrounded scores
        recommendations.sort(
            key=lambda movie: (
                -movie["weighted_rating"],
                -movie["rating_count"],
                movie["movie_id"],
            )
        )

        # Apply pagination after ranking
        results = recommendations[offset:offset + limit]

        # Round scores only for presentation
        for movie in results:

            movie["average_rating"] = round(
                movie["average_rating"], 2
            )

            movie["weighted_rating"] = round(
                movie["weighted_rating"], 4
            )

        return results
