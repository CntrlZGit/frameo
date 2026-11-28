
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Machine learning recommendation endpoints for the Frameo API."""

from collections.abc import Callable
from typing import Annotated, TypeVar

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import ValidationError

from frameo.api.dependencies import (
    APIConfigDependency,
    ApplicationResourcesDependency,
    MovieRepositoryDependency,
)

from frameo.api.routers.movies import (
    LimitQuery,
    OffsetQuery,
    GenreQuery,
    MinimumVotesQuery,
    resolve_page_size,
    require_movie,
    raise_invalid_parameters,
)

from frameo.api.schemas.common import (
    APIResponse,
    MAX_SQLITE_INTEGER,
    PaginatedResponse,
    PaginationMetadata,
)

from frameo.api.schemas.recommendations import (
    PopularityRecommendationParams,
    ContentRecommendationParams,
    CollaborativeRecommendationRequest,
    HybridRecommendationRequest,
    ColdStartRecommendationParams,
    PopularityRecommendationResponse,
    ContentRecommendationResponse,
    CollaborativeRecommendationResponse,
    HybridRecommendationResponse,
    PopularityRecommendationListResponse,
    ContentRecommendationListResponse,
    CollaborativeRecommendationListResponse,
    HybridRecommendationListResponse,
    MovieSimilarityResponse,
)


# ============================================================
# 01. ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/recommendations",
    tags=["Recommendations"],
)

RecommendationItem = TypeVar(
    "RecommendationItem",
    bound=APIResponse,
)

MovieIdentifier = Annotated[
    int,
    Path(
        gt=0,
        le=MAX_SQLITE_INTEGER,
        description="MovieLens movie identifier.",
    ),
]

MinimumSimilarityQuery = Annotated[
    float,
    Query(ge=0.0, le=1.0, allow_inf_nan=False),
]


# ============================================================
# 02. RECOMMENDATION PAGINATION
# ============================================================

def build_recommendation_page(
    fetch_recommendations: Callable[..., list[dict]],
    parameters: dict,
    item_schema: type[RecommendationItem],
    response_schema: type[PaginatedResponse],
) -> PaginatedResponse:
    """Generate recommendations and build a paginated response."""

    limit = parameters["limit"]
    offset = parameters["offset"]

    raw_recommendations = fetch_recommendations(
        **parameters
    )

    has_more = False

    if len(raw_recommendations) == limit:
        next_page_parameters = {
            **parameters,
            "limit": 1,
            "offset": offset + limit,
        }

        has_more = bool(
            fetch_recommendations(
                **next_page_parameters
            )
        )

    recommendations = [
        item_schema.model_validate(item)
        for item in raw_recommendations
    ]

    return response_schema(
        items=recommendations,
        pagination=PaginationMetadata(
            limit=limit,
            offset=offset,
            returned_count=len(recommendations),
            has_more=has_more,
        ),
    )


# ============================================================
# 03. RATING PROFILE VALIDATION
# ============================================================

def validate_profile_movies(
    ratings: dict[int, float],
    repository: MovieRepositoryDependency,
) -> None:
    """Reject profiles containing unknown catalog movies."""

    for movie_id in ratings:
        if repository.get_movie_by_id(movie_id) is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Rating profile contains an unknown "
                    f"movie identifier: {movie_id}."
                ),
            )


# ============================================================
# 04. POPULARITY RECOMMENDATIONS
# ============================================================

@router.get(
    "/popularity",
    response_model=PopularityRecommendationListResponse,
    summary="Get popularity recommendations",
    description=(
        "Recommend movies using Bayesian weighted ratings "
        "and historical MovieLens rating counts."
    ),
)
def get_popularity_recommendations(
    resources: ApplicationResourcesDependency,
    config: APIConfigDependency,
    genre: GenreQuery = None,
    min_votes: MinimumVotesQuery = 10,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> PopularityRecommendationListResponse:
    """Return popularity-based movie recommendations."""

    effective_limit = resolve_page_size(
        limit=limit,
        config=config,
    )

    try:
        parameters = PopularityRecommendationParams(
            genre=genre,
            min_votes=min_votes,
            limit=effective_limit,
            offset=offset,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    recommender = resources.get_popularity_recommender()

    return build_recommendation_page(
        fetch_recommendations=recommender.recommend,
        parameters=parameters.to_recommender_kwargs(),
        item_schema=PopularityRecommendationResponse,
        response_schema=PopularityRecommendationListResponse,
    )


# ============================================================
# 05. CONTENT-BASED RECOMMENDATIONS
# ============================================================

@router.get(
    "/content/{movie_id}",
    response_model=ContentRecommendationListResponse,
    summary="Get similar movie recommendations",
    description=(
        "Recommend movies using cosine similarity between "
        "genre and tag feature vectors."
    ),
    responses={
        404: {
            "description": "Source movie not found.",
        },
    },
)
def get_content_recommendations(
    movie_id: MovieIdentifier,
    resources: ApplicationResourcesDependency,
    config: APIConfigDependency,
    genre: GenreQuery = None,
    min_similarity: MinimumSimilarityQuery = 0.1,
    min_votes: MinimumVotesQuery = 0,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> ContentRecommendationListResponse:
    """Return movies with similar catalog features."""

    effective_limit = resolve_page_size(
        limit=limit,
        config=config,
    )

    try:
        parameters = ContentRecommendationParams(
            genre=genre,
            min_similarity=min_similarity,
            min_votes=min_votes,
            limit=effective_limit,
            offset=offset,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    repository = resources.get_repository()

    require_movie(
        movie_id=movie_id,
        repository=repository,
    )

    recommender_parameters = {
        **parameters.to_recommender_kwargs(),
        "movie_id": movie_id,
    }

    recommender = resources.get_content_recommender()

    return build_recommendation_page(
        fetch_recommendations=recommender.recommend,
        parameters=recommender_parameters,
        item_schema=ContentRecommendationResponse,
        response_schema=ContentRecommendationListResponse,
    )


# ============================================================
# 06. MOVIE SIMILARITY
# ============================================================

@router.get(
    "/similarity/{movie_id_a}/{movie_id_b}",
    response_model=MovieSimilarityResponse,
    summary="Calculate movie similarity",
    description=(
        "Calculate content-based cosine similarity "
        "between two catalog movies."
    ),
    responses={
        404: {
            "description": "One or both movies were not found.",
        },
    },
)
def get_movie_similarity(
    movie_id_a: MovieIdentifier,
    movie_id_b: MovieIdentifier,
    resources: ApplicationResourcesDependency,
) -> MovieSimilarityResponse:
    """Return the similarity score between two movies."""

    repository = resources.get_repository()

    require_movie(
        movie_id=movie_id_a,
        repository=repository,
    )

    require_movie(
        movie_id=movie_id_b,
        repository=repository,
    )

    recommender = resources.get_content_recommender()

    similarity_score = recommender.get_similarity(
        movie_id_a,
        movie_id_b,
    )

    if similarity_score is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie similarity could not be calculated.",
        )

    return MovieSimilarityResponse(
        movie_id_a=movie_id_a,
        movie_id_b=movie_id_b,
        similarity_score=similarity_score,
    )


# ============================================================
# 07. COLLABORATIVE RECOMMENDATIONS
# ============================================================

@router.post(
    "/collaborative",
    response_model=CollaborativeRecommendationListResponse,
    summary="Get collaborative recommendations",
    description=(
        "Generate personalized recommendations from an "
        "explicit movie rating profile using user-based "
        "collaborative filtering."
    ),
)
def get_collaborative_recommendations(
    payload: CollaborativeRecommendationRequest,
    resources: ApplicationResourcesDependency,
    config: APIConfigDependency,
) -> CollaborativeRecommendationListResponse:
    """Recommend movies using similar historical users."""

    resolve_page_size(
        limit=payload.limit,
        config=config,
    )

    parameters = payload.to_recommender_kwargs()

    repository = resources.get_repository()

    validate_profile_movies(
        ratings=parameters["ratings"],
        repository=repository,
    )

    recommender = resources.get_collaborative_recommender()

    return build_recommendation_page(
        fetch_recommendations=recommender.recommend_from_ratings,
        parameters=parameters,
        item_schema=CollaborativeRecommendationResponse,
        response_schema=CollaborativeRecommendationListResponse,
    )


# ============================================================
# 08. HYBRID RECOMMENDATIONS
# ============================================================

@router.post(
    "/hybrid",
    response_model=HybridRecommendationListResponse,
    summary="Get hybrid recommendations",
    description=(
        "Generate personalized movie recommendations "
        "combining popularity, content-based similarity, "
        "and collaborative filtering."
    ),
)
def get_hybrid_recommendations(
    payload: HybridRecommendationRequest,
    resources: ApplicationResourcesDependency,
    config: APIConfigDependency,
) -> HybridRecommendationListResponse:
    """Generate recommendations using the optimized hybrid model."""

    resolve_page_size(
        limit=payload.limit,
        config=config,
    )

    parameters = payload.to_recommender_kwargs()

    repository = resources.get_repository()

    validate_profile_movies(
        ratings=parameters["ratings"],
        repository=repository,
    )

    recommender = resources.get_hybrid_recommender()

    return build_recommendation_page(
        fetch_recommendations=recommender.recommend_from_ratings,
        parameters=parameters,
        item_schema=HybridRecommendationResponse,
        response_schema=HybridRecommendationListResponse,
    )


# ============================================================
# 09. COLD-START RECOMMENDATIONS
# ============================================================

@router.get(
    "/cold-start",
    response_model=HybridRecommendationListResponse,
    summary="Get cold-start recommendations",
    description=(
        "Generate recommendations for new users without "
        "an existing movie rating profile."
    ),
)
def get_cold_start_recommendations(
    resources: ApplicationResourcesDependency,
    config: APIConfigDependency,
    genre: GenreQuery = None,
    min_votes: MinimumVotesQuery = 10,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> HybridRecommendationListResponse:
    """Return recommendations for users without rating history."""

    effective_limit = resolve_page_size(
        limit=limit,
        config=config,
    )

    try:
        parameters = ColdStartRecommendationParams(
            genre=genre,
            min_votes=min_votes,
            limit=effective_limit,
            offset=offset,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    recommender = resources.get_hybrid_recommender()

    return build_recommendation_page(
        fetch_recommendations=recommender.recommend_cold_start,
        parameters=parameters.to_recommender_kwargs(),
        item_schema=HybridRecommendationResponse,
        response_schema=HybridRecommendationListResponse,
    )
