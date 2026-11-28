
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Public API schemas for user accounts and personalization."""

from pydantic import (
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)

from typing import Annotated, Literal

from pydantic import (
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)

from frameo.api.schemas.common import (
    APIRequest,
    APIResponse,
    PositiveInteger,
    NonNegativeInteger,
    PaginationMetadata,
)

from frameo.api.schemas.movies import MovieResponse

from frameo.users.schemas import (
    UserPreferences,
    normalize_username,
    normalize_display_name,
    validate_rating,
)

from frameo.users.security import validate_password
from frameo.users.exceptions import UserValidationError


# 01. SHARED FIELD TYPES

Username = Annotated[
    str,
    StringConstraints(min_length=3, max_length=32),
]

DisplayName = Annotated[
    str,
    StringConstraints(min_length=1, max_length=80),
]

def preserve_password(value):
    """Preserve the original password without normalization."""

    if isinstance(value, SecretStr):
        return value

    if not isinstance(value, str):
        raise ValueError("Password must be a string.")

    return SecretStr(value)


Password = Annotated[
    SecretStr,
    Field(min_length=12, max_length=128),
    BeforeValidator(preserve_password),
]

GenreName = Annotated[
    str,
    StringConstraints(min_length=1, max_length=100),
]

ReleaseYear = Annotated[
    int,
    Field(strict=True, ge=1800, le=2100),
]

PersonalRating = Annotated[
    float,
    Field(strict=True, ge=0.5, le=5.0),
]

PersonalizationStrategy = Literal[
    "cold_start",
    "preference_based",
    "hybrid",
]


# 02. ACCOUNT REQUESTS

class CredentialRequest(APIRequest):
    """Preserve credentials exactly as provided."""

    model_config = ConfigDict(
        str_strip_whitespace=False,
    )

class UserRegistrationRequest(APIRequest):
    """Validate account registration data."""

    username: Username
    password: Password
    display_name: DisplayName

    @field_validator("username")
    @classmethod
    def validate_username(cls, value):
        try:
            return normalize_username(value)
        except UserValidationError as error:
            raise ValueError(str(error)) from None

    @field_validator("display_name")
    @classmethod
    def validate_name(cls, value):
        try:
            return normalize_display_name(value)
        except UserValidationError as error:
            raise ValueError(str(error)) from None

    @field_validator("password")
    @classmethod
    def validate_registration_password(cls, value):
        validate_password(value.get_secret_value())
        return value


class UserLoginRequest(APIRequest):
    """Validate authentication credentials."""

    username: Username
    password: Password


class UserProfileUpdateRequest(APIRequest):
    """Validate profile modifications."""

    display_name: DisplayName

    @field_validator("display_name")
    @classmethod
    def validate_name(cls, value):
        try:
            return normalize_display_name(value)
        except UserValidationError as error:
            raise ValueError(str(error)) from None


class UserPasswordChangeRequest(APIRequest):
    """Validate password change requests."""

    current_password: Password
    new_password: Password

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value):
        validate_password(value.get_secret_value())
        return value


class UserAccountDeletionRequest(APIRequest):
    """Require password confirmation before account deletion."""

    password: Password


# 03. ACCOUNT AND SESSION RESPONSES

class UserProfileResponse(APIResponse):
    """Public user information without credentials."""

    user_id: PositiveInteger
    username: Username
    display_name: DisplayName

    created_at: str
    updated_at: str
    is_active: bool


class UserSessionResponse(APIResponse):
    """Return a newly issued session to its owner."""

    user: UserProfileResponse

    token: Annotated[
        str,
        StringConstraints(
            pattern=r"^[A-Za-z0-9_-]{43}$",
        ),
    ]

    token_type: Literal["bearer"] = "bearer"
    expires_at: PositiveInteger


class UserOperationResponse(APIResponse):
    """Return the result of a user operation."""

    success: bool
    message: str


class UserSessionRevocationResponse(APIResponse):
    """Return the number of revoked sessions."""

    success: bool
    revoked_sessions: NonNegativeInteger


# 04. PERSONAL PREFERENCES

class UserPreferencesRequest(APIRequest):
    """Validate personal movie preferences."""

    favorite_genres: list[GenreName] = Field(
        default_factory=list,
        max_length=19,
    )

    excluded_genres: list[GenreName] = Field(
        default_factory=list,
        max_length=19,
    )

    year_from: ReleaseYear | None = None
    year_to: ReleaseYear | None = None
    min_rating: PersonalRating | None = None

    def to_domain_preferences(self) -> UserPreferences:
        """Convert the API request into domain preferences."""

        return UserPreferences(**self.model_dump())


class UserPreferencesResponse(APIResponse):
    """Return stored personal preferences."""

    favorite_genres: list[GenreName] = Field(
        default_factory=list,
    )

    excluded_genres: list[GenreName] = Field(
        default_factory=list,
    )

    year_from: ReleaseYear | None = None
    year_to: ReleaseYear | None = None
    min_rating: PersonalRating | None = None


# 05. PERSONAL RATINGS

class UserRatingRequest(APIRequest):
    """Validate a personal movie rating."""

    rating: PersonalRating

    @field_validator("rating")
    @classmethod
    def validate_half_star_rating(cls, value):
        try:
            return validate_rating(value)
        except UserValidationError as error:
            raise ValueError(str(error)) from None


class UserRatingResponse(APIResponse):
    """Return a stored personal movie rating."""

    user_id: PositiveInteger
    movie_id: PositiveInteger
    rating: PersonalRating
    created_at: str
    updated_at: str


class UserRatingListResponse(APIResponse):
    """Return a collection of personal movie ratings."""

    items: list[UserRatingResponse]
    count: NonNegativeInteger


# 06. FAVORITES AND WATCHLIST

class UserMovieEntryResponse(APIResponse):
    """Return an entry from a personal movie collection."""

    user_id: PositiveInteger
    movie_id: PositiveInteger
    created_at: str


class UserMovieListResponse(APIResponse):
    """Return a personal movie collection."""

    items: list[UserMovieEntryResponse]
    count: NonNegativeInteger


# 07. PERSONALIZED RECOMMENDATIONS

class PersonalizedMovieResponse(MovieResponse):
    """Return a movie with personalization information."""

    recommendation_type: Literal["popularity", "hybrid"]

    personalization_strategy: PersonalizationStrategy

    matching_preferred_genres: list[str] = Field(
        default_factory=list,
    )

    weighted_rating: float | None = Field(
        default=None,
        ge=0.5,
        le=5.0,
    )

    hybrid_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    predicted_rating: float | None = Field(
        default=None,
        ge=0.5,
        le=5.0,
    )

    recommendation_reason: str | None = None


class PersonalizedRecommendationResponse(APIResponse):
    """Return recommendations generated from a user profile."""

    user_id: PositiveInteger
    strategy: PersonalizationStrategy

    personal_rating_count: NonNegativeInteger
    preferences_applied: bool

    items: list[PersonalizedMovieResponse]
    pagination: PaginationMetadata
