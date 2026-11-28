
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Pydantic schemas for TMDB movie metadata and enrichment."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from frameo.api.schemas.common import (
    APIRequest,
    APIResponse,
    NonNegativeInteger,
    PositiveInteger,
)

from frameo.api.schemas.movies import MovieResponse


# ============================================================
# 01. TMDB TYPE DEFINITIONS
# ============================================================

TMDBRating = Annotated[
    float,
    Field(
        ge=0.0,
        le=10.0,
        allow_inf_nan=False,
    ),
]

TMDBPopularity = Annotated[
    float,
    Field(
        ge=0.0,
        allow_inf_nan=False,
    ),
]

TMDBLanguage = Annotated[
    str,
    Field(pattern=r"^[a-z]{2}-[A-Z]{2}$"),
]


# ============================================================
# 02. MOVIE ENRICHMENT PARAMETERS
# ============================================================

class TMDBEnrichmentParams(APIRequest):
    """Validate TMDB movie enrichment options."""

    language: TMDBLanguage = Field(
        default="en-US",
        description="Preferred TMDB metadata language.",
    )

    force_refresh: bool = Field(
        default=False,
        strict=True,
        description="Request fresh metadata instead of cached data.",
    )

    allow_stale: bool = Field(
        default=False,
        strict=True,
        description="Allow expired metadata during temporary failures.",
    )

    def to_service_kwargs(self) -> dict:
        """Return arguments compatible with MovieEnrichmentService."""

        return self.model_dump()


# ============================================================
# 03. TMDB GENRE RESPONSE
# ============================================================

class TMDBGenreResponse(APIResponse):
    """Represent a normalized TMDB genre."""

    genre_id: PositiveInteger

    name: str = Field(min_length=1)


# ============================================================
# 04. TMDB CAST RESPONSE
# ============================================================

class TMDBCastResponse(APIResponse):
    """Represent an actor and their movie character."""

    person_id: PositiveInteger

    name: str = Field(min_length=1)

    character: str | None = None

    order: NonNegativeInteger | None = None

    profile_path: str | None = None


# ============================================================
# 05. TMDB CREW RESPONSE
# ============================================================

class TMDBCrewResponse(APIResponse):
    """Represent a member of a movie production crew."""

    person_id: PositiveInteger

    name: str = Field(min_length=1)

    job: str = Field(min_length=1)

    department: str | None = None

    profile_path: str | None = None


# ============================================================
# 06. TMDB VIDEO RESPONSE
# ============================================================

class TMDBVideoResponse(APIResponse):
    """Represent a normalized movie trailer or related video."""

    video_id: str = Field(min_length=1)

    name: str = Field(min_length=1)

    key: str = Field(min_length=1)

    site: str = Field(min_length=1)

    video_type: str = Field(min_length=1)

    official: bool = False

    language: str | None = None

    published_at: str | None = None


# ============================================================
# 07. TMDB PRODUCTION COMPANY RESPONSE
# ============================================================

class TMDBProductionCompanyResponse(APIResponse):
    """Represent a normalized movie production company."""

    company_id: PositiveInteger

    name: str = Field(min_length=1)

    logo_path: str | None = None

    origin_country: str | None = None


# ============================================================
# 08. TMDB MOVIE METADATA RESPONSE
# ============================================================

class TMDBMovieMetadataResponse(APIResponse):
    """Represent normalized movie metadata provided by TMDB."""

    tmdb_id: PositiveInteger

    title: str = Field(min_length=1)

    language: TMDBLanguage = "en-US"

    original_title: str | None = None

    original_language: str | None = None

    imdb_id: str | None = None

    overview: str | None = None

    tagline: str | None = None

    release_date: str | None = None

    runtime: NonNegativeInteger | None = None

    status: str | None = None

    adult: bool = False

    budget: NonNegativeInteger | None = None

    revenue: NonNegativeInteger | None = None

    popularity: TMDBPopularity | None = None

    vote_average: TMDBRating | None = None

    vote_count: NonNegativeInteger | None = None

    poster_path: str | None = None

    backdrop_path: str | None = None

    genres: list[TMDBGenreResponse] = Field(
        default_factory=list
    )

    cast: list[TMDBCastResponse] = Field(
        default_factory=list
    )

    crew: list[TMDBCrewResponse] = Field(
        default_factory=list
    )

    videos: list[TMDBVideoResponse] = Field(
        default_factory=list
    )

    production_companies: list[
        TMDBProductionCompanyResponse
    ] = Field(default_factory=list)


# ============================================================
# 09. TMDB ERROR DETAILS
# ============================================================

class TMDBErrorResponse(APIResponse):
    """Represent a public TMDB enrichment error."""

    type: str | None = None

    message: str | None = None

    status_code: int | None = Field(
        default=None,
        ge=100,
        le=599,
    )


# ============================================================
# 10. ENRICHED MOVIE RESPONSE
# ============================================================

class EnrichedMovieResponse(MovieResponse):
    """Represent MovieLens information enriched with TMDB metadata."""

    tmdb_metadata: TMDBMovieMetadataResponse | None = None

    tmdb_metadata_available: bool

    tmdb_metadata_source: str | None = None

    tmdb_enrichment_status: str = Field(
        min_length=1
    )

    tmdb_identity_validation: str | dict | None = None

    tmdb_cache_saved: bool = False

    tmdb_error: TMDBErrorResponse | str | None = None

    tmdb_directors: list[str] = Field(
        default_factory=list
    )

    tmdb_trailer_url: str | None = None

    @model_validator(mode="after")
    def validate_enrichment(self) -> Self:
        """Ensure enrichment availability and metadata are consistent."""

        if (
            self.tmdb_metadata_available
            and self.tmdb_metadata is None
        ):
            raise ValueError(
                "Available TMDB metadata cannot be missing."
            )

        if (
            not self.tmdb_metadata_available
            and self.tmdb_metadata is not None
        ):
            raise ValueError(
                "Unavailable TMDB metadata must be null."
            )

        if (
            self.tmdb_metadata is not None
            and self.tmdb_metadata.tmdb_id != self.tmdb_id
        ):
            raise ValueError(
                "TMDB metadata does not match the catalog identifier."
            )

        if (
            self.tmdb_cache_saved
            and not self.tmdb_metadata_available
        ):
            raise ValueError(
                "Unavailable metadata cannot be saved to the cache."
            )

        return self


# ============================================================
# 11. TMDB ATTRIBUTION RESPONSE
# ============================================================

class TMDBAttributionResponse(APIResponse):
    """Represent attribution information for the TMDB integration."""

    provider: Literal["TMDB"] = "TMDB"

    website: str = "https://www.themoviedb.org/"

    attribution: str = (
        "This product uses the TMDB API but is not "
        "endorsed or certified by TMDB."
    )
