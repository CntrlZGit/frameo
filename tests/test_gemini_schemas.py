
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Automated tests for the Gemini data models."""

import json

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

import pytest

from frameo.integrations.gemini.schemas import (
    DEFAULT_LANGUAGE,
    MIN_MOVIE_RATING,
    MAX_MOVIE_RATING,
    MIN_RELEASE_YEAR,
    MAX_RELEASE_YEAR,
    MAX_RECOMMENDATION_LIMIT,
    DEFAULT_RECOMMENDATION_LIMIT,
    MAX_SYNOPSIS_LENGTH,
    MAX_EXPLANATION_LENGTH,
    MAX_ASSISTANT_RESPONSE_LENGTH,
    MAX_QUERY_LENGTH,
    MAX_MOVIE_TITLE_LENGTH,
    MAX_KEYWORD_LENGTH,
    MAX_KEYWORDS,
    SUPPORTED_GENRES,
    SUPPORTED_SORT_OPTIONS,
    SUPPORTED_ASSISTANT_INTENTS,
    SUPPORTED_GENERATION_SOURCES,
    validate_text,
    validate_optional_text,
    validate_integer,
    validate_optional_integer,
    validate_number,
    validate_optional_number,
    validate_boolean,
    validate_choice,
    normalize_genres,
    normalize_keywords,
    normalize_movie_ids,
    validate_datetime,
    validate_mapping,
    utc_now,
    GeminiTokenUsage,
    GeminiGenerationMetadata,
    MoviePreferences,
    GeneratedMovieSynopsis,
    RecommendationExplanation,
    MovieAssistantResponse,
)


# ============================================================
# 01. TEST CONSTANTS
# ============================================================

TEST_MODEL = "gemini-3.5-flash-lite"

TEST_TIMESTAMP = "2026-01-01T12:00:00+00:00"

TEST_TITLE = "Synthetic Movie"

TEST_SYNOPSIS = "A synthetic movie synopsis."

TEST_EXPLANATION = "A synthetic recommendation explanation."

TEST_QUERY = "Recommend a science fiction movie."

TEST_ANSWER = "A synthetic assistant response."


# ============================================================
# 02. TEST FIXTURES
# ============================================================

@pytest.fixture
def usage():

    return GeminiTokenUsage(
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )


@pytest.fixture
def metadata(usage):

    return GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        usage=usage,
    )


@pytest.fixture
def preferences():

    return MoviePreferences(
        genres=["Sci-Fi", "Adventure"],
        excluded_genres=["Horror"],
        year_from=2000,
        year_to=2020,
        min_rating=4.0,
        min_votes=50,
        keywords=["Space", "Time Travel"],
        sort_by="rating",
        limit=10,
    )


@pytest.fixture
def synopsis(metadata):

    return GeneratedMovieSynopsis(
        movie_id=1,
        title=TEST_TITLE,
        synopsis=TEST_SYNOPSIS,
        metadata=metadata,
        release_year=2005,
    )


@pytest.fixture
def explanation(metadata):

    return RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=TEST_EXPLANATION,
        metadata=metadata,
        recommendation_type="hybrid",
        matching_genres=["Sci-Fi", "Adventure"],
    )


@pytest.fixture
def assistant(metadata, preferences):

    return MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="recommendation",
        metadata=metadata,
        preferences=preferences,
        recommended_movie_ids=[1, 2, 3],
    )


@pytest.fixture
def all_models(
    usage,
    metadata,
    preferences,
    synopsis,
    explanation,
    assistant,
):

    return (
        usage,
        metadata,
        preferences,
        synopsis,
        explanation,
        assistant,
    )


# ============================================================
# 03. SCHEMA CONSTANT TESTS
# ============================================================

def test_default_language():

    assert DEFAULT_LANGUAGE == "es-ES"


def test_rating_scale():

    assert MIN_MOVIE_RATING == 0.5
    assert MAX_MOVIE_RATING == 5.0


def test_release_year_limits():

    assert MIN_RELEASE_YEAR == 1800
    assert MAX_RELEASE_YEAR == 2100


def test_recommendation_limits():

    assert DEFAULT_RECOMMENDATION_LIMIT == 10
    assert MAX_RECOMMENDATION_LIMIT == 100


def test_supported_genre_count():

    assert len(SUPPORTED_GENRES) == 19


def test_supported_genres_are_unique():

    assert len(set(SUPPORTED_GENRES)) == 19


def test_supported_sort_options():

    assert set(SUPPORTED_SORT_OPTIONS) == {
        "title",
        "newest",
        "oldest",
        "rating",
        "popularity",
    }


def test_supported_assistant_intents():

    assert set(SUPPORTED_ASSISTANT_INTENTS) == {
        "movie_search",
        "recommendation",
        "movie_information",
        "recommendation_explanation",
        "general_question",
        "unsupported",
    }


def test_supported_generation_sources():

    assert set(SUPPORTED_GENERATION_SOURCES) == {
        "gemini",
        "cache",
    }


# ============================================================
# 04. TEXT VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "value,expected",
    [
        ("Text", "Text"),
        ("  Text  ", "Text"),
        ("\tText\n", "Text"),
        ("Science Fiction", "Science Fiction"),
        ("Ciencia ficción", "Ciencia ficción"),
        ("A", "A"),
    ],
)
def test_valid_text(value, expected):

    assert validate_text(
        value,
        "Test field",
    ) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        " ",
        "   ",
        "\n",
        "\t",
        0,
        123,
        1.5,
        True,
        False,
        [],
        {},
        b"text",
    ],
)
def test_invalid_text(value):

    with pytest.raises(ValueError):

        validate_text(
            value,
            "Test field",
        )


def test_text_exact_length_limit():

    assert validate_text(
        "x" * 10,
        "Test field",
        max_length=10,
    ) == "x" * 10


def test_text_exceeds_length_limit():

    with pytest.raises(ValueError):

        validate_text(
            "x" * 11,
            "Test field",
            max_length=10,
        )


def test_text_length_is_checked_after_stripping():

    assert validate_text(
        "  abc  ",
        "Test field",
        max_length=3,
    ) == "abc"


def test_optional_text_none():

    assert validate_optional_text(
        None,
        "Test field",
    ) is None


def test_optional_text_normalization():

    assert validate_optional_text(
        "  Text  ",
        "Test field",
    ) == "Text"


@pytest.mark.parametrize(
    "value",
    [
        "",
        " ",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_optional_text(value):

    with pytest.raises(ValueError):

        validate_optional_text(
            value,
            "Test field",
        )


# ============================================================
# 05. INTEGER VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "value",
    [
        -100,
        -1,
        0,
        1,
        100,
        10**100,
    ],
)
def test_valid_integer(value):

    assert validate_integer(
        value,
        "Test field",
    ) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        1.0,
        1.5,
        float("nan"),
        float("inf"),
        "1",
        [],
        {},
        b"1",
    ],
)
def test_invalid_integer(value):

    with pytest.raises(ValueError):

        validate_integer(
            value,
            "Test field",
        )


@pytest.mark.parametrize(
    "value",
    [
        0,
        5,
        10,
    ],
)
def test_integer_within_boundaries(value):

    assert validate_integer(
        value,
        "Test field",
        minimum=0,
        maximum=10,
    ) == value


@pytest.mark.parametrize(
    "value",
    [
        -1,
        11,
    ],
)
def test_integer_outside_boundaries(value):

    with pytest.raises(ValueError):

        validate_integer(
            value,
            "Test field",
            minimum=0,
            maximum=10,
        )


def test_optional_integer_none():

    assert validate_optional_integer(
        None,
        "Test field",
    ) is None


def test_valid_optional_integer():

    assert validate_optional_integer(
        5,
        "Test field",
        minimum=0,
        maximum=10,
    ) == 5


@pytest.mark.parametrize(
    "value",
    [
        True,
        1.5,
        "5",
        -1,
        11,
    ],
)
def test_invalid_optional_integer(value):

    with pytest.raises(ValueError):

        validate_optional_integer(
            value,
            "Test field",
            minimum=0,
            maximum=10,
        )


# ============================================================
# 06. NUMERIC VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "value",
    [
        -10,
        -1.5,
        0,
        0.0,
        0.5,
        1,
        4.5,
        5.0,
    ],
)
def test_valid_number(value):

    result = validate_number(
        value,
        "Test field",
    )

    assert result == float(value)
    assert type(result) is float


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        "4.5",
        [],
        {},
        b"4.5",
        float("nan"),
        float("inf"),
        float("-inf"),
        10**1000,
        -(10**1000),
    ],
)
def test_invalid_number(value):

    with pytest.raises(ValueError):

        validate_number(
            value,
            "Test field",
        )


@pytest.mark.parametrize(
    "value",
    [
        0.5,
        1,
        2.5,
        4.25,
        5,
    ],
)
def test_number_within_boundaries(value):

    assert validate_number(
        value,
        "Test field",
        minimum=0.5,
        maximum=5.0,
    ) == float(value)


@pytest.mark.parametrize(
    "value",
    [
        -1,
        0,
        0.49,
        5.01,
        6,
    ],
)
def test_number_outside_boundaries(value):

    with pytest.raises(ValueError):

        validate_number(
            value,
            "Test field",
            minimum=0.5,
            maximum=5.0,
        )


def test_optional_number_none():

    assert validate_optional_number(
        None,
        "Test field",
    ) is None


def test_optional_number_normalization():

    result = validate_optional_number(
        4,
        "Test field",
    )

    assert result == 4.0
    assert type(result) is float


@pytest.mark.parametrize(
    "value",
    [
        True,
        "4",
        float("nan"),
        float("inf"),
        0,
        6,
    ],
)
def test_invalid_optional_number(value):

    with pytest.raises(ValueError):

        validate_optional_number(
            value,
            "Test field",
            minimum=0.5,
            maximum=5.0,
        )


# ============================================================
# 07. BOOLEAN VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
    ],
)
def test_valid_boolean(value):

    assert validate_boolean(
        value,
        "Test field",
    ) is value


@pytest.mark.parametrize(
    "value",
    [
        None,
        0,
        1,
        0.0,
        "true",
        "false",
        "",
        [],
        {},
    ],
)
def test_invalid_boolean(value):

    with pytest.raises(ValueError):

        validate_boolean(
            value,
            "Test field",
        )


# ============================================================
# 08. CHOICE VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "value,expected",
    [
        ("rating", "rating"),
        ("popularity", "popularity"),
        ("  title  ", "title"),
        ("newest", "newest"),
        ("oldest", "oldest"),
    ],
)
def test_valid_choice(value, expected):

    assert validate_choice(
        value,
        "Sort option",
        SUPPORTED_SORT_OPTIONS,
    ) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "unknown",
        "RATING",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_choice(value):

    with pytest.raises(ValueError):

        validate_choice(
            value,
            "Sort option",
            SUPPORTED_SORT_OPTIONS,
        )


# ============================================================
# 09. GENRE NORMALIZATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "genre",
    SUPPORTED_GENRES,
)
def test_all_supported_genres(genre):

    assert normalize_genres(
        [genre]
    ) == (genre,)


@pytest.mark.parametrize(
    "genre",
    SUPPORTED_GENRES,
)
def test_case_insensitive_genre_normalization(
    genre,
):

    assert normalize_genres(
        [genre.lower()]
    ) == (genre,)


def test_genre_whitespace_normalization():

    assert normalize_genres(
        ["  Drama  ", "\tComedy\n"]
    ) == ("Drama", "Comedy")


def test_duplicate_genres_are_removed():

    assert normalize_genres(
        ["Drama", "drama", "DRAMA", "Comedy"]
    ) == ("Drama", "Comedy")


def test_genre_order_is_preserved():

    assert normalize_genres(
        ["Western", "Action", "Drama"]
    ) == ("Western", "Action", "Drama")


def test_empty_genre_list():

    assert normalize_genres([]) == ()


def test_empty_genre_tuple():

    assert normalize_genres(()) == ()


def test_genre_tuple_is_supported():

    assert normalize_genres(
        ("Drama", "Comedy")
    ) == ("Drama", "Comedy")


@pytest.mark.parametrize(
    "genres",
    [
        None,
        "Drama",
        123,
        True,
        {},
        {"Drama"},
        [None],
        [""],
        [" "],
        [123],
        [True],
        ["Unknown"],
        ["Science Fiction"],
        ["(no genres listed)"],
        ["Drama", "Unknown"],
    ],
)
def test_invalid_genres(genres):

    with pytest.raises(ValueError):

        normalize_genres(genres)


def test_custom_genre_field_name():

    with pytest.raises(
        ValueError,
        match="excluded_genres",
    ):

        normalize_genres(
            ["Unknown"],
            field_name="excluded_genres",
        )


# ============================================================
# 10. KEYWORD NORMALIZATION TESTS
# ============================================================

def test_empty_keywords():

    assert normalize_keywords([]) == ()


def test_keyword_case_normalization():

    assert normalize_keywords(
        ["Space", "ROBOTS"]
    ) == ("space", "robots")


def test_keyword_whitespace_normalization():

    assert normalize_keywords(
        ["  Time   Travel  "]
    ) == ("time travel",)


def test_duplicate_keywords():

    assert normalize_keywords(
        ["Space", "space", "SPACE"]
    ) == ("space",)


def test_keyword_order_preservation():

    assert normalize_keywords(
        ["Robots", "Space", "Adventure"]
    ) == ("robots", "space", "adventure")


def test_keyword_tuple():

    assert normalize_keywords(
        ("Space", "Robots")
    ) == ("space", "robots")


def test_maximum_keyword_count():

    keywords = [
        f"keyword-{index}"
        for index in range(MAX_KEYWORDS)
    ]

    assert len(
        normalize_keywords(keywords)
    ) == MAX_KEYWORDS


def test_exceeded_keyword_count():

    keywords = [
        f"keyword-{index}"
        for index in range(MAX_KEYWORDS + 1)
    ]

    with pytest.raises(ValueError):

        normalize_keywords(keywords)


def test_maximum_keyword_length():

    keyword = "x" * MAX_KEYWORD_LENGTH

    assert normalize_keywords(
        [keyword]
    ) == (keyword,)


def test_exceeded_keyword_length():

    with pytest.raises(ValueError):

        normalize_keywords(
            ["x" * (MAX_KEYWORD_LENGTH + 1)]
        )


@pytest.mark.parametrize(
    "keywords",
    [
        None,
        "space",
        123,
        True,
        {},
        {"space"},
        [None],
        [""],
        [" "],
        [123],
        [True],
        [[]],
    ],
)
def test_invalid_keywords(keywords):

    with pytest.raises(ValueError):

        normalize_keywords(keywords)


# ============================================================
# 11. MOVIE IDENTIFIER TESTS
# ============================================================

def test_empty_movie_ids():

    assert normalize_movie_ids([]) == ()


def test_valid_movie_ids():

    assert normalize_movie_ids(
        [1, 2, 3]
    ) == (1, 2, 3)


def test_duplicate_movie_ids():

    assert normalize_movie_ids(
        [1, 2, 1, 3, 2]
    ) == (1, 2, 3)


def test_movie_id_order_preservation():

    assert normalize_movie_ids(
        [3, 1, 2]
    ) == (3, 1, 2)


def test_movie_id_tuple():

    assert normalize_movie_ids(
        (1, 2, 3)
    ) == (1, 2, 3)


def test_maximum_movie_id_count():

    movie_ids = list(
        range(
            1,
            MAX_RECOMMENDATION_LIMIT + 1,
        )
    )

    assert len(
        normalize_movie_ids(movie_ids)
    ) == MAX_RECOMMENDATION_LIMIT


def test_exceeded_movie_id_count():

    movie_ids = list(
        range(
            1,
            MAX_RECOMMENDATION_LIMIT + 2,
        )
    )

    with pytest.raises(ValueError):

        normalize_movie_ids(movie_ids)


@pytest.mark.parametrize(
    "movie_ids",
    [
        None,
        1,
        "1",
        True,
        {},
        {1, 2},
        [None],
        [0],
        [-1],
        [1.0],
        [1.5],
        [True],
        [False],
        ["1"],
        [[]],
        [1, -2],
    ],
)
def test_invalid_movie_ids(movie_ids):

    with pytest.raises(ValueError):

        normalize_movie_ids(movie_ids)


# ============================================================
# 12. DATETIME VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "value,expected",
    [
        (
            "2026-01-01T12:00:00+00:00",
            "2026-01-01T12:00:00+00:00",
        ),
        (
            "2026-01-01T12:00:00Z",
            "2026-01-01T12:00:00+00:00",
        ),
        (
            "2026-01-01T13:00:00+01:00",
            "2026-01-01T12:00:00+00:00",
        ),
        (
            "2026-01-01T07:00:00-05:00",
            "2026-01-01T12:00:00+00:00",
        ),
        (
            "2026-01-01T00:00:00+01:00",
            "2025-12-31T23:00:00+00:00",
        ),
        (
            "2024-02-29T12:00:00+00:00",
            "2024-02-29T12:00:00+00:00",
        ),
        (
            "  2026-01-01T12:00:00Z  ",
            "2026-01-01T12:00:00+00:00",
        ),
    ],
)
def test_valid_datetime(value, expected):

    assert validate_datetime(
        value,
        "Timestamp",
    ) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        " ",
        "invalid",
        "2026-01-01",
        "2026-01-01T12:00:00",
        "2026-02-29T12:00:00+00:00",
        "2026-13-01T12:00:00+00:00",
        "2026-01-32T12:00:00+00:00",
        "2026-01-01T25:00:00+00:00",
        "2026-01-01T12:60:00+00:00",
        "2026-01-01T12:00:00+25:00",
        "0001-01-01T00:00:00+01:00",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_datetime(value):

    with pytest.raises(ValueError):

        validate_datetime(
            value,
            "Timestamp",
        )


def test_utc_now_returns_string():

    assert isinstance(
        utc_now(),
        str,
    )


def test_utc_now_has_utc_timezone():

    parsed = datetime.fromisoformat(
        utc_now()
    )

    assert parsed.utcoffset() == timedelta(0)


def test_utc_now_is_current():

    before = datetime.now(timezone.utc)

    generated = datetime.fromisoformat(
        utc_now()
    )

    after = datetime.now(timezone.utc)

    assert before <= generated <= after


# ============================================================
# 13. MAPPING VALIDATION TESTS
# ============================================================

def test_valid_mapping():

    assert validate_mapping(
        {"title": TEST_TITLE},
        allowed_fields={"title", "year"},
    ) == {"title": TEST_TITLE}


def test_empty_mapping():

    assert validate_mapping(
        {},
        allowed_fields={"title"},
    ) == {}


def test_mapping_required_fields():

    assert validate_mapping(
        {"title": TEST_TITLE},
        allowed_fields={"title"},
        required_fields={"title"},
    ) == {"title": TEST_TITLE}


def test_mapping_returns_copy():

    original = {
        "title": TEST_TITLE,
    }

    result = validate_mapping(
        original,
        allowed_fields={"title"},
    )

    assert result is not original

    result["title"] = "Modified title."

    assert original["title"] == TEST_TITLE


def test_mapping_rejects_unexpected_fields():

    with pytest.raises(ValueError):

        validate_mapping(
            {"unexpected": True},
            allowed_fields={"title"},
        )


def test_mapping_rejects_missing_required_fields():

    with pytest.raises(ValueError):

        validate_mapping(
            {},
            allowed_fields={"title"},
            required_fields={"title"},
        )


@pytest.mark.parametrize(
    "data",
    [
        None,
        "",
        [],
        (),
        123,
        True,
        {1: "value"},
        {None: "value"},
        {"title": TEST_TITLE, 1: "value"},
    ],
)
def test_invalid_mapping(data):

    with pytest.raises(ValueError):

        validate_mapping(
            data,
            allowed_fields={"title"},
        )


# ============================================================
# 14. TOKEN USAGE MODEL TESTS
# ============================================================

def test_default_token_usage():

    usage = GeminiTokenUsage()

    assert usage.input_tokens == 0
    assert usage.output_tokens == 0
    assert usage.total_tokens == 0


def test_valid_token_usage(usage):

    assert usage.input_tokens == 100
    assert usage.output_tokens == 50
    assert usage.total_tokens == 150


def test_total_tokens_can_include_additional_tokens():

    usage = GeminiTokenUsage(
        input_tokens=100,
        output_tokens=50,
        total_tokens=200,
    )

    assert usage.total_tokens == 200


@pytest.mark.parametrize(
    "field_name",
    [
        "input_tokens",
        "output_tokens",
        "total_tokens",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        -1,
        -100,
        True,
        False,
        1.5,
        1.0,
        "100",
        float("nan"),
        float("inf"),
        [],
        {},
    ],
)
def test_invalid_token_usage(field_name, value):

    parameters = {
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
    }

    parameters[field_name] = value

    with pytest.raises(ValueError):

        GeminiTokenUsage(**parameters)


def test_inconsistent_total_tokens():

    with pytest.raises(ValueError):

        GeminiTokenUsage(
            input_tokens=10,
            output_tokens=5,
            total_tokens=14,
        )


def test_token_usage_serialization(usage):

    assert usage.to_dict() == {
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
    }


def test_token_usage_deserialization(usage):

    assert GeminiTokenUsage.from_dict(
        usage.to_dict()
    ) == usage


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {},
        {"input_tokens": 10},
        {
            "input_tokens": 10,
            "output_tokens": 5,
        },
        {
            "input_tokens": 10,
            "output_tokens": 5,
            "total_tokens": 15,
            "unexpected": True,
        },
    ],
)
def test_invalid_token_usage_dictionary(data):

    with pytest.raises(ValueError):

        GeminiTokenUsage.from_dict(data)


# ============================================================
# 15. GENERATION METADATA TESTS
# ============================================================

def test_default_metadata():

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
    )

    assert metadata.language == DEFAULT_LANGUAGE
    assert metadata.source == "gemini"
    assert metadata.usage is None
    assert not metadata.is_cached


def test_metadata_with_token_usage(metadata, usage):

    assert metadata.model == TEST_MODEL
    assert metadata.generated_at == TEST_TIMESTAMP
    assert metadata.usage == usage


@pytest.mark.parametrize(
    "source",
    SUPPORTED_GENERATION_SOURCES,
)
def test_valid_generation_sources(source):

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        source=source,
    )

    assert metadata.source == source
    assert metadata.is_cached == (source == "cache")


@pytest.mark.parametrize(
    "model",
    [
        None,
        "",
        " ",
        "invalid model",
        "invalid\tmodel",
        123,
        True,
        [],
        {},
        "x" * 201,
    ],
)
def test_invalid_metadata_model(model):

    with pytest.raises(ValueError):

        GeminiGenerationMetadata(
            model=model,
            generated_at=TEST_TIMESTAMP,
        )


def test_metadata_model_normalization():

    metadata = GeminiGenerationMetadata(
        model=f"  {TEST_MODEL}  ",
        generated_at=TEST_TIMESTAMP,
    )

    assert metadata.model == TEST_MODEL


@pytest.mark.parametrize(
    "language",
    [
        None,
        "",
        " ",
        123,
        True,
        [],
        {},
        "x" * 36,
    ],
)
def test_invalid_metadata_language(language):

    with pytest.raises(ValueError):

        GeminiGenerationMetadata(
            model=TEST_MODEL,
            generated_at=TEST_TIMESTAMP,
            language=language,
        )


@pytest.mark.parametrize(
    "language",
    [
        "es-ES",
        "es-CO",
        "en-US",
        "en-GB",
        "fr-FR",
    ],
)
def test_valid_metadata_language(language):

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        language=language,
    )

    assert metadata.language == language


@pytest.mark.parametrize(
    "source",
    [
        None,
        "",
        "unknown",
        "GEMINI",
        "database",
        123,
        True,
        [],
    ],
)
def test_invalid_metadata_source(source):

    with pytest.raises(ValueError):

        GeminiGenerationMetadata(
            model=TEST_MODEL,
            generated_at=TEST_TIMESTAMP,
            source=source,
        )


@pytest.mark.parametrize(
    "usage",
    [
        {},
        [],
        123,
        True,
        "usage",
    ],
)
def test_invalid_metadata_usage(usage):

    with pytest.raises(ValueError):

        GeminiGenerationMetadata(
            model=TEST_MODEL,
            generated_at=TEST_TIMESTAMP,
            usage=usage,
        )


def test_metadata_timestamp_normalization():

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at="2026-01-01T07:00:00-05:00",
    )

    assert metadata.generated_at == TEST_TIMESTAMP


def test_metadata_nested_serialization(metadata):

    result = metadata.to_dict()

    assert result["model"] == TEST_MODEL
    assert result["generated_at"] == TEST_TIMESTAMP

    assert result["usage"] == {
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
    }


def test_metadata_nested_deserialization(metadata):

    restored = GeminiGenerationMetadata.from_dict(
        metadata.to_dict()
    )

    assert restored == metadata

    assert isinstance(
        restored.usage,
        GeminiTokenUsage,
    )


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {},
        {"model": TEST_MODEL},
        {"generated_at": TEST_TIMESTAMP},
        {
            "model": TEST_MODEL,
            "generated_at": TEST_TIMESTAMP,
            "unexpected": True,
        },
        {
            "model": TEST_MODEL,
            "generated_at": TEST_TIMESTAMP,
            "usage": {},
        },
    ],
)
def test_invalid_metadata_dictionary(data):

    with pytest.raises(ValueError):

        GeminiGenerationMetadata.from_dict(data)


# ============================================================
# 16. MOVIE PREFERENCE DEFAULT TESTS
# ============================================================

def test_default_movie_preferences():

    preferences = MoviePreferences()

    assert preferences.genres == ()
    assert preferences.excluded_genres == ()
    assert preferences.title is None
    assert preferences.year_from is None
    assert preferences.year_to is None
    assert preferences.min_rating is None
    assert preferences.min_votes == 0
    assert preferences.keywords == ()
    assert preferences.sort_by == "popularity"
    assert preferences.limit == DEFAULT_RECOMMENDATION_LIMIT
    assert preferences.spoiler_free is True
    assert not preferences.has_filters


def test_custom_movie_preferences(preferences):

    assert preferences.genres == (
        "Sci-Fi",
        "Adventure",
    )

    assert preferences.excluded_genres == ("Horror",)
    assert preferences.year_from == 2000
    assert preferences.year_to == 2020
    assert preferences.min_rating == 4.0
    assert preferences.min_votes == 50
    assert preferences.keywords == ("space", "time travel")
    assert preferences.sort_by == "rating"
    assert preferences.limit == 10
    assert preferences.has_filters


# ============================================================
# 17. PREFERENCE GENRE TESTS
# ============================================================

def test_preference_genre_normalization():

    preferences = MoviePreferences(
        genres=["drama", "DRAMA", "comedy"],
    )

    assert preferences.genres == (
        "Drama",
        "Comedy",
    )


def test_excluded_genre_normalization():

    preferences = MoviePreferences(
        excluded_genres=["horror", "HORROR"],
    )

    assert preferences.excluded_genres == ("Horror",)


@pytest.mark.parametrize(
    "genres,excluded_genres",
    [
        (["Drama"], ["Drama"]),
        (["Drama"], ["drama"]),
        (["Action", "Drama"], ["Drama", "Horror"]),
        (["SCI-FI"], ["Sci-Fi"]),
    ],
)
def test_overlapping_genres(
    genres,
    excluded_genres,
):

    with pytest.raises(ValueError):

        MoviePreferences(
            genres=genres,
            excluded_genres=excluded_genres,
        )


@pytest.mark.parametrize(
    "field_name",
    [
        "genres",
        "excluded_genres",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        "Drama",
        ["Unknown"],
        [123],
        [True],
    ],
)
def test_invalid_preference_genres(
    field_name,
    value,
):

    with pytest.raises(ValueError):

        MoviePreferences(
            **{field_name: value}
        )


# ============================================================
# 18. PREFERENCE TITLE TESTS
# ============================================================

def test_preference_title_normalization():

    preferences = MoviePreferences(
        title=f"  {TEST_TITLE}  ",
    )

    assert preferences.title == TEST_TITLE


def test_maximum_preference_title_length():

    title = "x" * MAX_MOVIE_TITLE_LENGTH

    assert MoviePreferences(
        title=title,
    ).title == title


@pytest.mark.parametrize(
    "title",
    [
        "",
        " ",
        123,
        True,
        [],
        {},
        "x" * (MAX_MOVIE_TITLE_LENGTH + 1),
    ],
)
def test_invalid_preference_title(title):

    with pytest.raises(ValueError):

        MoviePreferences(title=title)


# ============================================================
# 19. PREFERENCE YEAR TESTS
# ============================================================

@pytest.mark.parametrize(
    "field_name",
    [
        "year_from",
        "year_to",
    ],
)
@pytest.mark.parametrize(
    "year",
    [
        MIN_RELEASE_YEAR,
        1900,
        1995,
        2000,
        2026,
        MAX_RELEASE_YEAR,
    ],
)
def test_valid_preference_year(field_name, year):

    preferences = MoviePreferences(
        **{field_name: year}
    )

    assert getattr(
        preferences,
        field_name,
    ) == year


@pytest.mark.parametrize(
    "field_name",
    [
        "year_from",
        "year_to",
    ],
)
@pytest.mark.parametrize(
    "year",
    [
        MIN_RELEASE_YEAR - 1,
        MAX_RELEASE_YEAR + 1,
        0,
        -1,
        True,
        2000.0,
        "2000",
        [],
        {},
    ],
)
def test_invalid_preference_year(
    field_name,
    year,
):

    with pytest.raises(ValueError):

        MoviePreferences(
            **{field_name: year}
        )


def test_equal_preference_year_boundaries():

    preferences = MoviePreferences(
        year_from=2000,
        year_to=2000,
    )

    assert preferences.year_from == preferences.year_to


@pytest.mark.parametrize(
    "year_from,year_to",
    [
        (2020, 2000),
        (2001, 2000),
        (2100, 1800),
    ],
)
def test_inverted_year_range(
    year_from,
    year_to,
):

    with pytest.raises(ValueError):

        MoviePreferences(
            year_from=year_from,
            year_to=year_to,
        )


# ============================================================
# 20. PREFERENCE RATING TESTS
# ============================================================

@pytest.mark.parametrize(
    "rating",
    [
        0.5,
        1,
        2.5,
        3.75,
        4,
        4.25,
        5,
    ],
)
def test_valid_minimum_rating(rating):

    preferences = MoviePreferences(
        min_rating=rating,
    )

    assert preferences.min_rating == float(rating)
    assert type(preferences.min_rating) is float


@pytest.mark.parametrize(
    "rating",
    [
        -1,
        0,
        0.49,
        5.01,
        6,
        True,
        False,
        "4.0",
        float("nan"),
        float("inf"),
        float("-inf"),
        [],
        {},
        10**1000,
    ],
)
def test_invalid_minimum_rating(rating):

    with pytest.raises(ValueError):

        MoviePreferences(
            min_rating=rating,
        )


# ============================================================
# 21. PREFERENCE VOTE COUNT TESTS
# ============================================================

@pytest.mark.parametrize(
    "min_votes",
    [
        0,
        1,
        10,
        50,
        100,
        1000,
    ],
)
def test_valid_minimum_votes(min_votes):

    assert MoviePreferences(
        min_votes=min_votes,
    ).min_votes == min_votes


@pytest.mark.parametrize(
    "min_votes",
    [
        None,
        -1,
        True,
        False,
        1.5,
        10.0,
        "50",
        float("nan"),
        [],
        {},
    ],
)
def test_invalid_minimum_votes(min_votes):

    with pytest.raises(ValueError):

        MoviePreferences(
            min_votes=min_votes,
        )


# ============================================================
# 22. PREFERENCE SORT AND LIMIT TESTS
# ============================================================

@pytest.mark.parametrize(
    "sort_by",
    SUPPORTED_SORT_OPTIONS,
)
def test_valid_preference_sort(sort_by):

    assert MoviePreferences(
        sort_by=sort_by,
    ).sort_by == sort_by


@pytest.mark.parametrize(
    "sort_by",
    [
        None,
        "",
        "unknown",
        "RATING",
        123,
        True,
    ],
)
def test_invalid_preference_sort(sort_by):

    with pytest.raises(ValueError):

        MoviePreferences(
            sort_by=sort_by,
        )


@pytest.mark.parametrize(
    "limit",
    [
        1,
        5,
        10,
        20,
        50,
        MAX_RECOMMENDATION_LIMIT,
    ],
)
def test_valid_preference_limit(limit):

    assert MoviePreferences(
        limit=limit,
    ).limit == limit


@pytest.mark.parametrize(
    "limit",
    [
        None,
        0,
        -1,
        MAX_RECOMMENDATION_LIMIT + 1,
        True,
        False,
        10.0,
        1.5,
        "10",
        [],
        {},
    ],
)
def test_invalid_preference_limit(limit):

    with pytest.raises(ValueError):

        MoviePreferences(
            limit=limit,
        )


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
    ],
)
def test_valid_spoiler_preference(value):

    assert MoviePreferences(
        spoiler_free=value,
    ).spoiler_free is value


@pytest.mark.parametrize(
    "value",
    [
        None,
        0,
        1,
        "true",
        "false",
        [],
        {},
    ],
)
def test_invalid_spoiler_preference(value):

    with pytest.raises(ValueError):

        MoviePreferences(
            spoiler_free=value,
        )


# ============================================================
# 23. PREFERENCE FILTER PROPERTY TESTS
# ============================================================

@pytest.mark.parametrize(
    "parameters",
    [
        {"genres": ["Drama"]},
        {"excluded_genres": ["Horror"]},
        {"title": TEST_TITLE},
        {"year_from": 2000},
        {"year_to": 2020},
        {"min_rating": 4.0},
        {"min_votes": 50},
        {"keywords": ["Space"]},
    ],
)
def test_preferences_have_filters(parameters):

    assert MoviePreferences(
        **parameters
    ).has_filters


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {"sort_by": "rating"},
        {"limit": 5},
        {"spoiler_free": False},
        {"min_votes": 0},
    ],
)
def test_preferences_without_filters(parameters):

    assert not MoviePreferences(
        **parameters
    ).has_filters


def test_preferences_keyword_normalization():

    preferences = MoviePreferences(
        keywords=[
            "Space",
            "  Time   Travel  ",
            "space",
        ],
    )

    assert preferences.keywords == (
        "space",
        "time travel",
    )


# ============================================================
# 24. PREFERENCE SERIALIZATION TESTS
# ============================================================

def test_preferences_serialization(preferences):

    result = preferences.to_dict()

    assert isinstance(result["genres"], list)
    assert isinstance(result["excluded_genres"], list)
    assert isinstance(result["keywords"], list)

    assert result["genres"] == [
        "Sci-Fi",
        "Adventure",
    ]


def test_preferences_deserialization(preferences):

    assert MoviePreferences.from_dict(
        preferences.to_dict()
    ) == preferences


def test_empty_preference_dictionary():

    assert MoviePreferences.from_dict(
        {}
    ) == MoviePreferences()


def test_partial_preference_dictionary():

    preferences = MoviePreferences.from_dict(
        {
            "genres": ["sci-fi"],
            "min_rating": 4,
        }
    )

    assert preferences.genres == ("Sci-Fi",)
    assert preferences.min_rating == 4.0
    assert preferences.limit == DEFAULT_RECOMMENDATION_LIMIT


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        "preferences",
        {"unexpected": True},
        {"genres": None},
        {"min_rating": "4"},
        {"limit": 0},
        {"year_from": 2020, "year_to": 2000},
    ],
)
def test_invalid_preference_dictionary(data):

    with pytest.raises(ValueError):

        MoviePreferences.from_dict(data)


# ============================================================
# 25. SYNOPSIS MODEL TESTS
# ============================================================

def test_valid_synopsis(synopsis, metadata):

    assert synopsis.movie_id == 1
    assert synopsis.title == TEST_TITLE
    assert synopsis.synopsis == TEST_SYNOPSIS
    assert synopsis.release_year == 2005
    assert synopsis.metadata == metadata
    assert synopsis.spoiler_free is True


def test_synopsis_default_values(metadata):

    synopsis = GeneratedMovieSynopsis(
        movie_id=1,
        title=TEST_TITLE,
        synopsis=TEST_SYNOPSIS,
        metadata=metadata,
    )

    assert synopsis.release_year is None
    assert synopsis.spoiler_free is True


def test_synopsis_ai_transparency(synopsis):

    assert synopsis.ai_generated is True

    assert (
        synopsis.factual_verification
        == "unverified"
    )


def test_synopsis_default_cache_status(synopsis):

    assert not synopsis.is_cached


def test_synopsis_cached_status():

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        source="cache",
    )

    synopsis = GeneratedMovieSynopsis(
        movie_id=1,
        title=TEST_TITLE,
        synopsis=TEST_SYNOPSIS,
        metadata=metadata,
    )

    assert synopsis.is_cached


def test_synopsis_text_normalization(metadata):

    synopsis = GeneratedMovieSynopsis(
        movie_id=1,
        title=f"  {TEST_TITLE}  ",
        synopsis=f"  {TEST_SYNOPSIS}  ",
        metadata=metadata,
    )

    assert synopsis.title == TEST_TITLE
    assert synopsis.synopsis == TEST_SYNOPSIS


def test_maximum_synopsis_length(metadata):

    text = "x" * MAX_SYNOPSIS_LENGTH

    synopsis = GeneratedMovieSynopsis(
        movie_id=1,
        title=TEST_TITLE,
        synopsis=text,
        metadata=metadata,
    )

    assert synopsis.synopsis == text


@pytest.mark.parametrize(
    "field_name,value",
    [
        ("movie_id", 0),
        ("movie_id", -1),
        ("movie_id", True),
        ("movie_id", 1.0),
        ("movie_id", "1"),
        ("title", None),
        ("title", ""),
        ("title", " "),
        ("title", 123),
        ("title", "x" * (MAX_MOVIE_TITLE_LENGTH + 1)),
        ("synopsis", None),
        ("synopsis", ""),
        ("synopsis", " "),
        ("synopsis", 123),
        ("synopsis", "x" * (MAX_SYNOPSIS_LENGTH + 1)),
        ("release_year", MIN_RELEASE_YEAR - 1),
        ("release_year", MAX_RELEASE_YEAR + 1),
        ("release_year", "2000"),
        ("release_year", True),
        ("spoiler_free", 1),
        ("spoiler_free", "true"),
        ("metadata", None),
        ("metadata", {}),
    ],
)
def test_invalid_synopsis(
    metadata,
    field_name,
    value,
):

    parameters = {
        "movie_id": 1,
        "title": TEST_TITLE,
        "synopsis": TEST_SYNOPSIS,
        "metadata": metadata,
    }

    parameters[field_name] = value

    with pytest.raises(ValueError):

        GeneratedMovieSynopsis(
            **parameters
        )


def test_synopsis_serialization(synopsis):

    result = synopsis.to_dict()

    assert result["movie_id"] == 1
    assert result["title"] == TEST_TITLE
    assert result["synopsis"] == TEST_SYNOPSIS

    assert isinstance(
        result["metadata"],
        dict,
    )


def test_synopsis_deserialization(synopsis):

    restored = GeneratedMovieSynopsis.from_dict(
        synopsis.to_dict()
    )

    assert restored == synopsis

    assert isinstance(
        restored.metadata,
        GeminiGenerationMetadata,
    )


# ============================================================
# 26. RECOMMENDATION EXPLANATION TESTS
# ============================================================

def test_valid_explanation(explanation, metadata):

    assert explanation.movie_id == 1
    assert explanation.title == TEST_TITLE

    assert (
        explanation.explanation
        == TEST_EXPLANATION
    )

    assert explanation.metadata == metadata

    assert explanation.matching_genres == (
        "Sci-Fi",
        "Adventure",
    )


def test_explanation_default_values(metadata):

    explanation = RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=TEST_EXPLANATION,
        metadata=metadata,
    )

    assert explanation.recommendation_type == "hybrid"
    assert explanation.matching_genres == ()
    assert explanation.ai_generated is True
    assert not explanation.is_cached


@pytest.mark.parametrize(
    "recommendation_type",
    [
        "hybrid",
        "popularity",
        "content_based",
        "collaborative",
        "unavailable",
    ],
)
def test_valid_recommendation_type(
    metadata,
    recommendation_type,
):

    explanation = RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=TEST_EXPLANATION,
        metadata=metadata,
        recommendation_type=recommendation_type,
    )

    assert (
        explanation.recommendation_type
        == recommendation_type
    )


def test_explanation_matching_genre_normalization(
    metadata,
):

    explanation = RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=TEST_EXPLANATION,
        metadata=metadata,
        matching_genres=[
            "drama",
            "DRAMA",
            "comedy",
        ],
    )

    assert explanation.matching_genres == (
        "Drama",
        "Comedy",
    )


def test_maximum_explanation_length(metadata):

    text = "x" * MAX_EXPLANATION_LENGTH

    explanation = RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=text,
        metadata=metadata,
    )

    assert explanation.explanation == text


@pytest.mark.parametrize(
    "field_name,value",
    [
        ("movie_id", 0),
        ("movie_id", -1),
        ("movie_id", True),
        ("movie_id", "1"),
        ("title", None),
        ("title", ""),
        ("title", 123),
        ("title", "x" * (MAX_MOVIE_TITLE_LENGTH + 1)),
        ("explanation", None),
        ("explanation", ""),
        ("explanation", " "),
        ("explanation", 123),
        ("explanation", "x" * (MAX_EXPLANATION_LENGTH + 1)),
        ("recommendation_type", None),
        ("recommendation_type", ""),
        ("recommendation_type", "unknown"),
        ("recommendation_type", "HYBRID"),
        ("matching_genres", None),
        ("matching_genres", "Drama"),
        ("matching_genres", ["Unknown"]),
        ("matching_genres", [123]),
        ("metadata", None),
        ("metadata", {}),
    ],
)
def test_invalid_explanation(
    metadata,
    field_name,
    value,
):

    parameters = {
        "movie_id": 1,
        "title": TEST_TITLE,
        "explanation": TEST_EXPLANATION,
        "metadata": metadata,
    }

    parameters[field_name] = value

    with pytest.raises(ValueError):

        RecommendationExplanation(
            **parameters
        )


def test_explanation_serialization(explanation):

    result = explanation.to_dict()

    assert result["matching_genres"] == [
        "Sci-Fi",
        "Adventure",
    ]

    assert isinstance(
        result["metadata"],
        dict,
    )


def test_explanation_deserialization(explanation):

    restored = RecommendationExplanation.from_dict(
        explanation.to_dict()
    )

    assert restored == explanation


def test_explanation_cached_status():

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        source="cache",
    )

    explanation = RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=TEST_EXPLANATION,
        metadata=metadata,
    )

    assert explanation.is_cached


# ============================================================
# 27. ASSISTANT RESPONSE TESTS
# ============================================================

def test_valid_assistant_response(
    assistant,
    metadata,
    preferences,
):

    assert assistant.query == TEST_QUERY
    assert assistant.answer == TEST_ANSWER
    assert assistant.intent == "recommendation"
    assert assistant.metadata == metadata
    assert assistant.preferences == preferences
    assert assistant.recommended_movie_ids == (1, 2, 3)
    assert assistant.has_recommendations
    assert assistant.ai_generated is True


def test_assistant_default_values(metadata):

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="general_question",
        metadata=metadata,
    )

    assert response.preferences is None
    assert response.recommended_movie_ids == ()
    assert response.requires_clarification is False
    assert response.clarification_question is None
    assert not response.has_recommendations
    assert not response.is_cached


@pytest.mark.parametrize(
    "intent",
    SUPPORTED_ASSISTANT_INTENTS,
)
def test_valid_assistant_intents(metadata, intent):

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent=intent,
        metadata=metadata,
    )

    assert response.intent == intent


def test_assistant_movie_id_normalization(metadata):

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="recommendation",
        metadata=metadata,
        recommended_movie_ids=[3, 1, 3, 2],
    )

    assert response.recommended_movie_ids == (
        3,
        1,
        2,
    )


def test_assistant_text_normalization(metadata):

    response = MovieAssistantResponse(
        query=f"  {TEST_QUERY}  ",
        answer=f"  {TEST_ANSWER}  ",
        intent="recommendation",
        metadata=metadata,
    )

    assert response.query == TEST_QUERY
    assert response.answer == TEST_ANSWER


def test_maximum_assistant_query_length(metadata):

    query = "x" * MAX_QUERY_LENGTH

    response = MovieAssistantResponse(
        query=query,
        answer=TEST_ANSWER,
        intent="general_question",
        metadata=metadata,
    )

    assert response.query == query


def test_maximum_assistant_answer_length(metadata):

    answer = "x" * MAX_ASSISTANT_RESPONSE_LENGTH

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=answer,
        intent="general_question",
        metadata=metadata,
    )

    assert response.answer == answer


@pytest.mark.parametrize(
    "field_name,value",
    [
        ("query", None),
        ("query", ""),
        ("query", " "),
        ("query", 123),
        ("query", "x" * (MAX_QUERY_LENGTH + 1)),
        ("answer", None),
        ("answer", ""),
        ("answer", " "),
        ("answer", 123),
        ("answer", "x" * (MAX_ASSISTANT_RESPONSE_LENGTH + 1)),
        ("intent", None),
        ("intent", ""),
        ("intent", "unknown"),
        ("intent", "RECOMMENDATION"),
        ("metadata", None),
        ("metadata", {}),
        ("preferences", {}),
        ("preferences", []),
        ("preferences", "preferences"),
        ("recommended_movie_ids", None),
        ("recommended_movie_ids", "1"),
        ("recommended_movie_ids", [0]),
        ("recommended_movie_ids", [-1]),
        ("recommended_movie_ids", [True]),
        ("recommended_movie_ids", [1.0]),
        ("requires_clarification", None),
        ("requires_clarification", 1),
        ("requires_clarification", "true"),
    ],
)
def test_invalid_assistant_response(
    metadata,
    field_name,
    value,
):

    parameters = {
        "query": TEST_QUERY,
        "answer": TEST_ANSWER,
        "intent": "recommendation",
        "metadata": metadata,
    }

    parameters[field_name] = value

    with pytest.raises(ValueError):

        MovieAssistantResponse(
            **parameters
        )


# ============================================================
# 28. ASSISTANT CLARIFICATION TESTS
# ============================================================

def test_valid_clarification_request(metadata):

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="movie_search",
        metadata=metadata,
        requires_clarification=True,
        clarification_question="Which genre do you prefer?",
    )

    assert response.requires_clarification is True

    assert response.clarification_question == (
        "Which genre do you prefer?"
    )


def test_clarification_question_normalization(metadata):

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="movie_search",
        metadata=metadata,
        requires_clarification=True,
        clarification_question="  Which genre?  ",
    )

    assert response.clarification_question == "Which genre?"


@pytest.mark.parametrize(
    "question",
    [
        None,
        "",
        " ",
        123,
        True,
        [],
        "x" * (MAX_QUERY_LENGTH + 1),
    ],
)
def test_invalid_required_clarification(
    metadata,
    question,
):

    with pytest.raises(ValueError):

        MovieAssistantResponse(
            query=TEST_QUERY,
            answer=TEST_ANSWER,
            intent="movie_search",
            metadata=metadata,
            requires_clarification=True,
            clarification_question=question,
        )


def test_unexpected_clarification_question(metadata):

    with pytest.raises(ValueError):

        MovieAssistantResponse(
            query=TEST_QUERY,
            answer=TEST_ANSWER,
            intent="recommendation",
            metadata=metadata,
            requires_clarification=False,
            clarification_question="Which genre?",
        )


def test_assistant_cached_status():

    metadata = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        source="cache",
    )

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="recommendation",
        metadata=metadata,
    )

    assert response.is_cached


# ============================================================
# 29. ASSISTANT SERIALIZATION TESTS
# ============================================================

def test_assistant_serialization(assistant):

    result = assistant.to_dict()

    assert result["query"] == TEST_QUERY
    assert result["answer"] == TEST_ANSWER
    assert result["recommended_movie_ids"] == [1, 2, 3]

    assert isinstance(
        result["preferences"],
        dict,
    )

    assert isinstance(
        result["metadata"],
        dict,
    )

    assert isinstance(
        result["metadata"]["usage"],
        dict,
    )


def test_assistant_nested_deserialization(assistant):

    restored = MovieAssistantResponse.from_dict(
        assistant.to_dict()
    )

    assert restored == assistant

    assert isinstance(
        restored.preferences,
        MoviePreferences,
    )

    assert isinstance(
        restored.metadata,
        GeminiGenerationMetadata,
    )

    assert isinstance(
        restored.metadata.usage,
        GeminiTokenUsage,
    )


def test_assistant_without_preferences_serialization(
    metadata,
):

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="general_question",
        metadata=metadata,
    )

    result = response.to_dict()

    assert result["preferences"] is None

    assert MovieAssistantResponse.from_dict(
        result
    ) == response


def test_invalid_nested_preferences(assistant):

    data = assistant.to_dict()

    data["preferences"] = {
        "genres": ["Unknown"],
    }

    with pytest.raises(ValueError):

        MovieAssistantResponse.from_dict(data)


def test_invalid_nested_metadata(assistant):

    data = assistant.to_dict()

    data["metadata"] = {}

    with pytest.raises(ValueError):

        MovieAssistantResponse.from_dict(data)


# ============================================================
# 30. ALL MODEL SERIALIZATION TESTS
# ============================================================

MODEL_FIXTURES = [
    "usage",
    "metadata",
    "preferences",
    "synopsis",
    "explanation",
    "assistant",
]


@pytest.mark.parametrize(
    "fixture_name",
    MODEL_FIXTURES,
)
def test_model_json_round_trip(
    request,
    fixture_name,
):

    model = request.getfixturevalue(
        fixture_name
    )

    serialized = json.dumps(
        model.to_dict(),
        ensure_ascii=False,
        allow_nan=False,
    )

    restored = type(model).from_dict(
        json.loads(serialized)
    )

    assert restored == model


@pytest.mark.parametrize(
    "fixture_name",
    MODEL_FIXTURES,
)
def test_model_rejects_unexpected_fields(
    request,
    fixture_name,
):

    model = request.getfixturevalue(
        fixture_name
    )

    data = model.to_dict()

    data["unexpected_field"] = True

    with pytest.raises(ValueError):

        type(model).from_dict(data)


@pytest.mark.parametrize(
    "fixture_name",
    MODEL_FIXTURES,
)
@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        "",
        123,
        True,
    ],
)
def test_model_rejects_invalid_dictionary_types(
    request,
    fixture_name,
    data,
):

    model = request.getfixturevalue(
        fixture_name
    )

    with pytest.raises(ValueError):

        type(model).from_dict(data)


@pytest.mark.parametrize(
    "fixture_name,required_field",
    [
        ("usage", "input_tokens"),
        ("usage", "output_tokens"),
        ("usage", "total_tokens"),
        ("metadata", "model"),
        ("metadata", "generated_at"),
        ("synopsis", "movie_id"),
        ("synopsis", "title"),
        ("synopsis", "synopsis"),
        ("synopsis", "metadata"),
        ("explanation", "movie_id"),
        ("explanation", "title"),
        ("explanation", "explanation"),
        ("explanation", "metadata"),
        ("assistant", "query"),
        ("assistant", "answer"),
        ("assistant", "intent"),
        ("assistant", "metadata"),
    ],
)
def test_model_rejects_missing_required_fields(
    request,
    fixture_name,
    required_field,
):

    model = request.getfixturevalue(
        fixture_name
    )

    data = model.to_dict()

    del data[required_field]

    with pytest.raises(ValueError):

        type(model).from_dict(data)


# ============================================================
# 31. MODEL IMMUTABILITY TESTS
# ============================================================

@pytest.mark.parametrize(
    "fixture_name,attribute,value",
    [
        ("usage", "input_tokens", 999),
        ("usage", "output_tokens", 999),
        ("usage", "total_tokens", 999),
        ("metadata", "model", "another-model"),
        ("metadata", "language", "en-US"),
        ("metadata", "source", "cache"),
        ("metadata", "usage", None),
        ("preferences", "genres", ("Comedy",)),
        ("preferences", "excluded_genres", ()),
        ("preferences", "min_rating", 3.0),
        ("preferences", "limit", 5),
        ("preferences", "keywords", ("robots",)),
        ("synopsis", "movie_id", 999),
        ("synopsis", "title", "Modified title"),
        ("synopsis", "synopsis", "Modified synopsis"),
        ("synopsis", "metadata", None),
        ("explanation", "explanation", "Modified explanation"),
        ("explanation", "matching_genres", ()),
        ("explanation", "recommendation_type", "popularity"),
        ("assistant", "query", "Modified query"),
        ("assistant", "answer", "Modified answer"),
        ("assistant", "intent", "unsupported"),
        ("assistant", "preferences", None),
        ("assistant", "recommended_movie_ids", (999,)),
    ],
)
def test_model_is_immutable(
    request,
    fixture_name,
    attribute,
    value,
):

    model = request.getfixturevalue(
        fixture_name
    )

    with pytest.raises(FrozenInstanceError):

        setattr(
            model,
            attribute,
            value,
        )


@pytest.mark.parametrize(
    "fixture_name",
    MODEL_FIXTURES,
)
def test_model_uses_slots(
    request,
    fixture_name,
):

    model = request.getfixturevalue(
        fixture_name
    )

    assert not hasattr(model, "__dict__")


@pytest.mark.parametrize(
    "fixture_name",
    MODEL_FIXTURES,
)
def test_model_is_hashable(
    request,
    fixture_name,
):

    model = request.getfixturevalue(
        fixture_name
    )

    assert isinstance(
        hash(model),
        int,
    )


# ============================================================
# 32. INPUT COLLECTION ISOLATION TESTS
# ============================================================

def test_original_genre_list_isolation():

    genres = ["Drama", "Comedy"]

    preferences = MoviePreferences(
        genres=genres,
    )

    genres.append("Horror")

    assert preferences.genres == (
        "Drama",
        "Comedy",
    )


def test_original_excluded_genre_isolation():

    genres = ["Horror"]

    preferences = MoviePreferences(
        excluded_genres=genres,
    )

    genres.append("Comedy")

    assert preferences.excluded_genres == (
        "Horror",
    )


def test_original_keyword_list_isolation():

    keywords = ["Space"]

    preferences = MoviePreferences(
        keywords=keywords,
    )

    keywords.append("Robots")

    assert preferences.keywords == (
        "space",
    )


def test_original_movie_id_isolation(metadata):

    movie_ids = [1, 2]

    response = MovieAssistantResponse(
        query=TEST_QUERY,
        answer=TEST_ANSWER,
        intent="recommendation",
        metadata=metadata,
        recommended_movie_ids=movie_ids,
    )

    movie_ids.append(999)

    assert response.recommended_movie_ids == (
        1,
        2,
    )


def test_original_matching_genre_isolation(metadata):

    genres = ["Drama"]

    explanation = RecommendationExplanation(
        movie_id=1,
        title=TEST_TITLE,
        explanation=TEST_EXPLANATION,
        metadata=metadata,
        matching_genres=genres,
    )

    genres.append("Comedy")

    assert explanation.matching_genres == (
        "Drama",
    )


# ============================================================
# 33. SERIALIZATION ISOLATION TESTS
# ============================================================

def test_serialized_usage_isolation(usage):

    data = usage.to_dict()

    data["total_tokens"] = 999

    assert usage.total_tokens == 150


def test_serialized_metadata_isolation(metadata):

    data = metadata.to_dict()

    data["model"] = "modified-model"

    data["usage"]["total_tokens"] = 999

    assert metadata.model == TEST_MODEL
    assert metadata.usage.total_tokens == 150


def test_serialized_preferences_isolation(preferences):

    data = preferences.to_dict()

    data["genres"].append("Comedy")
    data["excluded_genres"].append("Drama")
    data["keywords"].append("robots")

    assert preferences.genres == (
        "Sci-Fi",
        "Adventure",
    )

    assert preferences.excluded_genres == (
        "Horror",
    )

    assert preferences.keywords == (
        "space",
        "time travel",
    )


def test_serialized_synopsis_isolation(synopsis):

    data = synopsis.to_dict()

    data["synopsis"] = "Modified synopsis."

    data["metadata"]["source"] = "cache"

    assert synopsis.synopsis == TEST_SYNOPSIS
    assert not synopsis.is_cached


def test_serialized_explanation_isolation(explanation):

    data = explanation.to_dict()

    data["matching_genres"].append("Drama")

    assert explanation.matching_genres == (
        "Sci-Fi",
        "Adventure",
    )


def test_serialized_assistant_isolation(assistant):

    data = assistant.to_dict()

    data["recommended_movie_ids"].append(999)

    data["preferences"]["genres"].append("Drama")

    data["metadata"]["usage"]["total_tokens"] = 999

    assert assistant.recommended_movie_ids == (
        1,
        2,
        3,
    )

    assert assistant.preferences.genres == (
        "Sci-Fi",
        "Adventure",
    )

    assert assistant.metadata.usage.total_tokens == 150


# ============================================================
# 34. MODEL EQUALITY TESTS
# ============================================================

@pytest.mark.parametrize(
    "fixture_name",
    MODEL_FIXTURES,
)
def test_equivalent_models_are_equal(
    request,
    fixture_name,
):

    original = request.getfixturevalue(
        fixture_name
    )

    restored = type(original).from_dict(
        original.to_dict()
    )

    assert original == restored
    assert original is not restored


def test_different_preferences_are_not_equal():

    first = MoviePreferences(
        genres=["Drama"],
    )

    second = MoviePreferences(
        genres=["Comedy"],
    )

    assert first != second


def test_generation_source_affects_equality():

    first = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        source="gemini",
    )

    second = GeminiGenerationMetadata(
        model=TEST_MODEL,
        generated_at=TEST_TIMESTAMP,
        source="cache",
    )

    assert first != second


def test_normalized_preferences_are_equal():

    first = MoviePreferences(
        genres=["drama", "DRAMA"],
        keywords=["  Space  "],
    )

    second = MoviePreferences(
        genres=["Drama"],
        keywords=["space"],
    )

    assert first == second


def test_all_model_types_are_distinct(all_models):

    assert len({
        type(model)
        for model in all_models
    }) == 6


# ============================================================
# 35. UNICODE AND JSON COMPATIBILITY TESTS
# ============================================================

def test_unicode_synopsis_serialization(metadata):

    synopsis = GeneratedMovieSynopsis(
        movie_id=1,
        title="Película de ficción",
        synopsis="Una historia de acción, emoción y fantasía.",
        metadata=metadata,
    )

    serialized = json.dumps(
        synopsis.to_dict(),
        ensure_ascii=False,
        allow_nan=False,
    )

    assert "Película" in serialized
    assert "acción" in serialized

    assert GeneratedMovieSynopsis.from_dict(
        json.loads(serialized)
    ) == synopsis


def test_unicode_keyword_normalization():

    preferences = MoviePreferences(
        keywords=[
            "  CIENCIA   FICCIÓN  ",
            "ciencia ficción",
        ],
    )

    assert preferences.keywords == (
        "ciencia ficción",
    )


def test_unicode_assistant_round_trip(metadata):

    response = MovieAssistantResponse(
        query="¿Qué película me recomiendas?",
        answer="Te recomiendo una película de ciencia ficción.",
        intent="recommendation",
        metadata=metadata,
    )

    data = json.loads(
        json.dumps(
            response.to_dict(),
            ensure_ascii=False,
            allow_nan=False,
        )
    )

    assert MovieAssistantResponse.from_dict(
        data
    ) == response
