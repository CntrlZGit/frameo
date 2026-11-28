
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Movie catalog endpoints for the Frameo API."""

from frameo.api.schemas.common import (
    MAX_SQLITE_INTEGER,
    MAX_PAGINATION_OFFSET,
)

from collections.abc import Callable

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from pydantic import ValidationError

from frameo.api.config import APIConfig

from frameo.api.dependencies import (
    APIConfigDependency,
    MovieRepositoryDependency,
)

from frameo.api.schemas.common import (
    PaginationMetadata,
    SortOption,
)

from frameo.api.schemas.movies import (
    CatalogStatsResponse,
    GenreListResponse,
    GenreResponse,
    MovieDetailResponse,
    MovieListResponse,
    MovieResponse,
    MovieSearchParams,
    PopularMovieParams,
    RatingDistributionItem,
    RatingDistributionResponse,
    TopRatedMovieParams,
)

from frameo.storage.repository import MovieRepository


# ============================================================
# 01. ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/movies",
    tags=["Movies"],
)


# ============================================================
# 02. QUERY PARAMETER TYPES
# ============================================================

MovieIdentifier = Annotated[
    int,
    Path(
        gt=0,
        le=MAX_SQLITE_INTEGER,
        description="MovieLens movie identifier.",
    ),
]

LimitQuery = Annotated[
    int | None,
    Query(ge=1, le=100),
]

OffsetQuery = Annotated[
    int,
    Query(ge=0, le=MAX_PAGINATION_OFFSET),
]

GenreQuery = Annotated[
    str | None,
    Query(min_length=1, max_length=100),
]

TitleQuery = Annotated[
    str | None,
    Query(min_length=1, max_length=500),
]

YearQuery = Annotated[
    int | None,
    Query(ge=1800, le=2100),
]

RatingQuery = Annotated[
    float | None,
    Query(ge=0.5, le=5.0, allow_inf_nan=False),
]

MinimumVotesQuery = Annotated[
    int,
    Query(ge=0, le=MAX_SQLITE_INTEGER),
]


# ============================================================
# 03. PAGINATION VALIDATION
# ============================================================

def resolve_page_size(
    limit: int | None,
    config: APIConfig,
) -> int:
    """Resolve and validate the configured page size."""

    effective_limit = (
        config.default_page_size
        if limit is None
        else limit
    )

    if effective_limit > config.max_page_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Page size cannot exceed "
                f"{config.max_page_size}."
            ),
        )

    return effective_limit


# ============================================================
# 04. PAGINATED MOVIE RESPONSE BUILDER
# ============================================================

def build_movie_page(
    fetch_movies: Callable[..., list[dict]],
    parameters: dict,
) -> MovieListResponse:
    """Fetch a movie page and determine whether more results exist."""

    limit = parameters["limit"]
    offset = parameters["offset"]

    raw_movies = fetch_movies(**parameters)

    has_more = False

    if len(raw_movies) == limit:

        next_page_parameters = {
            **parameters,
            "limit": 1,
            "offset": offset + limit,
        }

        has_more = bool(
            fetch_movies(**next_page_parameters)
        )

    movies = [
        MovieResponse.model_validate(movie)
        for movie in raw_movies
    ]

    return MovieListResponse(
        items=movies,
        pagination=PaginationMetadata(
            limit=limit,
            offset=offset,
            returned_count=len(movies),
            has_more=has_more,
        ),
    )


# ============================================================
# 05. MOVIE EXISTENCE VALIDATION
# ============================================================

def require_movie(
    movie_id: int,
    repository: MovieRepository,
) -> dict:
    """Retrieve a movie or raise an HTTP 404 response."""

    movie = repository.get_movie_by_id(movie_id)

    if movie is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie not found.",
        )

    return movie


# ============================================================
# 06. REQUEST VALIDATION ERROR HANDLING
# ============================================================

def raise_invalid_parameters(
    error: ValidationError,
) -> None:
    """Convert schema validation failures into public HTTP errors."""

    details = [
        {
            "loc": ["query", *item["loc"]],
            "msg": item["msg"],
            "type": item["type"],
        }
        for item in error.errors(
            include_url=False,
            include_context=False,
            include_input=False,
        )
    ]

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=details,
    ) from error


# ============================================================
# 07. MOVIE SEARCH ENDPOINT
# ============================================================

@router.get(
    "",
    response_model=MovieListResponse,
    summary="Search movies",
    description=(
        "Search the MovieLens catalog using title, genre, "
        "release year, rating, and popularity filters."
    ),
)
def search_movies(
    repository: MovieRepositoryDependency,
    config: APIConfigDependency,
    title: TitleQuery = None,
    genre: GenreQuery = None,
    year_from: YearQuery = None,
    year_to: YearQuery = None,
    min_rating: RatingQuery = None,
    min_votes: MinimumVotesQuery = 0,
    sort_by: SortOption = "title",
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> MovieListResponse:
    """Return a filtered and paginated movie collection."""

    effective_limit = resolve_page_size(
        limit=limit,
        config=config,
    )

    try:
        parameters = MovieSearchParams(
            title=title,
            genre=genre,
            year_from=year_from,
            year_to=year_to,
            min_rating=min_rating,
            min_votes=min_votes,
            sort_by=sort_by,
            limit=effective_limit,
            offset=offset,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    return build_movie_page(
        fetch_movies=repository.search_movies,
        parameters=parameters.to_repository_kwargs(),
    )


# ============================================================
# 08. POPULAR MOVIES ENDPOINT
# ============================================================

@router.get(
    "/popular",
    response_model=MovieListResponse,
    summary="Get popular movies",
    description=(
        "Return movies ordered by historical MovieLens rating count."
    ),
)
def get_popular_movies(
    repository: MovieRepositoryDependency,
    config: APIConfigDependency,
    genre: GenreQuery = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> MovieListResponse:
    """Return a paginated collection of popular movies."""

    effective_limit = resolve_page_size(
        limit=limit,
        config=config,
    )

    try:
        parameters = PopularMovieParams(
            genre=genre,
            limit=effective_limit,
            offset=offset,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    return build_movie_page(
        fetch_movies=repository.get_popular_movies,
        parameters=parameters.model_dump(),
    )


# ============================================================
# 09. TOP-RATED MOVIES ENDPOINT
# ============================================================

@router.get(
    "/top-rated",
    response_model=MovieListResponse,
    summary="Get top-rated movies",
    description=(
        "Return the highest-rated movies that meet "
        "the minimum rating count."
    ),
)
def get_top_rated_movies(
    repository: MovieRepositoryDependency,
    config: APIConfigDependency,
    genre: GenreQuery = None,
    min_votes: MinimumVotesQuery = 50,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> MovieListResponse:
    """Return a paginated collection of top-rated movies."""

    effective_limit = resolve_page_size(
        limit=limit,
        config=config,
    )

    try:
        parameters = TopRatedMovieParams(
            genre=genre,
            min_votes=min_votes,
            limit=effective_limit,
            offset=offset,
        )

    except ValidationError as error:
        raise_invalid_parameters(error)

    return build_movie_page(
        fetch_movies=repository.get_top_rated_movies,
        parameters=parameters.model_dump(),
    )


# ============================================================
# 10. MOVIE GENRES ENDPOINT
# ============================================================

@router.get(
    "/genres",
    response_model=GenreListResponse,
    summary="Get movie genres",
    description=(
        "Return all available catalog genres "
        "and their associated movie counts."
    ),
)
def get_genres(
    repository: MovieRepositoryDependency,
) -> GenreListResponse:
    """Return the available movie genres."""

    raw_genres = repository.get_genres()

    genres = [
        GenreResponse.model_validate(genre)
        for genre in raw_genres
    ]

    return GenreListResponse(
        items=genres,
        count=len(genres),
    )


# ============================================================
# 11. CATALOG STATISTICS ENDPOINT
# ============================================================

@router.get(
    "/stats",
    response_model=CatalogStatsResponse,
    summary="Get catalog statistics",
    description=(
        "Return aggregate statistics for movies, historical "
        "MovieLens users, genres, ratings, and tags."
    ),
)
def get_catalog_stats(
    repository: MovieRepositoryDependency,
) -> CatalogStatsResponse:
    """Return general MovieLens catalog statistics."""

    return CatalogStatsResponse.model_validate(
        repository.get_catalog_stats()
    )


# ============================================================
# 12. MOVIE DETAILS ENDPOINT
# ============================================================

@router.get(
    "/{movie_id}",
    response_model=MovieDetailResponse,
    summary="Get movie details",
    description=(
        "Return detailed catalog information and "
        "aggregated tags for a specific movie."
    ),
    responses={
        404: {
            "description": "Movie not found.",
        },
    },
)
def get_movie_details(
    movie_id: MovieIdentifier,
    repository: MovieRepositoryDependency,
) -> MovieDetailResponse:
    """Return the requested movie and its catalog tags."""

    movie = require_movie(
        movie_id=movie_id,
        repository=repository,
    )

    return MovieDetailResponse.model_validate(movie)


# ============================================================
# 13. MOVIE RATING DISTRIBUTION ENDPOINT
# ============================================================

@router.get(
    "/{movie_id}/ratings",
    response_model=RatingDistributionResponse,
    summary="Get movie rating distribution",
    description=(
        "Return the frequency of each MovieLens rating "
        "from 0.5 to 5.0 stars for a specific movie."
    ),
    responses={
        404: {
            "description": "Movie not found.",
        },
    },
)
def get_movie_rating_distribution(
    movie_id: MovieIdentifier,
    repository: MovieRepositoryDependency,
) -> RatingDistributionResponse:
    """Return the complete rating distribution for a movie."""

    require_movie(
        movie_id=movie_id,
        repository=repository,
    )

    raw_distribution = repository.get_rating_distribution(
        movie_id=movie_id
    )

    distribution = [
        RatingDistributionItem.model_validate(item)
        for item in raw_distribution
    ]

    return RatingDistributionResponse(
        items=distribution,
        count=len(distribution),
    )
