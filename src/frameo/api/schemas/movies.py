
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Pydantic schemas for movie catalog requests and responses."""

from typing import Annotated, Self

from pydantic import Field, model_validator

from frameo.api.schemas.common import (
    APIRequest,
    APIResponse,
    CollectionResponse,
    MovieRating,
    NonNegativeInteger,
    PaginationOffset,
    PageSize,
    PaginatedResponse,
    PositiveInteger,
    SortOption,
)


# ============================================================
# 01. MOVIE TYPE DEFINITIONS
# ============================================================

ReleaseYear = Annotated[
    int,
    Field(strict=True, ge=1800, le=2100),
]

IMDbIdentifier = Annotated[
    str,
    Field(pattern=r"^tt[0-9]{7,}$"),
]

GenreName = Annotated[
    str,
    Field(min_length=1, max_length=100),
]


# ============================================================
# 02. MOVIE RESPONSE
# ============================================================

class MovieResponse(APIResponse):
    """Represent a movie from the MovieLens catalog."""

    movie_id: PositiveInteger

    title: str = Field(
        min_length=1,
        description="Normalized movie title.",
    )

    original_title: str = Field(
        min_length=1,
        description="Original MovieLens title.",
    )

    release_year: ReleaseYear | None = None

    genres: list[GenreName] = Field(
        default_factory=list
    )

    imdb_id: IMDbIdentifier | None = None

    tmdb_id: PositiveInteger | None = None

    average_rating: MovieRating | None = None

    rating_count: NonNegativeInteger = 0

    @model_validator(mode="after")
    def validate_rating_summary(self) -> Self:
        """Ensure rating averages and counts are consistent."""

        if self.rating_count == 0 and self.average_rating is not None:
            raise ValueError(
                "An unrated movie cannot have an average rating."
            )

        if self.rating_count > 0 and self.average_rating is None:
            raise ValueError(
                "A rated movie must have an average rating."
            )

        return self


# ============================================================
# 03. MOVIE TAG RESPONSE
# ============================================================

class MovieTagResponse(APIResponse):
    """Represent an aggregated MovieLens tag."""

    tag: str = Field(min_length=1)

    frequency: PositiveInteger


# ============================================================
# 04. MOVIE DETAIL RESPONSE
# ============================================================

class MovieDetailResponse(MovieResponse):
    """Represent detailed movie information and catalog tags."""

    tags: list[MovieTagResponse] = Field(
        default_factory=list
    )


# ============================================================
# 05. MOVIE SEARCH PARAMETERS
# ============================================================

class MovieSearchParams(APIRequest):
    """Validate catalog search filters and sorting parameters."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
        description="Partial movie title to search for.",
    )

    genre: GenreName | None = Field(
        default=None,
        description="Filter movies by genre.",
    )

    year_from: ReleaseYear | None = Field(
        default=None,
        description="Minimum release year.",
    )

    year_to: ReleaseYear | None = Field(
        default=None,
        description="Maximum release year.",
    )

    min_rating: MovieRating | None = Field(
        default=None,
        description="Minimum average MovieLens rating.",
    )

    min_votes: NonNegativeInteger = Field(
        default=0,
        description="Minimum number of movie ratings.",
    )

    sort_by: SortOption = Field(
        default="title",
        description="Movie result sorting strategy.",
    )

    limit: PageSize = 20

    offset: PaginationOffset = 0

    @model_validator(mode="after")
    def validate_year_range(self) -> Self:
        """Ensure the requested release year range is valid."""

        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError(
                "The minimum release year cannot exceed "
                "the maximum release year."
            )

        return self

    def to_repository_kwargs(self) -> dict:
        """Return arguments compatible with MovieRepository."""

        return self.model_dump()


# ============================================================
# 06. POPULAR MOVIE PARAMETERS
# ============================================================

class PopularMovieParams(APIRequest):
    """Validate popular movie request parameters."""

    genre: GenreName | None = None

    limit: PageSize = 20

    offset: PaginationOffset = 0


# ============================================================
# 07. TOP-RATED MOVIE PARAMETERS
# ============================================================

class TopRatedMovieParams(PopularMovieParams):
    """Validate top-rated movie request parameters."""

    min_votes: NonNegativeInteger = Field(
        default=50,
        description="Minimum number of ratings required.",
    )


# ============================================================
# 08. PAGINATED MOVIE RESPONSE
# ============================================================

class MovieListResponse(PaginatedResponse[MovieResponse]):
    """Represent a paginated collection of movies."""


# ============================================================
# 09. GENRE RESPONSE
# ============================================================

class GenreResponse(APIResponse):
    """Represent a catalog genre and its associated movie count."""

    genre_id: PositiveInteger

    name: GenreName

    movie_count: NonNegativeInteger


# ============================================================
# 10. GENRE COLLECTION RESPONSE
# ============================================================

class GenreListResponse(CollectionResponse[GenreResponse]):
    """Represent the available catalog genres."""


# ============================================================
# 11. CATALOG STATISTICS RESPONSE
# ============================================================

class CatalogStatsResponse(APIResponse):
    """Represent aggregate statistics for the MovieLens catalog."""

    total_movies: NonNegativeInteger

    total_users: NonNegativeInteger = Field(
        description=(
            "Number of historical MovieLens users. "
            "Does not represent registered Frameo accounts."
        ),
    )

    total_genres: NonNegativeInteger

    total_ratings: NonNegativeInteger

    total_tags: NonNegativeInteger

    average_rating: MovieRating | None = None

    oldest_release_year: ReleaseYear | None = None

    newest_release_year: ReleaseYear | None = None

    movies_without_release_year: NonNegativeInteger

    links_without_tmdb_id: NonNegativeInteger

    @model_validator(mode="after")
    def validate_catalog_statistics(self) -> Self:
        """Ensure aggregate catalog statistics are consistent."""

        if self.movies_without_release_year > self.total_movies:
            raise ValueError(
                "Missing release years cannot exceed the movie count."
            )

        if self.links_without_tmdb_id > self.total_movies:
            raise ValueError(
                "Missing TMDB identifiers cannot exceed the movie count."
            )

        if (
            self.oldest_release_year is not None
            and self.newest_release_year is not None
            and self.oldest_release_year > self.newest_release_year
        ):
            raise ValueError(
                "Catalog release year boundaries are inconsistent."
            )

        if self.total_ratings == 0 and self.average_rating is not None:
            raise ValueError(
                "A catalog without ratings cannot have an average rating."
            )

        if self.total_ratings > 0 and self.average_rating is None:
            raise ValueError(
                "A rated catalog must have an average rating."
            )

        return self



# ============================================================
# 12. RATING DISTRIBUTION RESPONSE
# ============================================================

class RatingDistributionItem(APIResponse):
    """Represent the frequency of a MovieLens rating value."""

    rating: MovieRating

    frequency: NonNegativeInteger

    @model_validator(mode="after")
    def validate_rating_increment(self) -> Self:
        """Ensure ratings use valid MovieLens half-star increments."""

        if not (self.rating * 2).is_integer():
            raise ValueError(
                "Rating values must use half-star increments."
            )

        return self


class RatingDistributionResponse(
    CollectionResponse[RatingDistributionItem]
):
    """Represent the complete rating distribution of a movie."""

    @model_validator(mode="after")
    def validate_rating_distribution(self) -> Self:
        """Ensure distribution values are unique and ordered."""

        ratings = [
            item.rating
            for item in self.items
        ]

        expected_ratings = [
            index / 2
            for index in range(1, 11)
        ]

        if ratings != expected_ratings:
            raise ValueError(
                "Rating distribution must contain all ten "
                "MovieLens rating values in ascending order."
            )

        return self

    @property
    def total_ratings(self) -> int:
        """Calculate the total number of ratings for the movie."""

        return sum(
            item.frequency
            for item in self.items
        )
