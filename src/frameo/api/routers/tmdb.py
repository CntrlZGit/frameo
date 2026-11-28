
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""TMDB metadata enrichment endpoints for the Frameo API."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import ValidationError

from frameo.api.dependencies import TMDBServiceDependency

from frameo.api.routers.movies import raise_invalid_parameters

from frameo.api.schemas.tmdb import (
    EnrichedMovieResponse,
    TMDBAttributionResponse,
    TMDBEnrichmentParams,
)


# ============================================================
# 01. ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/tmdb",
    tags=["TMDB"],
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

LanguageQuery = Annotated[
    str,
    Query(
        pattern=r"^[a-z]{2}-[A-Z]{2}$",
        description="Metadata language, such as en-US or es-ES.",
    ),
]

AllowStaleQuery = Annotated[
    bool,
    Query(
        description=(
            "Allow cached metadata fallback when TMDB "
            "is temporarily unavailable."
        ),
    ),
]


# ============================================================
# 02. PUBLIC ENRICHMENT ERRORS
# ============================================================

PUBLIC_ENRICHMENT_ERRORS = {
    "missing_tmdb_id": (
        "No valid TMDB identifier is available."
    ),
    "tmdb_not_found": (
        "The movie was not found in TMDB."
    ),
    "identity_mismatch": (
        "External metadata does not match the catalog movie."
    ),
    "temporarily_unavailable": (
        "TMDB is temporarily unavailable."
    ),
    "invalid_response": (
        "TMDB returned invalid movie metadata."
    ),
    "tmdb_error": (
        "Unable to retrieve TMDB movie metadata."
    ),
    "stale": (
        "TMDB is temporarily unavailable. "
        "Previously cached metadata is being returned."
    ),
    "unavailable": (
        "External movie metadata is unavailable."
    ),
}


# ============================================================
# 03. PUBLIC RESPONSE NORMALIZATION
# ============================================================

def build_enrichment_response(
    result: dict,
) -> EnrichedMovieResponse:
    """Convert enrichment results into safe public API responses."""

    public_result = dict(result)

    enrichment_status = public_result.get(
        "tmdb_enrichment_status"
    )

    if enrichment_status == "available":
        public_result["tmdb_error"] = None

    else:
        public_result["tmdb_error"] = (
            PUBLIC_ENRICHMENT_ERRORS.get(
                enrichment_status,
                "External movie metadata is unavailable.",
            )
        )

    return EnrichedMovieResponse.model_validate(
        public_result
    )


# ============================================================
# 04. TMDB ATTRIBUTION ENDPOINT
# ============================================================

@router.get(
    "/attribution",
    response_model=TMDBAttributionResponse,
    summary="Get TMDB attribution",
    description=(
        "Return provider attribution information "
        "for the Frameo user interface."
    ),
)
def get_tmdb_attribution() -> TMDBAttributionResponse:
    """Return TMDB provider attribution."""

    return TMDBAttributionResponse(
        provider="TMDB",
        website="https://www.themoviedb.org/",
        attribution=(
            "This product uses the TMDB API but "
            "is not endorsed or certified by TMDB."
        ),
    )


# ============================================================
# 05. MOVIE ENRICHMENT ENDPOINT
# ============================================================

@router.get(
    "/movies/{movie_id}",
    response_model=EnrichedMovieResponse,
    summary="Get enriched movie metadata",
    description=(
        "Return MovieLens catalog information enriched with "
        "TMDB metadata, including posters, backdrops, cast, "
        "crew, directors, trailers, and production details. "
        "Catalog information remains available when external "
        "metadata cannot be retrieved."
    ),
    responses={
        404: {
            "description": "Movie not found in the catalog.",
        },
        503: {
            "description": "TMDB integration is unavailable.",
        },
    },
)
def get_enriched_movie(
    movie_id: MovieIdentifier,
    service: TMDBServiceDependency,
    language: LanguageQuery = "en-US",
    allow_stale: AllowStaleQuery = False,
) -> EnrichedMovieResponse:
    """Return catalog information enriched with TMDB metadata."""

    try:
        parameters = TMDBEnrichmentParams(
            language=language,
            force_refresh=False,
            allow_stale=allow_stale,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    result = service.enrich_movie(
        movie_id=movie_id,
        **parameters.to_service_kwargs(),
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie not found.",
        )

    return build_enrichment_response(result)
