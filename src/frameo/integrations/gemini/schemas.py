
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Validated data models for Gemini-powered movie discovery."""

import math

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any


# ============================================================
# 01. SCHEMA CONSTANTS
# ============================================================

DEFAULT_LANGUAGE = "es-ES"

MIN_MOVIE_RATING = 0.5

MAX_MOVIE_RATING = 5.0

MIN_RELEASE_YEAR = 1800

MAX_RELEASE_YEAR = 2100

MAX_RECOMMENDATION_LIMIT = 100

DEFAULT_RECOMMENDATION_LIMIT = 10

MAX_SYNOPSIS_LENGTH = 4000

MAX_EXPLANATION_LENGTH = 4000

MAX_ASSISTANT_RESPONSE_LENGTH = 12000

MAX_QUERY_LENGTH = 2000

MAX_MOVIE_TITLE_LENGTH = 500

MAX_KEYWORD_LENGTH = 100

MAX_KEYWORDS = 20

SUPPORTED_GENRES = (
    "Action",
    "Adventure",
    "Animation",
    "Children",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Fantasy",
    "Film-Noir",
    "Horror",
    "IMAX",
    "Musical",
    "Mystery",
    "Romance",
    "Sci-Fi",
    "Thriller",
    "War",
    "Western",
)

SUPPORTED_SORT_OPTIONS = (
    "title",
    "newest",
    "oldest",
    "rating",
    "popularity",
)

SUPPORTED_ASSISTANT_INTENTS = (
    "movie_search",
    "recommendation",
    "movie_information",
    "recommendation_explanation",
    "general_question",
    "unsupported",
)

SUPPORTED_GENERATION_SOURCES = (
    "gemini",
    "cache",
)

GENRE_LOOKUP = {
    genre.casefold(): genre
    for genre in SUPPORTED_GENRES
}


# ============================================================
# 02. TEXT VALIDATION
# ============================================================

def validate_text(
    value: Any,
    field_name: str,
    max_length: int | None = None,
) -> str:
    """Validate and normalize a required text field."""

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name} must be a string."
        )

    normalized = value.strip()

    if not normalized:
        raise ValueError(
            f"{field_name} must not be empty."
        )

    if (
        max_length is not None
        and len(normalized) > max_length
    ):
        raise ValueError(
            f"{field_name} exceeds its maximum length."
        )

    return normalized


def validate_optional_text(
    value: Any,
    field_name: str,
    max_length: int | None = None,
) -> str | None:
    """Validate an optional text field."""

    if value is None:
        return None

    return validate_text(
        value,
        field_name,
        max_length,
    )


# ============================================================
# 03. INTEGER VALIDATION
# ============================================================

def validate_integer(
    value: Any,
    field_name: str,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    """Validate a strictly typed integer."""

    if type(value) is not int:
        raise ValueError(
            f"{field_name} must be an integer."
        )

    if minimum is not None and value < minimum:
        raise ValueError(
            f"{field_name} is below its minimum value."
        )

    if maximum is not None and value > maximum:
        raise ValueError(
            f"{field_name} exceeds its maximum value."
        )

    return value


def validate_optional_integer(
    value: Any,
    field_name: str,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int | None:
    """Validate an optional integer."""

    if value is None:
        return None

    return validate_integer(
        value,
        field_name,
        minimum,
        maximum,
    )


# ============================================================
# 04. NUMERIC VALIDATION
# ============================================================

def validate_number(
    value: Any,
    field_name: str,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    """Validate a finite numeric value."""

    if type(value) not in (int, float):
        raise ValueError(
            f"{field_name} must be a real number."
        )

    try:
        normalized = float(value)

    except (ValueError, TypeError, OverflowError):
        raise ValueError(
            f"{field_name} must be finite."
        ) from None

    if not math.isfinite(normalized):
        raise ValueError(
            f"{field_name} must be finite."
        )

    if minimum is not None and normalized < minimum:
        raise ValueError(
            f"{field_name} is below its minimum value."
        )

    if maximum is not None and normalized > maximum:
        raise ValueError(
            f"{field_name} exceeds its maximum value."
        )

    return normalized


def validate_optional_number(
    value: Any,
    field_name: str,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float | None:
    """Validate an optional finite numeric value."""

    if value is None:
        return None

    return validate_number(
        value,
        field_name,
        minimum,
        maximum,
    )


# ============================================================
# 05. BOOLEAN VALIDATION
# ============================================================

def validate_boolean(
    value: Any,
    field_name: str,
) -> bool:
    """Validate a strictly typed boolean."""

    if type(value) is not bool:
        raise ValueError(
            f"{field_name} must be a boolean."
        )

    return value


# ============================================================
# 06. CHOICE VALIDATION
# ============================================================

def validate_choice(
    value: Any,
    field_name: str,
    allowed_values: tuple[str, ...],
) -> str:
    """Validate a value against an explicit allowlist."""

    normalized = validate_text(
        value,
        field_name,
    )

    if normalized not in allowed_values:
        raise ValueError(
            f"{field_name} contains an unsupported value."
        )

    return normalized


# ============================================================
# 07. GENRE NORMALIZATION
# ============================================================

def normalize_genres(
    genres: Any,
    field_name: str = "genres",
) -> tuple[str, ...]:
    """Normalize and deduplicate supported MovieLens genres."""

    if not isinstance(genres, (list, tuple)):
        raise ValueError(
            f"{field_name} must be a list or tuple."
        )

    result = []

    seen = set()

    for genre in genres:

        normalized = validate_text(
            genre,
            field_name,
        ).casefold()

        canonical_genre = GENRE_LOOKUP.get(
            normalized
        )

        if canonical_genre is None:
            raise ValueError(
                f"{field_name} contains an unsupported genre."
            )

        if canonical_genre not in seen:

            seen.add(canonical_genre)

            result.append(canonical_genre)

    return tuple(result)


# ============================================================
# 08. KEYWORD NORMALIZATION
# ============================================================

def normalize_keywords(
    keywords: Any,
) -> tuple[str, ...]:
    """Normalize and deduplicate movie preference keywords."""

    if not isinstance(keywords, (list, tuple)):
        raise ValueError(
            "Keywords must be a list or tuple."
        )

    if len(keywords) > MAX_KEYWORDS:
        raise ValueError(
            "Too many keywords were supplied."
        )

    result = []

    seen = set()

    for keyword in keywords:

        normalized = validate_text(
            keyword,
            "Keyword",
            MAX_KEYWORD_LENGTH,
        )

        normalized = " ".join(
            normalized.split()
        ).casefold()

        if normalized not in seen:

            seen.add(normalized)

            result.append(normalized)

    return tuple(result)


# ============================================================
# 09. MOVIE IDENTIFIER NORMALIZATION
# ============================================================

def normalize_movie_ids(
    movie_ids: Any,
) -> tuple[int, ...]:
    """Validate and deduplicate positive movie identifiers."""

    if not isinstance(movie_ids, (list, tuple)):
        raise ValueError(
            "Movie identifiers must be a list or tuple."
        )

    if len(movie_ids) > MAX_RECOMMENDATION_LIMIT:
        raise ValueError(
            "Too many movie identifiers were supplied."
        )

    result = []

    seen = set()

    for movie_id in movie_ids:

        normalized = validate_integer(
            movie_id,
            "Movie identifier",
            minimum=1,
        )

        if normalized not in seen:

            seen.add(normalized)

            result.append(normalized)

    return tuple(result)


# ============================================================
# 10. DATETIME VALIDATION
# ============================================================

def validate_datetime(
    value: Any,
    field_name: str,
) -> str:
    """Validate an ISO 8601 timestamp and normalize it to UTC."""

    normalized = validate_text(
        value,
        field_name,
    )

    try:
        parsed = datetime.fromisoformat(
            normalized
        )

        if parsed.tzinfo is None:
            raise ValueError(
                "Timezone information is required."
            )

        return parsed.astimezone(
            timezone.utc
        ).isoformat()

    except (ValueError, OverflowError):
        raise ValueError(
            f"{field_name} must be a valid timezone-aware timestamp."
        ) from None


def utc_now() -> str:
    """Return the current UTC timestamp in ISO 8601 format."""

    return datetime.now(
        timezone.utc
    ).isoformat()


# ============================================================
# 11. DICTIONARY VALIDATION
# ============================================================

def validate_mapping(
    data: Any,
    allowed_fields: set[str],
    required_fields: set[str] | None = None,
) -> dict[str, Any]:
    """Validate the fields of a structured response."""

    if not isinstance(data, dict):
        raise ValueError(
            "Structured data must be a dictionary."
        )

    if any(
        not isinstance(key, str)
        for key in data
    ):
        raise ValueError(
            "Structured data must use string keys."
        )

    unexpected_fields = (
        set(data) - allowed_fields
    )

    if unexpected_fields:
        raise ValueError(
            "Structured data contains unexpected fields."
        )

    if required_fields is not None:

        missing_fields = (
            required_fields - set(data)
        )

        if missing_fields:
            raise ValueError(
                "Structured data is missing required fields."
            )

    return data.copy()


# ============================================================
# 12. TOKEN USAGE MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class GeminiTokenUsage:
    """Represent token usage reported for an AI generation."""

    input_tokens: int = 0

    output_tokens: int = 0

    total_tokens: int = 0

    def __post_init__(self) -> None:

        for field_name in (
            "input_tokens",
            "output_tokens",
            "total_tokens",
        ):

            validate_integer(
                getattr(self, field_name),
                field_name,
                minimum=0,
            )

        if self.total_tokens < (
            self.input_tokens + self.output_tokens
        ):
            raise ValueError(
                "Total tokens cannot be lower than "
                "input and output tokens combined."
            )

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "GeminiTokenUsage":
        """Create token usage from a dictionary."""

        validated = validate_mapping(
            data,
            allowed_fields={
                "input_tokens",
                "output_tokens",
                "total_tokens",
            },
            required_fields={
                "input_tokens",
                "output_tokens",
                "total_tokens",
            },
        )

        return cls(**validated)

    def to_dict(self) -> dict[str, int]:
        """Convert token usage to a dictionary."""

        return asdict(self)


# ============================================================
# 13. GENERATION METADATA MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class GeminiGenerationMetadata:
    """Describe the provenance of an AI-generated response."""

    model: str

    generated_at: str

    language: str = DEFAULT_LANGUAGE

    source: str = "gemini"

    usage: GeminiTokenUsage | None = None

    def __post_init__(self) -> None:

        model = validate_text(
            self.model,
            "Model",
            max_length=200,
        )

        if any(
            character.isspace()
            for character in model
        ):
            raise ValueError(
                "Model must not contain whitespace."
            )

        object.__setattr__(
            self,
            "model",
            model,
        )

        object.__setattr__(
            self,
            "generated_at",
            validate_datetime(
                self.generated_at,
                "Generation timestamp",
            ),
        )

        object.__setattr__(
            self,
            "language",
            validate_text(
                self.language,
                "Language",
                max_length=35,
            ),
        )

        object.__setattr__(
            self,
            "source",
            validate_choice(
                self.source,
                "Generation source",
                SUPPORTED_GENERATION_SOURCES,
            ),
        )

        if (
            self.usage is not None
            and not isinstance(
                self.usage,
                GeminiTokenUsage,
            )
        ):
            raise ValueError(
                "Usage must be a GeminiTokenUsage instance."
            )

    @property
    def is_cached(self) -> bool:
        """Indicate whether the response came from cache."""

        return self.source == "cache"

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "GeminiGenerationMetadata":
        """Create generation metadata from a dictionary."""

        validated = validate_mapping(
            data,
            allowed_fields={
                "model",
                "generated_at",
                "language",
                "source",
                "usage",
            },
            required_fields={
                "model",
                "generated_at",
            },
        )

        usage = validated.get("usage")

        if usage is not None:

            validated["usage"] = (
                GeminiTokenUsage.from_dict(usage)
            )

        return cls(**validated)

    def to_dict(self) -> dict[str, Any]:
        """Convert generation metadata to a dictionary."""

        return asdict(self)


# ============================================================
# 14. MOVIE PREFERENCE MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class MoviePreferences:
    """Represent structured movie discovery preferences."""

    genres: tuple[str, ...] = ()

    excluded_genres: tuple[str, ...] = ()

    title: str | None = None

    year_from: int | None = None

    year_to: int | None = None

    min_rating: float | None = None

    min_votes: int = 0

    keywords: tuple[str, ...] = ()

    sort_by: str = "popularity"

    limit: int = DEFAULT_RECOMMENDATION_LIMIT

    spoiler_free: bool = True

    def __post_init__(self) -> None:

        genres = normalize_genres(
            self.genres,
        )

        excluded_genres = normalize_genres(
            self.excluded_genres,
            field_name="excluded_genres",
        )

        if set(genres).intersection(
            excluded_genres
        ):
            raise ValueError(
                "Included and excluded genres cannot overlap."
            )

        object.__setattr__(
            self,
            "genres",
            genres,
        )

        object.__setattr__(
            self,
            "excluded_genres",
            excluded_genres,
        )

        object.__setattr__(
            self,
            "title",
            validate_optional_text(
                self.title,
                "Movie title",
                MAX_MOVIE_TITLE_LENGTH,
            ),
        )

        year_from = validate_optional_integer(
            self.year_from,
            "Starting release year",
            minimum=MIN_RELEASE_YEAR,
            maximum=MAX_RELEASE_YEAR,
        )

        year_to = validate_optional_integer(
            self.year_to,
            "Ending release year",
            minimum=MIN_RELEASE_YEAR,
            maximum=MAX_RELEASE_YEAR,
        )

        if (
            year_from is not None
            and year_to is not None
            and year_from > year_to
        ):
            raise ValueError(
                "Starting year cannot exceed ending year."
            )

        object.__setattr__(
            self,
            "year_from",
            year_from,
        )

        object.__setattr__(
            self,
            "year_to",
            year_to,
        )

        object.__setattr__(
            self,
            "min_rating",
            validate_optional_number(
                self.min_rating,
                "Minimum rating",
                minimum=MIN_MOVIE_RATING,
                maximum=MAX_MOVIE_RATING,
            ),
        )

        validate_integer(
            self.min_votes,
            "Minimum votes",
            minimum=0,
        )

        object.__setattr__(
            self,
            "keywords",
            normalize_keywords(
                self.keywords,
            ),
        )

        object.__setattr__(
            self,
            "sort_by",
            validate_choice(
                self.sort_by,
                "Sort option",
                SUPPORTED_SORT_OPTIONS,
            ),
        )

        validate_integer(
            self.limit,
            "Recommendation limit",
            minimum=1,
            maximum=MAX_RECOMMENDATION_LIMIT,
        )

        validate_boolean(
            self.spoiler_free,
            "Spoiler-free preference",
        )

    @property
    def has_filters(self) -> bool:
        """Indicate whether movie discovery filters are present."""

        return bool(
            self.genres
            or self.excluded_genres
            or self.title is not None
            or self.year_from is not None
            or self.year_to is not None
            or self.min_rating is not None
            or self.min_votes > 0
            or self.keywords
        )

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "MoviePreferences":
        """Create preferences from structured AI output."""

        validated = validate_mapping(
            data,
            allowed_fields={
                "genres",
                "excluded_genres",
                "title",
                "year_from",
                "year_to",
                "min_rating",
                "min_votes",
                "keywords",
                "sort_by",
                "limit",
                "spoiler_free",
            },
        )

        return cls(**validated)

    def to_dict(self) -> dict[str, Any]:
        """Convert preferences to JSON-compatible data."""

        result = asdict(self)

        result["genres"] = list(
            self.genres
        )

        result["excluded_genres"] = list(
            self.excluded_genres
        )

        result["keywords"] = list(
            self.keywords
        )

        return result


# ============================================================
# 15. MOVIE SYNOPSIS MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class GeneratedMovieSynopsis:
    """Represent an AI-generated movie synopsis."""

    movie_id: int

    title: str

    synopsis: str

    metadata: GeminiGenerationMetadata

    release_year: int | None = None

    spoiler_free: bool = True

    def __post_init__(self) -> None:

        validate_integer(
            self.movie_id,
            "Movie identifier",
            minimum=1,
        )

        object.__setattr__(
            self,
            "title",
            validate_text(
                self.title,
                "Movie title",
                MAX_MOVIE_TITLE_LENGTH,
            ),
        )

        object.__setattr__(
            self,
            "synopsis",
            validate_text(
                self.synopsis,
                "Synopsis",
                MAX_SYNOPSIS_LENGTH,
            ),
        )

        validate_optional_integer(
            self.release_year,
            "Release year",
            minimum=MIN_RELEASE_YEAR,
            maximum=MAX_RELEASE_YEAR,
        )

        validate_boolean(
            self.spoiler_free,
            "Spoiler-free preference",
        )

        if not isinstance(
            self.metadata,
            GeminiGenerationMetadata,
        ):
            raise ValueError(
                "Generation metadata is required."
            )

    @property
    def ai_generated(self) -> bool:
        """Identify the synopsis as AI-generated content."""

        return True

    @property
    def factual_verification(self) -> str:
        """Identify the factual verification status."""

        return "unverified"

    @property
    def is_cached(self) -> bool:
        """Indicate whether the synopsis came from cache."""

        return self.metadata.is_cached

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "GeneratedMovieSynopsis":
        """Create a movie synopsis from a dictionary."""

        validated = validate_mapping(
            data,
            allowed_fields={
                "movie_id",
                "title",
                "synopsis",
                "metadata",
                "release_year",
                "spoiler_free",
            },
            required_fields={
                "movie_id",
                "title",
                "synopsis",
                "metadata",
            },
        )

        validated["metadata"] = (
            GeminiGenerationMetadata.from_dict(
                validated["metadata"]
            )
        )

        return cls(**validated)

    def to_dict(self) -> dict[str, Any]:
        """Convert the generated synopsis to a dictionary."""

        result = asdict(self)

        return result


# ============================================================
# 16. RECOMMENDATION EXPLANATION MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class RecommendationExplanation:
    """Represent an AI-generated recommendation explanation."""

    movie_id: int

    title: str

    explanation: str

    metadata: GeminiGenerationMetadata

    recommendation_type: str = "hybrid"

    matching_genres: tuple[str, ...] = ()

    def __post_init__(self) -> None:

        validate_integer(
            self.movie_id,
            "Movie identifier",
            minimum=1,
        )

        object.__setattr__(
            self,
            "title",
            validate_text(
                self.title,
                "Movie title",
                MAX_MOVIE_TITLE_LENGTH,
            ),
        )

        object.__setattr__(
            self,
            "explanation",
            validate_text(
                self.explanation,
                "Recommendation explanation",
                MAX_EXPLANATION_LENGTH,
            ),
        )

        object.__setattr__(
            self,
            "recommendation_type",
            validate_choice(
                self.recommendation_type,
                "Recommendation type",
                (
                    "hybrid",
                    "popularity",
                    "content_based",
                    "collaborative",
                    "unavailable",
                ),
            ),
        )

        object.__setattr__(
            self,
            "matching_genres",
            normalize_genres(
                self.matching_genres,
                field_name="matching_genres",
            ),
        )

        if not isinstance(
            self.metadata,
            GeminiGenerationMetadata,
        ):
            raise ValueError(
                "Generation metadata is required."
            )

    @property
    def ai_generated(self) -> bool:
        """Identify the explanation as AI-generated content."""

        return True

    @property
    def is_cached(self) -> bool:
        """Indicate whether the explanation came from cache."""

        return self.metadata.is_cached

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "RecommendationExplanation":
        """Create a recommendation explanation from a dictionary."""

        validated = validate_mapping(
            data,
            allowed_fields={
                "movie_id",
                "title",
                "explanation",
                "metadata",
                "recommendation_type",
                "matching_genres",
            },
            required_fields={
                "movie_id",
                "title",
                "explanation",
                "metadata",
            },
        )

        validated["metadata"] = (
            GeminiGenerationMetadata.from_dict(
                validated["metadata"]
            )
        )

        return cls(**validated)

    def to_dict(self) -> dict[str, Any]:
        """Convert the explanation to JSON-compatible data."""

        result = asdict(self)

        result["matching_genres"] = list(
            self.matching_genres
        )

        return result


# ============================================================
# 17. ASSISTANT RESPONSE MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class MovieAssistantResponse:
    """Represent a structured movie assistant response."""

    query: str

    answer: str

    intent: str

    metadata: GeminiGenerationMetadata

    preferences: MoviePreferences | None = None

    recommended_movie_ids: tuple[int, ...] = ()

    requires_clarification: bool = False

    clarification_question: str | None = None

    def __post_init__(self) -> None:

        object.__setattr__(
            self,
            "query",
            validate_text(
                self.query,
                "User query",
                MAX_QUERY_LENGTH,
            ),
        )

        object.__setattr__(
            self,
            "answer",
            validate_text(
                self.answer,
                "Assistant answer",
                MAX_ASSISTANT_RESPONSE_LENGTH,
            ),
        )

        object.__setattr__(
            self,
            "intent",
            validate_choice(
                self.intent,
                "Assistant intent",
                SUPPORTED_ASSISTANT_INTENTS,
            ),
        )

        if not isinstance(
            self.metadata,
            GeminiGenerationMetadata,
        ):
            raise ValueError(
                "Generation metadata is required."
            )

        if (
            self.preferences is not None
            and not isinstance(
                self.preferences,
                MoviePreferences,
            )
        ):
            raise ValueError(
                "Preferences must be a MoviePreferences instance."
            )

        object.__setattr__(
            self,
            "recommended_movie_ids",
            normalize_movie_ids(
                self.recommended_movie_ids
            ),
        )

        validate_boolean(
            self.requires_clarification,
            "Clarification requirement",
        )

        question = validate_optional_text(
            self.clarification_question,
            "Clarification question",
            MAX_QUERY_LENGTH,
        )

        if (
            self.requires_clarification
            and question is None
        ):
            raise ValueError(
                "A clarification question is required."
            )

        if (
            not self.requires_clarification
            and question is not None
        ):
            raise ValueError(
                "A clarification question is not expected."
            )

        object.__setattr__(
            self,
            "clarification_question",
            question,
        )

    @property
    def ai_generated(self) -> bool:
        """Identify the answer as AI-generated content."""

        return True

    @property
    def is_cached(self) -> bool:
        """Indicate whether the answer came from cache."""

        return self.metadata.is_cached

    @property
    def has_recommendations(self) -> bool:
        """Indicate whether movie recommendations are present."""

        return bool(
            self.recommended_movie_ids
        )

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "MovieAssistantResponse":
        """Create an assistant response from a dictionary."""

        validated = validate_mapping(
            data,
            allowed_fields={
                "query",
                "answer",
                "intent",
                "metadata",
                "preferences",
                "recommended_movie_ids",
                "requires_clarification",
                "clarification_question",
            },
            required_fields={
                "query",
                "answer",
                "intent",
                "metadata",
            },
        )

        validated["metadata"] = (
            GeminiGenerationMetadata.from_dict(
                validated["metadata"]
            )
        )

        preferences = validated.get(
            "preferences"
        )

        if preferences is not None:

            validated["preferences"] = (
                MoviePreferences.from_dict(
                    preferences
                )
            )

        return cls(**validated)

    def to_dict(self) -> dict[str, Any]:
        """Convert the assistant response to JSON-compatible data."""

        result = asdict(self)

        result["recommended_movie_ids"] = list(
            self.recommended_movie_ids
        )

        result["preferences"] = (
            self.preferences.to_dict()
            if self.preferences is not None
            else None
        )

        return result
