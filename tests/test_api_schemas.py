
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for API schema validation and numeric boundaries."""

import pytest

from pydantic import TypeAdapter, ValidationError

from frameo.api.schemas.common import (
    MAX_SQLITE_INTEGER,
    MAX_PAGINATION_OFFSET,
    PositiveInteger,
    NonNegativeInteger,
    PaginationOffset,
    PaginationParams,
    PaginationMetadata,
)

from frameo.api.schemas.movies import MovieSearchParams

from frameo.api.schemas.recommendations import (
    MovieRatingInput,
    RatingProfile,
    CollaborativeRecommendationRequest,
    HybridRecommendationRequest,
)


# ============================================================
# 01. SHARED NUMERIC BOUNDARIES
# ============================================================

def test_valid_numeric_boundaries():
    assert TypeAdapter(PositiveInteger).validate_python(
        MAX_SQLITE_INTEGER
    ) == MAX_SQLITE_INTEGER

    assert TypeAdapter(NonNegativeInteger).validate_python(0) == 0

    assert TypeAdapter(PaginationOffset).validate_python(
        MAX_PAGINATION_OFFSET
    ) == MAX_PAGINATION_OFFSET


@pytest.mark.parametrize(
    ("schema", "value"),
    [
        (PositiveInteger, 0),
        (PositiveInteger, MAX_SQLITE_INTEGER + 1),
        (PositiveInteger, True),
        (NonNegativeInteger, -1),
        (NonNegativeInteger, MAX_SQLITE_INTEGER + 1),
        (PaginationOffset, MAX_PAGINATION_OFFSET + 1),
    ],
)
def test_invalid_numeric_boundaries(schema, value):
    with pytest.raises(ValidationError):
        TypeAdapter(schema).validate_python(value)


# ============================================================
# 02. PAGINATION VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "parameters",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"offset": MAX_PAGINATION_OFFSET + 1},
    ],
)
def test_invalid_pagination_parameters(parameters):
    with pytest.raises(ValidationError):
        PaginationParams(**parameters)


def test_pagination_metadata():
    metadata = PaginationMetadata(
        limit=5,
        offset=10,
        returned_count=5,
        has_more=True,
    )

    assert metadata.next_offset == 15

    with pytest.raises(ValidationError):
        PaginationMetadata(
            limit=5,
            offset=0,
            returned_count=6,
            has_more=False,
        )


# ============================================================
# 03. MOVIE SEARCH VALIDATION
# ============================================================

def test_movie_search_parameter_conversion():
    parameters = MovieSearchParams(
        title="Matrix",
        genre="Sci-Fi",
        year_from=1990,
        year_to=2010,
        min_rating=3.5,
        min_votes=2,
        limit=10,
        offset=5,
    )

    result = parameters.to_repository_kwargs()

    assert result["title"] == "Matrix"
    assert result["genre"] == "Sci-Fi"
    assert result["year_from"] == 1990
    assert result["year_to"] == 2010
    assert result["min_rating"] == 3.5
    assert result["min_votes"] == 2
    assert result["limit"] == 10
    assert result["offset"] == 5


def test_invalid_movie_search_year_range():
    with pytest.raises(ValidationError):
        MovieSearchParams(
            year_from=2020,
            year_to=1990,
        )


# ============================================================
# 04. RATING PROFILE VALIDATION
# ============================================================

@pytest.mark.parametrize("rating", [0.0, 5.5, 3.7])
def test_invalid_movie_rating(rating):
    with pytest.raises(ValidationError):
        MovieRatingInput(
            movie_id=1,
            rating=rating,
        )


def test_duplicate_profile_movie_identifiers():
    with pytest.raises(ValidationError):
        RatingProfile(
            ratings=[
                {"movie_id": 1, "rating": 4.5},
                {"movie_id": 1, "rating": 5.0},
            ],
        )


# ============================================================
# 05. RECOMMENDATION REQUEST CONVERSION
# ============================================================

@pytest.mark.parametrize(
    "schema",
    [
        CollaborativeRecommendationRequest,
        HybridRecommendationRequest,
    ],
)
def test_recommendation_request_conversion(
    schema,
    api_rating_profile,
):
    request = schema.model_validate(api_rating_profile)

    parameters = request.to_recommender_kwargs()

    assert parameters["ratings"] == {
        1: 3.0,
        3: 5.0,
        4: 4.5,
    }

    assert parameters["limit"] == 3
    assert parameters["min_votes"] == 0
    assert parameters["min_support"] == 2
    assert "profile" not in parameters
