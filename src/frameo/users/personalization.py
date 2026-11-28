
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Personalized movie recommendations for authenticated users."""

from threading import RLock

from frameo.recommendations.hybrid import HybridRecommender
from frameo.recommendations.popularity import PopularityRecommender

from frameo.users.service import UserService
from frameo.users.schemas import UserPreferences
from frameo.users.exceptions import UserValidationError


# 01. CONFIGURATION

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_OFFSET = 100_000

CANDIDATE_PAGE_SIZE = 100


# 02. PERSONALIZATION SERVICE

class PersonalizationService:
    """Connect persistent user profiles with recommendation models."""

    def __init__(
        self,
        user_service: UserService,
        hybrid_recommender: HybridRecommender | None = None,
        popularity_recommender: PopularityRecommender | None = None,
    ):
        self.user_service = user_service
        self.movie_repository = user_service.movie_repository

        self.database_path = self.movie_repository.database_path

        self._hybrid_recommender = hybrid_recommender
        self._popularity_recommender = popularity_recommender

        self._lock = RLock()

    # 03. LAZY MODEL INITIALIZATION

    def get_hybrid_recommender(self) -> HybridRecommender:
        """Initialize or reuse the hybrid recommendation model."""

        with self._lock:
            if self._hybrid_recommender is None:
                self._hybrid_recommender = HybridRecommender(
                    database_path=self.database_path,
                )

            return self._hybrid_recommender

    def get_popularity_recommender(self) -> PopularityRecommender:
        """Initialize or reuse the popularity recommendation model."""

        with self._lock:
            if self._popularity_recommender is None:
                self._popularity_recommender = PopularityRecommender(
                    database_path=self.database_path,
                )

            return self._popularity_recommender

    # 04. PARAMETER VALIDATION

    @staticmethod
    def _validate_parameters(
        limit: int,
        offset: int,
        min_votes: int,
        min_support: int,
    ) -> None:
        """Validate recommendation request parameters."""

        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
            raise UserValidationError("Invalid recommendation limit.")

        if type(offset) is not int or not 0 <= offset <= MAX_OFFSET:
            raise UserValidationError("Invalid recommendation offset.")

        if type(min_votes) is not int or not 0 <= min_votes <= 2**63 - 1:
            raise UserValidationError("Invalid minimum vote count.")

        if type(min_support) is not int or not 1 <= min_support <= 2**63 - 1:
            raise UserValidationError("Invalid minimum neighbor support.")

    # 05. PREFERENCE MATCHING

    @staticmethod
    def _matches_preferences(
        movie: dict,
        preferences: UserPreferences,
    ) -> bool:
        """Determine whether a movie satisfies user preferences."""

        movie_genres = {
            genre.casefold()
            for genre in movie.get("genres", [])
        }

        favorite_genres = {
            genre.casefold()
            for genre in preferences.favorite_genres
        }

        excluded_genres = {
            genre.casefold()
            for genre in preferences.excluded_genres
        }

        if excluded_genres & movie_genres:
            return False

        if favorite_genres and not favorite_genres & movie_genres:
            return False

        year = movie.get("release_year")

        if preferences.year_from is not None:
            if year is None or year < preferences.year_from:
                return False

        if preferences.year_to is not None:
            if year is None or year > preferences.year_to:
                return False

        if preferences.min_rating is not None:
            average_rating = movie.get("average_rating")

            if (
                average_rating is None
                or average_rating < preferences.min_rating
            ):
                return False

        return True

    @staticmethod
    def _get_matching_genres(
        movie: dict,
        preferences: UserPreferences,
    ) -> list[str]:
        """Return the preferred genres present in a movie."""

        preferred = {
            genre.casefold()
            for genre in preferences.favorite_genres
        }

        return [
            genre
            for genre in movie.get("genres", [])
            if genre.casefold() in preferred
        ]

    # 06. PERSONAL RATING PROFILE

    def _build_rating_profile(
        self,
        user_id: int,
    ) -> dict[int, float]:
        """Build a rating profile using valid catalog references."""

        ratings = self.user_service.repository.get_ratings(user_id)

        return {
            rating.movie_id: rating.rating
            for rating in ratings
            if self.movie_repository.get_movie_by_id(
                rating.movie_id
            ) is not None
        }

    # 07. CANDIDATE GENERATION

    def _generate_candidates(
        self,
        ratings: dict[int, float],
        limit: int,
        offset: int,
        min_votes: int,
        min_support: int,
    ) -> list[dict]:
        """Generate candidates using the appropriate model."""

        if ratings:
            recommender = self.get_hybrid_recommender()

            return recommender.recommend_from_ratings(
                ratings=ratings,
                limit=limit,
                offset=offset,
                min_votes=min_votes,
                min_support=min_support,
            )

        recommender = self.get_popularity_recommender()

        return recommender.recommend(
            limit=limit,
            offset=offset,
            min_votes=min_votes,
        )

    # 08. PERSONALIZED RECOMMENDATIONS

    def recommend(
        self,
        token: str,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
        min_votes: int = 10,
        min_support: int = 2,
    ) -> dict:
        """Generate recommendations for an authenticated user."""

        self._validate_parameters(
            limit,
            offset,
            min_votes,
            min_support,
        )

        user = self.user_service.authenticate(token)

        preferences = self.user_service.repository.get_preferences(
            user.user_id
        )

        ratings = self._build_rating_profile(user.user_id)

        if ratings:
            strategy = "hybrid"
        elif preferences.has_preferences:
            strategy = "preference_based"
        else:
            strategy = "cold_start"

        matches = []
        candidate_offset = 0
        matched_count = 0
        seen_movie_ids = set()

        required_count = limit + 1

        while len(matches) < required_count:
            candidates = self._generate_candidates(
                ratings=ratings,
                limit=CANDIDATE_PAGE_SIZE,
                offset=candidate_offset,
                min_votes=min_votes,
                min_support=min_support,
            )

            if not candidates:
                break

            for movie in candidates:
                movie_id = movie["movie_id"]

                if movie_id in seen_movie_ids:
                    continue

                seen_movie_ids.add(movie_id)

                if movie_id in ratings:
                    continue

                if not self._matches_preferences(
                    movie,
                    preferences,
                ):
                    continue

                matched_count += 1

                if matched_count <= offset:
                    continue

                result = dict(movie)

                result["personalization_strategy"] = strategy

                result["matching_preferred_genres"] = (
                    self._get_matching_genres(
                        movie,
                        preferences,
                    )
                )

                matches.append(result)

                if len(matches) >= required_count:
                    break

            if len(candidates) < CANDIDATE_PAGE_SIZE:
                break

            candidate_offset += len(candidates)

        has_more = len(matches) > limit
        items = matches[:limit]

        return {
            "user_id": user.user_id,
            "strategy": strategy,
            "personal_rating_count": len(ratings),
            "preferences_applied": preferences.has_preferences,
            "items": items,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "returned_count": len(items),
                "has_more": has_more,
            },
        }
