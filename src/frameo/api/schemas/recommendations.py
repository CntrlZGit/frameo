
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Pydantic schemas for movie recommendation requests and responses."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from frameo.api.schemas.common import (
    APIRequest,
    APIResponse,
    MovieRating,
    NonNegativeInteger,
    PaginationOffset,
    NormalizedScore,
    PageSize,
    PaginatedResponse,
    PositiveInteger,
)

from frameo.api.schemas.movies import (
    GenreName,
    MovieResponse,
)


# ============================================================
# 01. RECOMMENDATION TYPE DEFINITIONS
# ============================================================

RecommendationType = Literal[
    "popularity",
    "content_based",
    "collaborative",
    "hybrid",
]

SimilarityScore = Annotated[
    float,
    Field(
        strict=True,
        ge=-1.0,
        le=1.0,
        allow_inf_nan=False,
    ),
]

ConfidenceScore = Annotated[
    float,
    Field(
        strict=True,
        ge=0.0,
        allow_inf_nan=False,
    ),
]

MAX_PROFILE_RATINGS = 500


# ============================================================
# 02. BASE RECOMMENDATION PARAMETERS
# ============================================================

class RecommendationParams(APIRequest):
    """Validate common recommendation request parameters."""

    limit: PageSize = 20

    offset: PaginationOffset = 0

    min_votes: NonNegativeInteger = 10

    genre: GenreName | None = None


# ============================================================
# 03. POPULARITY RECOMMENDATION PARAMETERS
# ============================================================

class PopularityRecommendationParams(RecommendationParams):
    """Validate popularity-based recommendation parameters."""

    def to_recommender_kwargs(self) -> dict:
        """Return arguments compatible with PopularityRecommender."""

        return self.model_dump()


# ============================================================
# 04. CONTENT-BASED RECOMMENDATION PARAMETERS
# ============================================================

class ContentRecommendationParams(RecommendationParams):
    """Validate content-based recommendation parameters."""

    min_votes: NonNegativeInteger = 0

    min_similarity: NormalizedScore = Field(
        default=0.1,
        description="Minimum required cosine similarity.",
    )

    def to_recommender_kwargs(self) -> dict:
        """Return arguments compatible with ContentBasedRecommender."""

        return self.model_dump()


# ============================================================
# 05. COLLABORATIVE RECOMMENDATION PARAMETERS
# ============================================================

class CollaborativeRecommendationParams(RecommendationParams):
    """Validate collaborative filtering parameters."""

    min_votes: NonNegativeInteger = 0

    min_support: PositiveInteger = Field(
        default=2,
        description="Minimum number of supporting neighbors.",
    )

    def to_recommender_kwargs(self) -> dict:
        """Return arguments compatible with CollaborativeRecommender."""

        return self.model_dump()


# ============================================================
# 06. HYBRID RECOMMENDATION PARAMETERS
# ============================================================

class HybridRecommendationParams(CollaborativeRecommendationParams):
    """Validate hybrid recommendation parameters."""

    min_votes: NonNegativeInteger = 10


# ============================================================
# 07. PERSONAL MOVIE RATING
# ============================================================

class MovieRatingInput(APIRequest):
    """Represent an individual movie rating supplied by a user."""

    movie_id: PositiveInteger

    rating: MovieRating

    @model_validator(mode="after")
    def validate_rating_increment(self) -> Self:
        """Require valid half-star rating increments."""

        if not (self.rating * 2).is_integer():
            raise ValueError(
                "Movie ratings must use half-star increments."
            )

        return self


# ============================================================
# 08. PERSONAL RATING PROFILE
# ============================================================

class RatingProfile(APIRequest):
    """Represent a temporary collection of personal movie ratings."""

    ratings: list[MovieRatingInput] = Field(
        min_length=1,
        max_length=MAX_PROFILE_RATINGS,
        description="Movies rated by the current user.",
    )

    @model_validator(mode="after")
    def validate_unique_movies(self) -> Self:
        """Reject duplicate movie identifiers."""

        movie_ids = [
            item.movie_id
            for item in self.ratings
        ]

        if len(movie_ids) != len(set(movie_ids)):
            raise ValueError(
                "The rating profile contains duplicate movie identifiers."
            )

        return self

    def to_ratings_dict(self) -> dict[int, float]:
        """Convert the profile into a recommender-compatible dictionary."""

        return {
            item.movie_id: item.rating
            for item in self.ratings
        }


# ============================================================
# 09. PERSONALIZED COLLABORATIVE REQUEST
# ============================================================

class CollaborativeRecommendationRequest(
    CollaborativeRecommendationParams
):
    """Request collaborative recommendations from personal ratings."""

    profile: RatingProfile

    def to_recommender_kwargs(self) -> dict:
        """Return arguments for personalized collaborative filtering."""

        return {
            **self.model_dump(exclude={"profile"}),
            "ratings": self.profile.to_ratings_dict(),
        }


# ============================================================
# 10. PERSONALIZED HYBRID REQUEST
# ============================================================

class HybridRecommendationRequest(
    HybridRecommendationParams
):
    """Request hybrid recommendations from personal ratings."""

    profile: RatingProfile

    def to_recommender_kwargs(self) -> dict:
        """Return arguments for personalized hybrid recommendations."""

        return {
            **self.model_dump(exclude={"profile"}),
            "ratings": self.profile.to_ratings_dict(),
        }


# ============================================================
# 11. COLD-START RECOMMENDATION PARAMETERS
# ============================================================

class ColdStartRecommendationParams(
    RecommendationParams
):
    """Request recommendations without a personal rating profile."""

    def to_recommender_kwargs(self) -> dict:
        """Return common cold-start recommendation arguments."""

        return self.model_dump()


# ============================================================
# 12. BASE RECOMMENDATION RESPONSE
# ============================================================

class RecommendationResponse(MovieResponse):
    """Represent a movie returned by a recommendation engine."""

    recommendation_type: RecommendationType


# ============================================================
# 13. POPULARITY RECOMMENDATION RESPONSE
# ============================================================

class PopularityRecommendationResponse(
    RecommendationResponse
):
    """Represent a Bayesian popularity recommendation."""

    recommendation_type: Literal["popularity"]

    weighted_rating: MovieRating


# ============================================================
# 14. CONTENT-BASED RECOMMENDATION RESPONSE
# ============================================================

class ContentRecommendationResponse(
    RecommendationResponse
):
    """Represent a movie recommended through content similarity."""

    recommendation_type: Literal["content_based"]

    source_movie_id: PositiveInteger

    similarity_score: NormalizedScore

    shared_genres: list[GenreName] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_source_movie(self) -> Self:
        """Ensure a movie is not recommended as its own alternative."""

        if self.movie_id == self.source_movie_id:
            raise ValueError(
                "A content recommendation cannot match its source movie."
            )

        return self


# ============================================================
# 15. COLLABORATIVE RECOMMENDATION RESPONSE
# ============================================================

class CollaborativeRecommendationResponse(
    RecommendationResponse
):
    """Represent a prediction generated through collaborative filtering."""

    recommendation_type: Literal["collaborative"]

    predicted_rating: MovieRating

    neighbor_support: PositiveInteger

    confidence_score: ConfidenceScore


# ============================================================
# 16. HYBRID RECOMMENDATION WEIGHTS
# ============================================================

class HybridWeightsResponse(APIResponse):
    """Represent the active weights of the hybrid recommendation engine."""

    collaborative: NormalizedScore

    content: NormalizedScore

    popularity: NormalizedScore

    @model_validator(mode="after")
    def validate_weight_sum(self) -> Self:
        """Ensure normalized active weights approximately sum to one."""

        total = (
            self.collaborative
            + self.content
            + self.popularity
        )

        if abs(total - 1.0) > 0.0002:
            raise ValueError(
                "Active hybrid weights must sum to one."
            )

        return self


# ============================================================
# 17. HYBRID RECOMMENDATION RESPONSE
# ============================================================

class HybridRecommendationResponse(
    RecommendationResponse
):
    """Represent an explainable hybrid movie recommendation."""

    hybrid_score: NormalizedScore

    collaborative_score: NormalizedScore | None = None

    content_score: NormalizedScore | None = None

    popularity_score: NormalizedScore | None = None

    predicted_rating: MovieRating | None = None

    neighbor_support: NonNegativeInteger = 0

    confidence_score: ConfidenceScore = 0.0

    active_weights: HybridWeightsResponse

    recommendation_reason: str = Field(
        min_length=1
    )


# ============================================================
# 18. PAGINATED RECOMMENDATION RESPONSES
# ============================================================

class PopularityRecommendationListResponse(
    PaginatedResponse[PopularityRecommendationResponse]
):
    """Represent paginated popularity recommendations."""


class ContentRecommendationListResponse(
    PaginatedResponse[ContentRecommendationResponse]
):
    """Represent paginated content-based recommendations."""


class CollaborativeRecommendationListResponse(
    PaginatedResponse[CollaborativeRecommendationResponse]
):
    """Represent paginated collaborative recommendations."""


class HybridRecommendationListResponse(
    PaginatedResponse[HybridRecommendationResponse]
):
    """Represent paginated hybrid recommendations."""


# ============================================================
# 19. MOVIE SIMILARITY RESPONSE
# ============================================================

class MovieSimilarityResponse(APIResponse):
    """Represent the content similarity between two catalog movies."""

    movie_id_a: PositiveInteger

    movie_id_b: PositiveInteger

    similarity_score: SimilarityScore
