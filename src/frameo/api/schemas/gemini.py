
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Pydantic schemas for Gemini AI requests and responses."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from frameo.api.schemas.common import (
    APIRequest,
    APIResponse,
    MovieRating,
    NonNegativeInteger,
    PageSize,
    PositiveInteger,
    SortOption,
)

from frameo.api.schemas.movies import (
    GenreName,
    MovieResponse,
    ReleaseYear,
)


# ============================================================
# 01. GEMINI TYPE DEFINITIONS
# ============================================================

GeminiLanguage = Annotated[
    str,
    Field(pattern=r"^[a-z]{2}-[A-Z]{2}$"),
]

GeminiQuery = Annotated[
    str,
    Field(min_length=1, max_length=2000),
]

GeminiIntent = Literal[
    "movie_search",
    "recommendation",
    "movie_information",
    "recommendation_explanation",
    "general_question",
    "unsupported",
]

GeminiRecommendationType = Literal[
    "popularity",
    "content_based",
    "collaborative",
    "hybrid",
    "unavailable",
]

MAX_HISTORY_MESSAGES = 10
MAX_HISTORY_MESSAGE_LENGTH = 2000
MAX_CONTEXT_MOVIES = 20


# ============================================================
# 02. GENERATION OPTIONS
# ============================================================

class GeminiGenerationParams(APIRequest):
    """Represent common Gemini generation options."""

    language: GeminiLanguage | None = None


# ============================================================
# 03. SYNOPSIS REQUEST
# ============================================================

class GeminiSynopsisRequest(GeminiGenerationParams):
    """Request an AI-generated movie synopsis."""

    spoiler_free: bool = Field(
        default=True,
        strict=True,
    )

    force_refresh: bool = Field(
        default=False,
        strict=True,
    )

    def to_service_kwargs(self) -> dict:
        """Return arguments compatible with GeminiService."""

        return self.model_dump()


# ============================================================
# 04. NATURAL LANGUAGE SEARCH REQUEST
# ============================================================

class GeminiSearchRequest(GeminiGenerationParams):
    """Request a catalog search using natural language."""

    query: GeminiQuery

    limit: PageSize | None = None

    def to_service_kwargs(self) -> dict:
        """Return natural language search arguments."""

        return self.model_dump()


# ============================================================
# 05. CONVERSATION HISTORY MESSAGE
# ============================================================

class GeminiHistoryMessage(APIRequest):
    """Represent a previous conversational message."""

    role: Literal["user", "assistant"]

    content: str = Field(
        min_length=1,
        max_length=MAX_HISTORY_MESSAGE_LENGTH,
    )


# ============================================================
# 06. MOVIE PREFERENCES
# ============================================================

class GeminiMoviePreferences(APIRequest):
    """Represent structured movie discovery preferences."""

    genres: list[GenreName] = Field(
        default_factory=list,
        max_length=19,
    )

    excluded_genres: list[GenreName] = Field(
        default_factory=list,
        max_length=19,
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
    )

    year_from: ReleaseYear | None = None

    year_to: ReleaseYear | None = None

    min_rating: MovieRating | None = None

    min_votes: NonNegativeInteger = 0

    keywords: list[
        Annotated[
            str,
            Field(min_length=1, max_length=100),
        ]
    ] = Field(
        default_factory=list,
        max_length=20,
    )

    sort_by: SortOption = "popularity"

    limit: PageSize = 10

    spoiler_free: bool = Field(
        default=True,
        strict=True,
    )

    @model_validator(mode="after")
    def validate_preferences(self) -> Self:
        """Ensure movie discovery filters are consistent."""

        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError(
                "The minimum release year cannot exceed "
                "the maximum release year."
            )

        included = {
            genre.casefold()
            for genre in self.genres
        }

        excluded = {
            genre.casefold()
            for genre in self.excluded_genres
        }

        if included & excluded:
            raise ValueError(
                "A genre cannot be included and excluded "
                "at the same time."
            )

        if len(included) != len(self.genres):
            raise ValueError(
                "Included genres must be unique."
            )

        if len(excluded) != len(self.excluded_genres):
            raise ValueError(
                "Excluded genres must be unique."
            )

        return self

    def to_domain_preferences(self):
        """Convert API preferences into the Gemini domain model."""

        from frameo.integrations.gemini.schemas import (
            MoviePreferences,
        )

        return MoviePreferences.from_dict(
            self.model_dump()
        )


# ============================================================
# 07. RECOMMENDATION EXPLANATION REQUEST
# ============================================================

class GeminiExplanationRequest(GeminiGenerationParams):
    """Request an explanation for a trusted recommendation."""

    preferences: GeminiMoviePreferences | None = None

    def to_service_kwargs(self) -> dict:
        """Return explanation generation options."""

        return {
            "language": self.language,
            "preferences": (
                self.preferences.to_domain_preferences()
                if self.preferences is not None
                else None
            ),
        }


# ============================================================
# 08. ASSISTANT REQUEST
# ============================================================

class GeminiAssistantRequest(GeminiGenerationParams):
    """Request a response from the movie discovery assistant."""

    query: GeminiQuery

    history: list[GeminiHistoryMessage] = Field(
        default_factory=list,
        max_length=MAX_HISTORY_MESSAGES,
    )

    preferences: GeminiMoviePreferences | None = None

    movie_ids: list[PositiveInteger] | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_CONTEXT_MOVIES,
    )

    spoiler_free: bool = Field(
        default=True,
        strict=True,
    )

    @model_validator(mode="after")
    def validate_movie_ids(self) -> Self:
        """Reject duplicate movie identifiers."""

        if self.movie_ids is not None:
            if len(self.movie_ids) != len(set(self.movie_ids)):
                raise ValueError(
                    "Movie context identifiers must be unique."
                )

        return self

    def to_service_kwargs(self) -> dict:
        """Return arguments compatible with the movie assistant."""

        return {
            "query": self.query,
            "language": self.language,
            "history": [
                message.model_dump()
                for message in self.history
            ],
            "preferences": (
                self.preferences.to_domain_preferences()
                if self.preferences is not None
                else None
            ),
            "movie_ids": self.movie_ids,
            "spoiler_free": self.spoiler_free,
        }


# ============================================================
# 09. TOKEN USAGE RESPONSE
# ============================================================

class GeminiTokenUsageResponse(APIResponse):
    """Represent token consumption for an AI generation."""

    input_tokens: NonNegativeInteger = 0

    output_tokens: NonNegativeInteger = 0

    total_tokens: NonNegativeInteger = 0

    @model_validator(mode="after")
    def validate_token_usage(self) -> Self:
        """Ensure total usage covers input and output tokens."""

        if self.total_tokens < (
            self.input_tokens + self.output_tokens
        ):
            raise ValueError(
                "Total tokens cannot be lower than the "
                "sum of input and output tokens."
            )

        return self


# ============================================================
# 10. GENERATION METADATA RESPONSE
# ============================================================

class GeminiGenerationMetadataResponse(APIResponse):
    """Represent metadata associated with an AI generation."""

    model: str = Field(min_length=1)

    generated_at: str = Field(min_length=1)

    language: GeminiLanguage = "es-ES"

    source: str = Field(
        default="gemini",
        min_length=1,
    )

    usage: GeminiTokenUsageResponse | None = None


# ============================================================
# 11. GENERATED SYNOPSIS RESPONSE
# ============================================================

class GeminiSynopsisResponse(APIResponse):
    """Represent an AI-generated movie synopsis."""

    movie_id: PositiveInteger

    title: str = Field(min_length=1)

    synopsis: str = Field(min_length=1)

    release_year: ReleaseYear | None = None

    spoiler_free: bool = True

    metadata: GeminiGenerationMetadataResponse

    ai_generated: Literal[True] = True

    factual_verification: Literal["unverified"] = "unverified"


# ============================================================
# 12. NATURAL LANGUAGE SEARCH RESPONSE
# ============================================================

class GeminiSearchResponse(APIResponse):
    """Represent a catalog search interpreted by Gemini."""

    query: GeminiQuery

    preferences: GeminiMoviePreferences

    movies: list[MovieResponse]

    result_count: NonNegativeInteger

    @model_validator(mode="after")
    def validate_result_count(self) -> Self:
        """Ensure the result count matches the returned movies."""

        if len(self.movies) != self.result_count:
            raise ValueError(
                "Search result count does not match "
                "the returned movies."
            )

        return self


# ============================================================
# 13. RECOMMENDATION EXPLANATION RESPONSE
# ============================================================

class GeminiExplanationResponse(APIResponse):
    """Represent an AI-generated recommendation explanation."""

    movie_id: PositiveInteger

    title: str = Field(min_length=1)

    explanation: str = Field(min_length=1)

    metadata: GeminiGenerationMetadataResponse

    recommendation_type: GeminiRecommendationType = "hybrid"

    matching_genres: list[GenreName] = Field(
        default_factory=list
    )

    ai_generated: Literal[True] = True


# ============================================================
# 14. INTENT CLASSIFICATION RESPONSE
# ============================================================

class GeminiIntentResponse(APIResponse):
    """Represent the classified intent of a user query."""

    intent: GeminiIntent

    requires_clarification: bool = False

    clarification_question: str | None = Field(
        default=None,
        min_length=1,
    )

    metadata: GeminiGenerationMetadataResponse

    @model_validator(mode="after")
    def validate_clarification(self) -> Self:
        """Ensure clarification state is consistent."""

        if self.requires_clarification:
            if not self.clarification_question:
                raise ValueError(
                    "A clarification question is required."
                )

        elif self.clarification_question is not None:
            raise ValueError(
                "Unexpected clarification question."
            )

        return self


# ============================================================
# 15. MOVIE ASSISTANT RESPONSE
# ============================================================

class GeminiAssistantResponse(GeminiIntentResponse):
    """Represent an AI-generated movie assistant response."""

    query: GeminiQuery

    answer: str = Field(min_length=1)

    preferences: GeminiMoviePreferences | None = None

    recommended_movie_ids: list[PositiveInteger] = Field(
        default_factory=list,
        max_length=MAX_CONTEXT_MOVIES,
    )

    ai_generated: Literal[True] = True

    @model_validator(mode="after")
    def validate_recommendations(self) -> Self:
        """Ensure assistant recommendation identifiers are consistent."""

        if len(self.recommended_movie_ids) != len(
            set(self.recommended_movie_ids)
        ):
            raise ValueError(
                "Recommended movie identifiers must be unique."
            )

        if (
            self.requires_clarification
            and self.recommended_movie_ids
        ):
            raise ValueError(
                "A clarification response cannot contain "
                "movie recommendations."
            )

        return self


# ============================================================
# 16. AI DISCLOSURE RESPONSE
# ============================================================

class GeminiDisclosureResponse(APIResponse):
    """Represent transparency information for AI-generated content."""

    provider: Literal["Google Gemini"] = "Google Gemini"

    ai_generated: Literal[True] = True

    factual_verification: Literal["unverified"] = "unverified"

    disclosure: str = (
        "AI-generated content may contain inaccuracies. "
        "Movie information should be independently verified."
    )
