
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Generative AI endpoints for the Frameo API."""

import logging

from collections.abc import Callable
from typing import Annotated, TypeVar

from fastapi import APIRouter, HTTPException, Path, status

from frameo.api.dependencies import (
    APIConfigDependency,
    GeminiServiceDependency,
    MovieRepositoryDependency,
)

from frameo.api.routers.movies import (
    require_movie,
    resolve_page_size,
)

from frameo.api.schemas.gemini import (
    GeminiSynopsisRequest,
    GeminiSearchRequest,
    GeminiExplanationRequest,
    GeminiAssistantRequest,
    GeminiSynopsisResponse,
    GeminiSearchResponse,
    GeminiExplanationResponse,
    GeminiAssistantResponse,
    GeminiDisclosureResponse,
)

from frameo.integrations.gemini.exceptions import (
    GeminiError,
    GeminiConfigurationError,
    GeminiAuthenticationError,
    GeminiConnectionError,
    GeminiTimeoutError,
    GeminiModelNotFoundError,
    GeminiRateLimitError,
    GeminiQuotaExceededError,
    GeminiServerError,
    GeminiContentBlockedError,
    GeminiResponseError,
)


# ============================================================
# 01. ROUTER CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/gemini",
    tags=["Gemini"],
)

MAX_SQLITE_INTEGER = 2**63 - 1

MovieIdentifier = Annotated[
    int,
    Path(
        gt=0,
        le=MAX_SQLITE_INTEGER,
        description="MovieLens movie identifier.",
    ),
]

ResultType = TypeVar("ResultType")


# ============================================================
# 02. SAFE GEMINI ERROR HANDLING
# ============================================================

def execute_gemini_operation(
    operation: Callable[..., ResultType],
    **parameters,
) -> ResultType:
    """Execute a Gemini operation with controlled HTTP errors."""

    try:
        return operation(**parameters)

    except GeminiQuotaExceededError as error:
        logger.warning("Gemini quota exhausted.")

        retry_after = error.retry_after
        headers = None

        if (
            type(retry_after) in (int, float)
            and 0 <= retry_after <= 86400
        ):
            from math import ceil

            headers = {
                "Retry-After": str(ceil(retry_after))
            }

        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The AI service quota has been exhausted.",
            headers=headers,
        ) from None

    except GeminiRateLimitError as error:
        logger.warning("Gemini rate limit reached.")

        retry_after = getattr(
            error,
            "retry_after",
            None,
        )

        headers = None

        if (
            type(retry_after) in (int, float)
            and 0 <= retry_after <= 86400
        ):
            from math import ceil

            headers = {
                "Retry-After": str(ceil(retry_after))
            }

        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The AI service rate limit has been reached.",
            headers=headers,
        ) from None

    except GeminiTimeoutError:
        logger.warning("Gemini request timed out.")

        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The AI service did not respond in time.",
        ) from None

    except (
        GeminiConfigurationError,
        GeminiAuthenticationError,
        GeminiModelNotFoundError,
    ):
        logger.warning(
            "Gemini configuration or authentication unavailable."
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is currently unavailable.",
        ) from None

    except (
        GeminiConnectionError,
        GeminiServerError,
    ):
        logger.warning("Gemini provider temporarily unavailable.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is temporarily unavailable.",
        ) from None

    except GeminiContentBlockedError:
        logger.warning("Gemini generation blocked.")

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The requested AI content could not be generated.",
        ) from None

    except GeminiResponseError:
        logger.warning("Gemini response validation failed.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service returned an invalid response.",
        ) from None

    except GeminiError as error:
        logger.warning(
            "Gemini operation failed: %s.",
            type(error).__name__,
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to complete the AI operation.",
        ) from None


# ============================================================
# 03. REQUEST PARAMETER CONVERSION
# ============================================================

def convert_service_parameters(
    payload,
) -> dict:
    """Convert API request data into validated domain arguments."""

    try:
        return payload.to_service_kwargs()

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid movie preferences or generation parameters.",
        ) from None


# ============================================================
# 04. ASSISTANT MOVIE CONTEXT VALIDATION
# ============================================================

def validate_context_movies(
    movie_ids: list[int] | None,
    repository: MovieRepositoryDependency,
) -> None:
    """Ensure that assistant context refers to catalog movies."""

    if movie_ids is None:
        return

    for movie_id in movie_ids:
        if movie_id > MAX_SQLITE_INTEGER:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid movie context identifier.",
            )

        if repository.get_movie_by_id(movie_id) is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "Assistant context contains an unknown "
                    f"movie identifier: {movie_id}."
                ),
            )


# ============================================================
# 05. AI DISCLOSURE ENDPOINT
# ============================================================

@router.get(
    "/disclosure",
    response_model=GeminiDisclosureResponse,
    summary="Get AI content disclosure",
    description=(
        "Return information about the generative AI provider "
        "and the limitations of AI-generated content."
    ),
)
def get_ai_disclosure() -> GeminiDisclosureResponse:
    """Return the public generative AI disclosure."""

    return GeminiDisclosureResponse()


# ============================================================
# 06. MOVIE SYNOPSIS GENERATION
# ============================================================

@router.post(
    "/synopsis/{movie_id}",
    response_model=GeminiSynopsisResponse,
    summary="Generate a movie synopsis",
    description=(
        "Generate an AI-based synopsis using local movie "
        "catalog information. Existing cached generations "
        "are preferred whenever available."
    ),
    responses={
        404: {"description": "Movie not found."},
        429: {"description": "AI quota or rate limit reached."},
        502: {"description": "Invalid AI provider response."},
        503: {"description": "AI service unavailable."},
        504: {"description": "AI provider timeout."},
    },
)
def generate_movie_synopsis(
    movie_id: MovieIdentifier,
    payload: GeminiSynopsisRequest,
    service: GeminiServiceDependency,
    repository: MovieRepositoryDependency,
) -> GeminiSynopsisResponse:
    """Generate or retrieve a cached AI movie synopsis."""

    require_movie(
        movie_id=movie_id,
        repository=repository,
    )

    if payload.force_refresh:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Forced synopsis regeneration is not permitted.",
        )

    parameters = convert_service_parameters(payload)

    parameters["force_refresh"] = False

    synopsis = execute_gemini_operation(
        service.generate_synopsis,
        movie_id=movie_id,
        **parameters,
    )

    return GeminiSynopsisResponse.model_validate(
        synopsis.to_dict()
    )


# ============================================================
# 07. NATURAL LANGUAGE MOVIE SEARCH
# ============================================================

@router.post(
    "/search",
    response_model=GeminiSearchResponse,
    summary="Search movies using natural language",
    description=(
        "Convert a natural language query into structured "
        "movie preferences and search the local catalog."
    ),
    responses={
        429: {"description": "AI quota or rate limit reached."},
        502: {"description": "Invalid AI provider response."},
        503: {"description": "AI service unavailable."},
        504: {"description": "AI provider timeout."},
    },
)
def search_movies_with_ai(
    payload: GeminiSearchRequest,
    service: GeminiServiceDependency,
    config: APIConfigDependency,
) -> GeminiSearchResponse:
    """Perform a catalog search using AI-extracted preferences."""

    if payload.limit is not None:
        resolve_page_size(
            limit=payload.limit,
            config=config,
        )

    parameters = convert_service_parameters(payload)

    preferences = execute_gemini_operation(
        service.extract_preferences,
        query=parameters["query"],
        language=parameters["language"],
    )

    effective_limit = (
        payload.limit
        if payload.limit is not None
        else min(
            preferences.limit,
            config.max_page_size,
        )
    )

    movies = execute_gemini_operation(
        service.search_movies_from_preferences,
        preferences=preferences,
        limit=effective_limit,
    )

    return GeminiSearchResponse.model_validate({
        "query": payload.query,
        "preferences": preferences.to_dict(),
        "movies": movies,
        "result_count": len(movies),
    })


# ============================================================
# 08. RECOMMENDATION EXPLANATION
# ============================================================

@router.post(
    "/explanation/{movie_id}",
    response_model=GeminiExplanationResponse,
    summary="Generate a movie recommendation explanation",
    description=(
        "Explain why a catalog movie may match the provided "
        "preferences using trusted local catalog evidence."
    ),
    responses={
        404: {"description": "Movie not found."},
        429: {"description": "AI quota or rate limit reached."},
        502: {"description": "Invalid AI provider response."},
        503: {"description": "AI service unavailable."},
        504: {"description": "AI provider timeout."},
    },
)
def generate_movie_explanation(
    movie_id: MovieIdentifier,
    payload: GeminiExplanationRequest,
    service: GeminiServiceDependency,
    repository: MovieRepositoryDependency,
) -> GeminiExplanationResponse:
    """Generate an explanation from trusted catalog information."""

    movie = require_movie(
        movie_id=movie_id,
        repository=repository,
    )

    parameters = convert_service_parameters(payload)

    recommendation = {
        "movie_id": movie["movie_id"],
        "title": movie["title"],
        "release_year": movie.get("release_year"),
        "genres": movie.get("genres", []),
        "average_rating": movie.get("average_rating"),
        "rating_count": movie.get("rating_count", 0),
        "recommendation_type": "unavailable",
    }

    explanation = execute_gemini_operation(
        service.explain_recommendation,
        recommendation=recommendation,
        **parameters,
    )

    return GeminiExplanationResponse.model_validate(
        explanation.to_dict()
    )


# ============================================================
# 09. CONVERSATIONAL MOVIE ASSISTANT
# ============================================================

@router.post(
    "/assistant",
    response_model=GeminiAssistantResponse,
    summary="Ask the AI movie assistant",
    description=(
        "Answer movie-related queries using conversational "
        "history, movie preferences, and validated local "
        "catalog context."
    ),
    responses={
        429: {"description": "AI quota or rate limit reached."},
        502: {"description": "Invalid AI provider response."},
        503: {"description": "AI service unavailable."},
        504: {"description": "AI provider timeout."},
    },
)
def ask_movie_assistant(
    payload: GeminiAssistantRequest,
    service: GeminiServiceDependency,
    repository: MovieRepositoryDependency,
    config: APIConfigDependency,
) -> GeminiAssistantResponse:
    """Process a conversational movie assistant request."""

    parameters = convert_service_parameters(payload)

    validate_context_movies(
        movie_ids=parameters["movie_ids"],
        repository=repository,
    )

    if payload.preferences is not None:
        resolve_page_size(
            limit=payload.preferences.limit,
            config=config,
        )

    assistant_response = execute_gemini_operation(
        service.ask_assistant,
        **parameters,
    )

    return GeminiAssistantResponse.model_validate(
        assistant_response.to_dict()
    )
