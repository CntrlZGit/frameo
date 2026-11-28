
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Shared Pydantic schemas for the Frameo API."""

from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ============================================================
# 01. SHARED TYPE DEFINITIONS
# ============================================================

ItemType = TypeVar("ItemType")

MAX_SQLITE_INTEGER = 2**63 - 1

MAX_PAGINATION_OFFSET = 100_000

PositiveInteger = Annotated[
    int,
    Field(strict=True, gt=0, le=MAX_SQLITE_INTEGER),
]

NonNegativeInteger = Annotated[
    int,
    Field(strict=True, ge=0, le=MAX_SQLITE_INTEGER),
]

PageSize = Annotated[
    int,
    Field(strict=True, ge=1, le=100),
]

PaginationOffset = Annotated[
    int,
    Field(strict=True, ge=0, le=MAX_PAGINATION_OFFSET),
]

MovieRating = Annotated[
    float,
    Field(strict=True, ge=0.5, le=5.0, allow_inf_nan=False),
]

NormalizedScore = Annotated[
    float,
    Field(strict=True, ge=0.0, le=1.0, allow_inf_nan=False),
]

ApplicationEnvironment = Literal[
    "development",
    "testing",
    "production",
]

SortOption = Literal[
    "title",
    "newest",
    "oldest",
    "rating",
    "popularity",
]

ServiceStatus = Literal[
    "available",
    "unavailable",
    "disabled",
    "not_checked",
]


# ============================================================
# 02. BASE API SCHEMAS
# ============================================================

class APIRequest(BaseModel):
    """Base schema for incoming API request bodies."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
        allow_inf_nan=False,
    )


class APIResponse(BaseModel):
    """Base schema for outgoing API responses."""

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
        validate_default=True,
        allow_inf_nan=False,
    )


# ============================================================
# 03. PAGINATION REQUEST
# ============================================================

class PaginationParams(APIRequest):
    """Validate standard pagination parameters."""

    limit: PageSize = Field(
        default=20,
        description="Maximum number of items to return.",
    )

    offset: PaginationOffset = Field(
        default=0,
        description="Number of items to skip.",
    )


# ============================================================
# 04. PAGINATION RESPONSE METADATA
# ============================================================

class PaginationMetadata(APIResponse):
    """Describe the current page of a collection."""

    limit: PageSize

    offset: NonNegativeInteger

    returned_count: NonNegativeInteger

    has_more: bool

    @model_validator(mode="after")
    def validate_pagination(self) -> Self:
        """Ensure pagination metadata is internally consistent."""

        if self.returned_count > self.limit:
            raise ValueError(
                "Returned count cannot exceed the page size."
            )

        if self.has_more and self.returned_count < self.limit:
            raise ValueError(
                "A partial page cannot indicate additional results."
            )

        return self

    @property
    def next_offset(self) -> int | None:
        """Calculate the offset of the next available page."""

        if not self.has_more:
            return None

        return self.offset + self.limit


# ============================================================
# 05. GENERIC PAGINATED RESPONSE
# ============================================================

class PaginatedResponse(APIResponse, Generic[ItemType]):
    """Represent a paginated collection of API response items."""

    items: list[ItemType]

    pagination: PaginationMetadata

    @model_validator(mode="after")
    def validate_item_count(self) -> Self:
        """Ensure the item count matches pagination metadata."""

        if len(self.items) != self.pagination.returned_count:
            raise ValueError(
                "Item count does not match pagination metadata."
            )

        return self


# ============================================================
# 06. GENERIC COLLECTION RESPONSE
# ============================================================

class CollectionResponse(APIResponse, Generic[ItemType]):
    """Represent a non-paginated collection of items."""

    items: list[ItemType]

    count: NonNegativeInteger

    @model_validator(mode="after")
    def validate_item_count(self) -> Self:
        """Ensure the declared count matches the collection."""

        if len(self.items) != self.count:
            raise ValueError(
                "Declared count does not match the item collection."
            )

        return self


# ============================================================
# 07. APPLICATION INFORMATION RESPONSE
# ============================================================

class ApplicationInfoResponse(APIResponse):
    """Represent public application metadata."""

    name: str = Field(min_length=1)

    description: str = Field(min_length=1)

    version: str = Field(min_length=1)

    api_prefix: str = Field(min_length=1)

    message: str = Field(min_length=1)

    documentation: str | None = None


# ============================================================
# 08. SERVICE STATUS RESPONSE
# ============================================================

class ServiceStatusResponse(APIResponse):
    """Represent the operational status of an internal service."""

    name: str = Field(min_length=1)

    status: ServiceStatus

    message: str | None = None


# ============================================================
# 09. HEALTH CHECK RESPONSE
# ============================================================

class HealthResponse(APIResponse):
    """Represent application health and service availability."""

    status: Literal["healthy", "degraded", "unhealthy"]

    application: str = Field(min_length=1)

    version: str = Field(min_length=1)

    environment: ApplicationEnvironment

    services: list[ServiceStatusResponse] = Field(
        default_factory=list
    )


# ============================================================
# 10. VALIDATION ERROR DETAILS
# ============================================================

class ValidationErrorDetail(APIResponse):
    """Describe an individual request validation failure."""

    location: list[str | int] = Field(
        default_factory=list
    )

    message: str = Field(min_length=1)

    type: str = Field(min_length=1)


# ============================================================
# 11. STANDARD ERROR RESPONSE
# ============================================================

class ErrorResponse(APIResponse):
    """Represent a standardized API error without sensitive data."""

    code: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[a-z][a-z0-9_]*$",
    )

    message: str = Field(
        min_length=1,
        max_length=2000,
    )

    details: list[ValidationErrorDetail] = Field(
        default_factory=list
    )


# ============================================================
# 12. ERROR RESPONSE ENVELOPE
# ============================================================

class ErrorEnvelope(APIResponse):
    """Wrap API errors in a consistent response structure."""

    error: ErrorResponse
