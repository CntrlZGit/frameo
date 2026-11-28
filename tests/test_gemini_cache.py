
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Automated tests for the Gemini persistent cache."""

import hashlib
import json
import sqlite3

from contextlib import closing
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch

import pytest

from frameo.integrations.gemini.cache import (
    GeminiCache,
    GeminiCacheEntry,
    GeminiCacheError,
    GeminiCacheIntegrityError,
    GeminiCacheVersionError,
    DEFAULT_CACHE_PATH,
    DEFAULT_CACHE_TTL,
    MAX_CACHE_TTL,
    CACHE_SCHEMA_VERSION,
    MAX_CACHE_PAYLOAD_BYTES,
    CACHE_KEY_LENGTH,
    SUPPORTED_CACHE_TYPES,
    validate_cache_key,
    validate_cache_ttl,
    serialize_cache_payload,
    calculate_payload_hash,
    is_cacheable_prompt,
    generate_cache_key,
)

from frameo.integrations.gemini.exceptions import (
    GeminiError,
)

from frameo.integrations.gemini.prompts import (
    build_synopsis_prompt,
    build_preference_prompt,
    build_recommendation_explanation_prompt,
    build_intent_prompt,
    build_assistant_prompt,
)

from frameo.integrations.gemini.schemas import (
    GeminiTokenUsage,
    GeminiGenerationMetadata,
    GeneratedMovieSynopsis,
)


# ============================================================
# 01. TEST CONSTANTS
# ============================================================

MODEL = "gemini-3.5-flash-lite"

ALTERNATIVE_MODEL = "synthetic-alternative-model"

BASE_TIME = 1800000000

GENERATED_AT = "2027-01-15T08:00:00+00:00"

VALID_KEY = "a" * 64

CLOCK_PATH = (
    "frameo.integrations.gemini.cache.time.time"
)


# ============================================================
# 02. REUSABLE FIXTURES
# ============================================================

@pytest.fixture(autouse=True)
def prevent_real_api_requests():
    """Prevent accidental Gemini SDK initialization."""

    with patch(
        "google.genai.Client",
        side_effect=AssertionError(
            "Real Gemini API access is forbidden during cache tests."
        ),
    ) as sdk_client:

        yield

        sdk_client.assert_not_called()


@pytest.fixture
def movie():
    """Return a synthetic MovieLens movie context."""

    return {
        "movie_id": 1,
        "title": "Synthetic Movie",
        "release_year": 2005,
        "genres": ["Sci-Fi", "Adventure"],
        "average_rating": 4.2,
        "rating_count": 150,
    }


@pytest.fixture
def prompt_request(movie):
    """Return a valid synopsis prompt."""

    return build_synopsis_prompt(movie)


@pytest.fixture
def token_usage():
    """Return synthetic generation token usage."""

    return GeminiTokenUsage(
        input_tokens=100,
        output_tokens=80,
        total_tokens=180,
    )


@pytest.fixture
def metadata(token_usage):
    """Return valid generation metadata."""

    return GeminiGenerationMetadata(
        model=MODEL,
        generated_at=GENERATED_AT,
        language="es-ES",
        source="gemini",
        usage=token_usage,
    )


@pytest.fixture
def synopsis(movie, metadata):
    """Return a validated synthetic synopsis."""

    return GeneratedMovieSynopsis(
        movie_id=movie["movie_id"],
        title=movie["title"],
        release_year=movie["release_year"],
        synopsis=(
            "A fictional adventure involving explorers "
            "on an unknown planet."
        ),
        metadata=metadata,
        spoiler_free=True,
    )


@pytest.fixture
def cache(tmp_path):
    """Return an isolated persistent SQLite cache."""

    return GeminiCache(
        database_path=tmp_path / "gemini_cache.db"
    )


@pytest.fixture
def stored_key(cache, prompt_request, synopsis):
    """Store a valid synopsis and return its key."""

    return cache.set(
        prompt_request,
        synopsis,
    )


@pytest.fixture
def stored_entry(cache, stored_key):
    """Return a valid stored cache entry."""

    return cache.get_entry(stored_key)


@pytest.fixture
def generation_factory():
    """Create independent synthetic generation requests."""

    def create(
        movie_id=1,
        language="es-ES",
        model=MODEL,
        spoiler_free=True,
    ):

        movie = {
            "movie_id": movie_id,
            "title": f"Synthetic Movie {movie_id}",
            "release_year": 2005,
            "genres": ["Sci-Fi", "Adventure"],
            "average_rating": 4.2,
            "rating_count": 150,
        }

        request = build_synopsis_prompt(
            movie,
            language=language,
            spoiler_free=spoiler_free,
        )

        metadata = GeminiGenerationMetadata(
            model=model,
            generated_at=GENERATED_AT,
            language=language,
            source="gemini",
        )

        synopsis = GeneratedMovieSynopsis(
            movie_id=movie_id,
            title=movie["title"],
            release_year=movie["release_year"],
            synopsis=f"Synthetic synopsis for movie {movie_id}.",
            metadata=metadata,
            spoiler_free=spoiler_free,
        )

        return request, synopsis

    return create


# ============================================================
# 03. DATABASE TEST HELPERS
# ============================================================

def execute_sql(database_path, statement, parameters=()):
    """Execute a test SQL statement and return its rows."""

    with closing(
        sqlite3.connect(database_path)
    ) as connection:

        with connection:

            cursor = connection.execute(
                statement,
                parameters,
            )

            return cursor.fetchall()


def get_journal_mode(database_path):
    """Return the current SQLite journal mode."""

    return execute_sql(
        database_path,
        "PRAGMA journal_mode;",
    )[0][0]


def get_database_version(database_path):
    """Return the SQLite user version."""

    return execute_sql(
        database_path,
        "PRAGMA user_version;",
    )[0][0]


def replace_stored_payload(
    cache,
    cache_key,
    payload,
    update_hash=True,
):
    """Replace a cached payload to simulate corruption."""

    if update_hash:

        execute_sql(
            cache.database_path,
            """
            UPDATE gemini_cache
            SET payload = ?, payload_hash = ?
            WHERE cache_key = ?;
            """,
            (
                payload,
                calculate_payload_hash(payload),
                cache_key,
            ),
        )

    else:

        execute_sql(
            cache.database_path,
            """
            UPDATE gemini_cache
            SET payload = ?
            WHERE cache_key = ?;
            """,
            (
                payload,
                cache_key,
            ),
        )


def build_non_cacheable_requests(movie):
    """Return the supported non-cacheable prompt types."""

    query = "Recommend a synthetic movie."

    return [
        build_preference_prompt(query),
        build_intent_prompt(query),
        build_assistant_prompt(query),
        build_recommendation_explanation_prompt(movie),
    ]


# ============================================================
# 04. CACHE CONSTANTS
# ============================================================

@pytest.mark.parametrize(
    "actual, expected",
    [
        (
            DEFAULT_CACHE_PATH,
            Path("data/processed/gemini_cache.db"),
        ),
        (DEFAULT_CACHE_TTL, 604800),
        (MAX_CACHE_TTL, 2592000),
        (CACHE_SCHEMA_VERSION, 1),
        (MAX_CACHE_PAYLOAD_BYTES, 65536),
        (CACHE_KEY_LENGTH, 64),
        (SUPPORTED_CACHE_TYPES, ("synopsis",)),
    ],
)
def test_cache_constants(actual, expected):

    assert actual == expected


# ============================================================
# 05. CACHE EXCEPTION HIERARCHY
# ============================================================

@pytest.mark.parametrize(
    "exception_class, parent_class",
    [
        (GeminiCacheError, GeminiError),
        (GeminiCacheIntegrityError, GeminiCacheError),
        (GeminiCacheVersionError, GeminiCacheError),
        (GeminiCacheIntegrityError, GeminiError),
        (GeminiCacheVersionError, GeminiError),
    ],
)
def test_cache_exception_hierarchy(
    exception_class,
    parent_class,
):

    assert issubclass(
        exception_class,
        parent_class,
    )


@pytest.mark.parametrize(
    "exception_class",
    [
        GeminiCacheError,
        GeminiCacheIntegrityError,
        GeminiCacheVersionError,
    ],
)
def test_cache_exception_message(exception_class):

    error = exception_class("Synthetic cache error.")

    assert str(error) == "Synthetic cache error."


# ============================================================
# 06. CACHE KEY VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "value",
    [
        "0" * 64,
        "a" * 64,
        "f" * 64,
        "0123456789abcdef" * 4,
        hashlib.sha256(b"frameo").hexdigest(),
    ],
)
def test_valid_cache_keys(value):

    assert validate_cache_key(value) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        " ",
        123,
        True,
        False,
        [],
        {},
        b"a" * 64,
        "a" * 63,
        "a" * 65,
        "A" * 64,
        "z" * 64,
        "g" * 64,
        " " * 64,
        "a" * 63 + "\n",
        "a" * 63 + " ",
        "a" * 63 + "-",
        "a" * 63 + "_",
        "a" * 63 + "ñ",
    ],
)
def test_invalid_cache_keys(value):

    with pytest.raises(ValueError):

        validate_cache_key(value)


# ============================================================
# 07. TTL VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "value",
    [
        1,
        2,
        60,
        3600,
        86400,
        DEFAULT_CACHE_TTL,
        MAX_CACHE_TTL - 1,
        MAX_CACHE_TTL,
    ],
)
def test_valid_cache_ttls(value):

    assert validate_cache_ttl(value) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        0,
        -1,
        -100,
        MAX_CACHE_TTL + 1,
        10**100,
        True,
        False,
        1.0,
        60.0,
        60.5,
        "60",
        "",
        [],
        {},
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_cache_ttls(value):

    with pytest.raises(ValueError):

        validate_cache_ttl(value)


# ============================================================
# 08. DETERMINISTIC JSON SERIALIZATION
# ============================================================

@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"value": None},
        {"value": True},
        {"value": False},
        {"value": 42},
        {"value": 4.5},
        {"value": "Frameo"},
        {"value": "Película de ciencia ficción"},
        {"value": ["Action", "Comedy"]},
        {"value": {"nested": "value"}},
        {"value": "日本語"},
        {"value": "🎬"},
    ],
)
def test_cache_payload_serialization(payload):

    serialized = serialize_cache_payload(payload)

    assert isinstance(serialized, str)

    assert json.loads(serialized) == payload


def test_cache_serialization_is_deterministic():

    first = {
        "title": "Synthetic Movie",
        "year": 2005,
        "genres": ["Action", "Adventure"],
    }

    second = dict(
        reversed(list(first.items()))
    )

    assert (
        serialize_cache_payload(first)
        == serialize_cache_payload(second)
    )


def test_cache_serialization_uses_sorted_keys():

    assert serialize_cache_payload(
        {"b": 2, "a": 1}
    ) == '{"a":1,"b":2}'


def test_cache_serialization_preserves_unicode():

    result = serialize_cache_payload(
        {"title": "Película 🎬"}
    )

    assert "Película 🎬" in result


@pytest.mark.parametrize(
    "payload",
    [
        None,
        "",
        "invalid",
        [],
        [1, 2],
        123,
        True,
        (1, 2),
        {1: "value"},
        {None: "value"},
        {True: "value"},
        {"value": object()},
        {"value": {1, 2}},
        {"value": b"bytes"},
        {"value": float("nan")},
        {"value": float("inf")},
        {"value": float("-inf")},
        {"value": "\ud800"},
        {"value": "x" * MAX_CACHE_PAYLOAD_BYTES},
    ],
)
def test_invalid_cache_payloads(payload):

    with pytest.raises(ValueError):

        serialize_cache_payload(payload)


def test_circular_cache_payload_rejected():

    payload = {}

    payload["self"] = payload

    with pytest.raises(ValueError):

        serialize_cache_payload(payload)


def test_cache_payload_exact_size_limit():

    overhead = len(
        serialize_cache_payload(
            {"value": ""}
        ).encode("utf-8")
    )

    payload = {
        "value": "x" * (
            MAX_CACHE_PAYLOAD_BYTES - overhead
        )
    }

    result = serialize_cache_payload(payload)

    assert len(
        result.encode("utf-8")
    ) == MAX_CACHE_PAYLOAD_BYTES


def test_cache_payload_size_limit_exceeded():

    overhead = len(
        serialize_cache_payload(
            {"value": ""}
        ).encode("utf-8")
    )

    payload = {
        "value": "x" * (
            MAX_CACHE_PAYLOAD_BYTES - overhead + 1
        )
    }

    with pytest.raises(ValueError):

        serialize_cache_payload(payload)


def test_cache_payload_limit_uses_utf8_bytes():

    payload = {
        "value": "🎬" * 20000,
    }

    with pytest.raises(ValueError):

        serialize_cache_payload(payload)


# ============================================================
# 09. SHA-256 PAYLOAD HASHING
# ============================================================

@pytest.mark.parametrize(
    "value",
    [
        "",
        "abc",
        "Frameo",
        "Película",
        "🎬",
        '{"title":"Synthetic Movie"}',
    ],
)
def test_payload_hash_matches_hashlib(value):

    assert calculate_payload_hash(value) == (
        hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()
    )


def test_known_sha256_reference_digest():

    assert calculate_payload_hash("abc") == (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )


def test_modified_payload_changes_hash():

    assert (
        calculate_payload_hash("Original")
        != calculate_payload_hash("Modified")
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        123,
        True,
        False,
        [],
        {},
        b"bytes",
        "\ud800",
    ],
)
def test_invalid_payload_hash_inputs(value):

    with pytest.raises(ValueError):

        calculate_payload_hash(value)


# ============================================================
# 10. CACHE ELIGIBILITY
# ============================================================

def test_synopsis_prompt_is_cacheable(prompt_request):

    assert is_cacheable_prompt(prompt_request) is True


@pytest.mark.parametrize(
    "index",
    range(4),
)
def test_non_cacheable_prompt_types(movie, index):

    request = build_non_cacheable_requests(movie)[index]

    assert is_cacheable_prompt(request) is False


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        [],
        "",
        "synopsis",
        123,
        True,
    ],
)
def test_invalid_cache_eligibility_input(value):

    with pytest.raises(ValueError):

        is_cacheable_prompt(value)


# ============================================================
# 11. DETERMINISTIC CACHE KEY GENERATION
# ============================================================

def test_generated_key_has_valid_format(prompt_request):

    key = generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )

    assert len(key) == 64

    assert validate_cache_key(key) == key


def test_identical_requests_generate_identical_keys(
    prompt_request,
):

    first = generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )

    second = generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )

    assert first == second


def test_rebuilt_requests_generate_identical_keys(movie):

    first = build_synopsis_prompt(movie)

    second = build_synopsis_prompt(movie)

    assert generate_cache_key(
        first,
        MODEL,
        1,
    ) == generate_cache_key(
        second,
        MODEL,
        1,
    )


def test_movie_dictionary_order_independence(movie):

    reordered = dict(
        reversed(list(movie.items()))
    )

    assert generate_cache_key(
        build_synopsis_prompt(movie),
        MODEL,
        1,
    ) == generate_cache_key(
        build_synopsis_prompt(reordered),
        MODEL,
        1,
    )


@pytest.mark.parametrize(
    "movie_id",
    [2, 3, 999, 100000],
)
def test_movie_identifier_changes_cache_key(
    prompt_request,
    movie_id,
):

    assert generate_cache_key(
        prompt_request,
        MODEL,
        movie_id,
    ) != generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )


@pytest.mark.parametrize(
    "model",
    [
        ALTERNATIVE_MODEL,
        "synthetic-model-v2",
        "synthetic-model-v3",
    ],
)
def test_model_changes_cache_key(
    prompt_request,
    model,
):

    assert generate_cache_key(
        prompt_request,
        model,
        1,
    ) != generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )


@pytest.mark.parametrize(
    "language",
    ["en-US", "fr-FR", "de-DE", "ja-JP"],
)
def test_language_changes_cache_key(movie, language):

    assert generate_cache_key(
        build_synopsis_prompt(
            movie,
            language=language,
        ),
        MODEL,
        1,
    ) != generate_cache_key(
        build_synopsis_prompt(movie),
        MODEL,
        1,
    )


def test_spoiler_preference_changes_cache_key(movie):

    assert generate_cache_key(
        build_synopsis_prompt(
            movie,
            spoiler_free=True,
        ),
        MODEL,
        1,
    ) != generate_cache_key(
        build_synopsis_prompt(
            movie,
            spoiler_free=False,
        ),
        MODEL,
        1,
    )


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("version", "2.0.0"),
        ("version", "3.0.0"),
        ("temperature", 0.0),
        ("temperature", 0.7),
        ("temperature", 1.0),
        ("max_output_tokens", 128),
        ("max_output_tokens", 256),
        ("max_output_tokens", 1024),
        ("system_instruction", "Synthetic alternative instruction."),
        ("prompt", "Synthetic alternative prompt."),
    ],
)
def test_generation_parameters_change_cache_key(
    prompt_request,
    field_name,
    value,
):

    modified_request = replace(
        prompt_request,
        **{field_name: value},
    )

    assert generate_cache_key(
        modified_request,
        MODEL,
        1,
    ) != generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("title", "Another Movie"),
        ("release_year", 2006),
        ("release_year", None),
        ("genres", ["Comedy"]),
        ("genres", ["Drama", "Romance"]),
        ("genres", []),
    ],
)
def test_movie_context_changes_cache_key(
    movie,
    field_name,
    value,
):

    modified_movie = {
        **movie,
        field_name: value,
    }

    assert generate_cache_key(
        build_synopsis_prompt(modified_movie),
        MODEL,
        1,
    ) != generate_cache_key(
        build_synopsis_prompt(movie),
        MODEL,
        1,
    )


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("average_rating", 4.8),
        ("rating_count", 500),
        ("tmdb_metadata", {"overview": "External content"}),
        ("api_key", "SYNTHETIC_SECRET"),
        ("internal_notes", "Synthetic internal notes"),
        ("user_history", ["Synthetic private message"]),
    ],
)
def test_irrelevant_fields_do_not_change_synopsis_key(
    movie,
    field_name,
    value,
):

    modified_movie = {
        **movie,
        field_name: value,
    }

    assert generate_cache_key(
        build_synopsis_prompt(modified_movie),
        MODEL,
        1,
    ) == generate_cache_key(
        build_synopsis_prompt(movie),
        MODEL,
        1,
    )


# ============================================================
# 12. INVALID CACHE KEY PARAMETERS
# ============================================================

@pytest.mark.parametrize(
    "model",
    [
        None,
        "",
        " ",
        123,
        True,
        [],
        {},
        "invalid model name",
        "invalid\tmodel",
        "invalid\nmodel",
        "x" * 201,
    ],
)
def test_invalid_cache_key_model(
    prompt_request,
    model,
):

    with pytest.raises(ValueError):

        generate_cache_key(
            prompt_request,
            model,
            1,
        )


@pytest.mark.parametrize(
    "movie_id",
    [
        None,
        0,
        -1,
        True,
        False,
        1.0,
        "1",
        [],
        {},
    ],
)
def test_invalid_cache_key_movie_identifier(
    prompt_request,
    movie_id,
):

    with pytest.raises(ValueError):

        generate_cache_key(
            prompt_request,
            MODEL,
            movie_id,
        )


@pytest.mark.parametrize(
    "request_value",
    [
        None,
        {},
        [],
        "",
        "invalid",
        123,
        True,
    ],
)
def test_invalid_cache_key_prompt_request(request_value):

    with pytest.raises(ValueError):

        generate_cache_key(
            request_value,
            MODEL,
            1,
        )


@pytest.mark.parametrize(
    "index",
    range(4),
)
def test_non_cacheable_key_generation_rejected(
    movie,
    index,
):

    request = build_non_cacheable_requests(movie)[index]

    with pytest.raises(ValueError):

        generate_cache_key(
            request,
            MODEL,
            1,
        )


# ============================================================
# 13. DATABASE INITIALIZATION
# ============================================================

def test_cache_database_creation(tmp_path):

    database_path = (
        tmp_path
        / "nested"
        / "cache"
        / "gemini_cache.db"
    )

    cache = GeminiCache(database_path)

    assert database_path.is_file()

    assert database_path.parent.is_dir()

    assert cache.database_path == database_path


def test_string_database_path_supported(tmp_path):

    database_path = tmp_path / "cache.db"

    cache = GeminiCache(str(database_path))

    assert cache.database_path == database_path


def test_default_cache_ttl(cache):

    assert cache.ttl == DEFAULT_CACHE_TTL


@pytest.mark.parametrize(
    "ttl",
    [1, 60, 3600, DEFAULT_CACHE_TTL, MAX_CACHE_TTL],
)
def test_custom_cache_ttl(tmp_path, ttl):

    cache = GeminiCache(
        tmp_path / "cache.db",
        ttl=ttl,
    )

    assert cache.ttl == ttl


def test_cache_database_uses_wal(cache):

    assert get_journal_mode(
        cache.database_path
    ) == "wal"


def test_cache_database_schema_version(cache):

    assert get_database_version(
        cache.database_path
    ) == CACHE_SCHEMA_VERSION


def test_cache_database_tables(cache):

    rows = execute_sql(
        cache.database_path,
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%';
        """,
    )

    assert rows == [("gemini_cache",)]


def test_cache_database_columns(cache):

    rows = execute_sql(
        cache.database_path,
        "PRAGMA table_info(gemini_cache);",
    )

    assert {row[1] for row in rows} == {
        "cache_key",
        "prompt_type",
        "model",
        "prompt_version",
        "language",
        "payload",
        "payload_hash",
        "cached_at",
        "expires_at",
    }


def test_cache_database_primary_key(cache):

    rows = execute_sql(
        cache.database_path,
        "PRAGMA table_info(gemini_cache);",
    )

    primary_keys = [
        row[1]
        for row in rows
        if row[5] > 0
    ]

    assert primary_keys == ["cache_key"]


@pytest.mark.parametrize(
    "index_name",
    [
        "idx_gemini_cache_expires_at",
        "idx_gemini_cache_prompt_type",
        "idx_gemini_cache_model",
    ],
)
def test_required_cache_indexes(cache, index_name):

    rows = execute_sql(
        cache.database_path,
        "PRAGMA index_list(gemini_cache);",
    )

    assert index_name in {
        row[1]
        for row in rows
    }


def test_initial_database_integrity(cache):

    assert cache.check_integrity() is True


def test_initial_sqlite_integrity(cache):

    assert execute_sql(
        cache.database_path,
        "PRAGMA integrity_check;",
    ) == [("ok",)]


def test_database_reinitialization(cache):

    reopened = GeminiCache(
        cache.database_path
    )

    assert reopened.database_path == cache.database_path

    assert reopened.check_integrity() is True

    assert get_journal_mode(
        reopened.database_path
    ) == "wal"


# ============================================================
# 14. INVALID DATABASE CONFIGURATION
# ============================================================

@pytest.mark.parametrize(
    "database_path",
    [
        None,
        "",
        " ",
        "\t",
        123,
        True,
        False,
        [],
        {},
        ":memory:",
        Path(":memory:"),
    ],
)
def test_invalid_database_paths(database_path):

    with pytest.raises(ValueError):

        GeminiCache(database_path)


@pytest.mark.parametrize(
    "ttl",
    [
        None,
        0,
        -1,
        True,
        False,
        60.0,
        "60",
        MAX_CACHE_TTL + 1,
    ],
)
def test_invalid_constructor_ttl(tmp_path, ttl):

    database_path = tmp_path / "cache.db"

    with pytest.raises(ValueError):

        GeminiCache(
            database_path,
            ttl=ttl,
        )

    assert not database_path.exists()


def test_invalid_sqlite_database_file(tmp_path):

    database_path = tmp_path / "invalid.db"

    database_path.write_text(
        "This is not a SQLite database.",
        encoding="utf-8",
    )

    with pytest.raises(GeminiCacheError):

        GeminiCache(database_path)


def test_invalid_database_parent_directory(tmp_path):

    blocked_parent = tmp_path / "blocked_parent"

    blocked_parent.write_text(
        "Synthetic file.",
        encoding="utf-8",
    )

    with pytest.raises(GeminiCacheError):

        GeminiCache(
            blocked_parent / "cache.db"
        )


def test_directory_used_as_database_path(tmp_path):

    with pytest.raises(GeminiCacheError):

        GeminiCache(tmp_path)


# ============================================================
# 15. DATABASE PROTECTION REGRESSION TESTS
# ============================================================

@pytest.mark.parametrize(
    "version",
    [2, 10, 999, 1000],
)
def test_unsupported_database_version_preserved(
    tmp_path,
    version,
):

    database_path = tmp_path / "unsupported.db"

    execute_sql(
        database_path,
        "PRAGMA journal_mode = DELETE;",
    )

    execute_sql(
        database_path,
        f"PRAGMA user_version = {version};",
    )

    with pytest.raises(GeminiCacheVersionError):

        GeminiCache(database_path)

    assert get_database_version(
        database_path
    ) == version

    assert get_journal_mode(
        database_path
    ) == "delete"

    assert execute_sql(
        database_path,
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table';
        """,
    ) == []


@pytest.mark.parametrize(
    "version",
    [0, CACHE_SCHEMA_VERSION],
)
def test_unrelated_database_is_preserved(
    tmp_path,
    version,
):

    database_path = tmp_path / "unrelated.db"

    execute_sql(
        database_path,
        "PRAGMA journal_mode = DELETE;",
    )

    execute_sql(
        database_path,
        f"PRAGMA user_version = {version};",
    )

    execute_sql(
        database_path,
        """
        CREATE TABLE unrelated_data (
            id INTEGER PRIMARY KEY,
            value TEXT NOT NULL
        );
        """,
    )

    execute_sql(
        database_path,
        """
        INSERT INTO unrelated_data
        VALUES (1, 'preserved');
        """,
    )

    with pytest.raises(GeminiCacheVersionError):

        GeminiCache(database_path)

    assert get_journal_mode(
        database_path
    ) == "delete"

    assert get_database_version(
        database_path
    ) == version

    assert execute_sql(
        database_path,
        "SELECT * FROM unrelated_data;",
    ) == [(1, "preserved")]

    assert execute_sql(
        database_path,
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table';
        """,
    ) == [("unrelated_data",)]


@pytest.mark.parametrize(
    "version",
    [0, CACHE_SCHEMA_VERSION],
)
def test_malformed_cache_schema_is_preserved(
    tmp_path,
    version,
):

    database_path = tmp_path / "malformed.db"

    execute_sql(
        database_path,
        "PRAGMA journal_mode = DELETE;",
    )

    execute_sql(
        database_path,
        f"PRAGMA user_version = {version};",
    )

    execute_sql(
        database_path,
        """
        CREATE TABLE gemini_cache (
            cache_key TEXT PRIMARY KEY,
            payload TEXT
        );
        """,
    )

    execute_sql(
        database_path,
        """
        INSERT INTO gemini_cache
        VALUES ('synthetic-key', 'preserved');
        """,
    )

    with pytest.raises(GeminiCacheIntegrityError):

        GeminiCache(database_path)

    assert get_journal_mode(
        database_path
    ) == "delete"

    assert get_database_version(
        database_path
    ) == version

    assert execute_sql(
        database_path,
        "SELECT * FROM gemini_cache;",
    ) == [("synthetic-key", "preserved")]

    rows = execute_sql(
        database_path,
        "PRAGMA table_info(gemini_cache);",
    )

    assert {row[1] for row in rows} == {
        "cache_key",
        "payload",
    }


# ============================================================
# 16. CACHE ENTRY MODEL VALIDATION
# ============================================================

def test_cache_entry_model(stored_entry):

    assert isinstance(
        stored_entry,
        GeminiCacheEntry,
    )


@pytest.mark.parametrize(
    "field_name",
    [
        "cache_key",
        "prompt_type",
        "model",
        "prompt_version",
        "language",
        "synopsis",
        "cached_at",
        "expires_at",
    ],
)
def test_cache_entry_is_immutable(
    stored_entry,
    field_name,
):

    with pytest.raises(FrozenInstanceError):

        setattr(
            stored_entry,
            field_name,
            None,
        )


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("cache_key", None),
        ("cache_key", "invalid"),
        ("prompt_type", "assistant"),
        ("prompt_type", ""),
        ("model", None),
        ("model", ""),
        ("model", ALTERNATIVE_MODEL),
        ("model", "x" * 201),
        ("prompt_version", None),
        ("prompt_version", ""),
        ("prompt_version", "x" * 51),
        ("language", ""),
        ("language", "en-US"),
        ("language", "x" * 36),
        ("synopsis", None),
        ("synopsis", {}),
        ("cached_at", -1),
        ("cached_at", True),
        ("cached_at", 1.0),
        ("expires_at", 0),
        ("expires_at", -1),
        ("expires_at", True),
        ("expires_at", "123"),
    ],
)
def test_invalid_cache_entry_fields(
    stored_entry,
    field_name,
    value,
):

    with pytest.raises(ValueError):

        replace(
            stored_entry,
            **{field_name: value},
        )


@pytest.mark.parametrize(
    "offset",
    [0, -1, -100],
)
def test_invalid_cache_entry_expiration(
    stored_entry,
    offset,
):

    with pytest.raises(ValueError):

        replace(
            stored_entry,
            expires_at=(
                stored_entry.cached_at + offset
            ),
        )


def test_cache_entry_ttl(stored_entry):

    assert stored_entry.ttl == DEFAULT_CACHE_TTL


def test_cache_entry_to_dict(stored_entry):

    result = stored_entry.to_dict()

    assert result["cache_key"] == stored_entry.cache_key

    assert result["prompt_type"] == "synopsis"

    assert result["model"] == MODEL

    assert result["synopsis"] == (
        stored_entry.synopsis.to_dict()
    )

    assert result["ttl"] == DEFAULT_CACHE_TTL

    assert result["is_expired"] is False

    assert isinstance(
        json.dumps(result),
        str,
    )


# ============================================================
# 17. CACHE STORAGE AND RETRIEVAL
# ============================================================

def test_initial_cache_miss(cache, prompt_request):

    assert cache.get(
        prompt_request,
        MODEL,
        1,
    ) is None


def test_initial_raw_cache_miss(cache):

    assert cache.get_entry(VALID_KEY) is None


def test_initial_cache_existence(cache):

    assert cache.exists(VALID_KEY) is False


def test_cache_write_returns_expected_key(
    cache,
    prompt_request,
    synopsis,
):

    key = cache.set(
        prompt_request,
        synopsis,
    )

    assert key == generate_cache_key(
        prompt_request,
        MODEL,
        1,
    )


def test_stored_entry_exists(cache, stored_key):

    assert cache.exists(stored_key) is True


def test_stored_entry_preserves_original_synopsis(
    stored_entry,
    synopsis,
):

    assert stored_entry.synopsis == synopsis


def test_stored_entry_preserves_prompt_version(
    stored_entry,
    prompt_request,
):

    assert (
        stored_entry.prompt_version
        == prompt_request.version
    )


def test_stored_entry_preserves_generation_source(
    stored_entry,
):

    assert stored_entry.synopsis.metadata.source == "gemini"


def test_cache_hit_returns_synopsis(
    cache,
    prompt_request,
    stored_key,
):

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert isinstance(
        result,
        GeneratedMovieSynopsis,
    )


def test_cache_hit_identifies_cached_source(
    cache,
    prompt_request,
    stored_key,
):

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert result.metadata.source == "cache"

    assert result.is_cached is True


def test_cache_hit_preserves_original_generation(
    cache,
    prompt_request,
    synopsis,
    stored_key,
):

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    expected = replace(
        synopsis,
        metadata=replace(
            synopsis.metadata,
            source="cache",
        ),
    )

    assert result == expected


def test_cache_hit_preserves_token_usage(
    cache,
    prompt_request,
    token_usage,
    stored_key,
):

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert result.metadata.usage == token_usage


def test_cache_hit_preserves_generation_timestamp(
    cache,
    prompt_request,
    metadata,
    stored_key,
):

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert (
        result.metadata.generated_at
        == metadata.generated_at
    )


def test_cache_hit_preserves_ai_transparency(
    cache,
    prompt_request,
    stored_key,
):

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert result.ai_generated is True

    assert result.factual_verification == "unverified"


def test_cache_lookup_does_not_mutate_original_synopsis(
    cache,
    prompt_request,
    synopsis,
    stored_key,
):

    cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert synopsis.metadata.source == "gemini"

    assert synopsis.is_cached is False


def test_stored_payload_hash(
    cache,
    stored_key,
):

    payload, payload_hash = execute_sql(
        cache.database_path,
        """
        SELECT payload, payload_hash
        FROM gemini_cache
        WHERE cache_key = ?;
        """,
        (stored_key,),
    )[0]

    assert calculate_payload_hash(payload) == payload_hash


def test_persistence_after_reinitialization(
    cache,
    prompt_request,
    stored_key,
):

    original = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    reopened = GeminiCache(
        cache.database_path
    )

    assert reopened.exists(stored_key)

    assert reopened.get(
        prompt_request,
        MODEL,
        1,
    ) == original

    assert reopened.check_integrity() is True


def test_upsert_replaces_existing_synopsis(
    cache,
    prompt_request,
    synopsis,
    stored_key,
):

    updated = replace(
        synopsis,
        synopsis="Updated synthetic synopsis.",
    )

    updated_key = cache.set(
        prompt_request,
        updated,
    )

    result = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    assert updated_key == stored_key

    assert result.synopsis == updated.synopsis

    assert cache.get_stats()["total_entries"] == 1


# ============================================================
# 18. CACHE LOOKUP ISOLATION
# ============================================================

@pytest.mark.parametrize(
    "movie_id",
    [2, 3, 999],
)
def test_different_movie_identifier_cache_miss(
    cache,
    prompt_request,
    stored_key,
    movie_id,
):

    assert cache.get(
        prompt_request,
        MODEL,
        movie_id,
    ) is None


@pytest.mark.parametrize(
    "model",
    [
        ALTERNATIVE_MODEL,
        "synthetic-model-v2",
    ],
)
def test_different_model_cache_miss(
    cache,
    prompt_request,
    stored_key,
    model,
):

    assert cache.get(
        prompt_request,
        model,
        1,
    ) is None


@pytest.mark.parametrize(
    "language",
    ["en-US", "fr-FR", "de-DE"],
)
def test_different_language_cache_miss(
    cache,
    movie,
    stored_key,
    language,
):

    request = build_synopsis_prompt(
        movie,
        language=language,
    )

    assert cache.get(
        request,
        MODEL,
        1,
    ) is None


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("version", "2.0.0"),
        ("temperature", 0.7),
        ("max_output_tokens", 256),
        ("system_instruction", "Alternative instruction."),
    ],
)
def test_different_generation_parameters_cache_miss(
    cache,
    prompt_request,
    stored_key,
    field_name,
    value,
):

    modified_request = replace(
        prompt_request,
        **{field_name: value},
    )

    assert cache.get(
        modified_request,
        MODEL,
        1,
    ) is None


def test_different_spoiler_preference_cache_miss(
    cache,
    movie,
    stored_key,
):

    request = build_synopsis_prompt(
        movie,
        spoiler_free=False,
    )

    assert cache.get(
        request,
        MODEL,
        1,
    ) is None


# ============================================================
# 19. TTL AND EXPIRATION
# ============================================================

@pytest.mark.parametrize(
    "ttl",
    [1, 60, 3600, DEFAULT_CACHE_TTL, MAX_CACHE_TTL],
)
def test_cache_entry_timestamps(
    cache,
    prompt_request,
    synopsis,
    ttl,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        key = cache.set(
            prompt_request,
            synopsis,
            ttl=ttl,
        )

        entry = cache.get_entry(key)

        assert entry.cached_at == BASE_TIME

        assert entry.expires_at == BASE_TIME + ttl

        assert entry.ttl == ttl

        assert entry.is_expired is False


@pytest.mark.parametrize(
    "ttl",
    [1, 60, 3600, DEFAULT_CACHE_TTL, MAX_CACHE_TTL],
)
@pytest.mark.parametrize(
    "offset",
    [-1, 0, 1, 100],
)
def test_cache_expiration_boundary(
    cache,
    prompt_request,
    synopsis,
    ttl,
    offset,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        key = cache.set(
            prompt_request,
            synopsis,
            ttl=ttl,
        )

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + ttl + offset,
    ):

        result = cache.get(
            prompt_request,
            MODEL,
            1,
        )

        raw_entry = cache.get_entry(
            key,
            include_expired=True,
        )

        if offset < 0:

            assert result is not None

            assert cache.exists(key)

            assert raw_entry.is_expired is False

        else:

            assert result is None

            assert cache.exists(key) is False

            assert cache.get_entry(key) is None

            assert raw_entry.is_expired is True

            assert cache.exists(
                key,
                include_expired=True,
            )


def test_expired_entry_remains_stored(
    cache,
    prompt_request,
    synopsis,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        cache.set(
            prompt_request,
            synopsis,
            ttl=60,
        )

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + 60,
    ):

        stats = cache.get_stats()

        assert stats["total_entries"] == 1

        assert stats["active_entries"] == 0

        assert stats["expired_entries"] == 1


def test_expired_entry_retains_payload_integrity(
    cache,
    prompt_request,
    synopsis,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        cache.set(
            prompt_request,
            synopsis,
            ttl=60,
        )

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + 120,
    ):

        assert cache.check_integrity() is True


def test_refresh_expired_cache_entry(
    cache,
    prompt_request,
    synopsis,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        original_key = cache.set(
            prompt_request,
            synopsis,
            ttl=60,
        )

    refreshed_time = BASE_TIME + 120

    updated = replace(
        synopsis,
        synopsis="Refreshed synthetic synopsis.",
    )

    with patch(
        CLOCK_PATH,
        return_value=refreshed_time,
    ):

        refreshed_key = cache.set(
            prompt_request,
            updated,
            ttl=3600,
        )

        entry = cache.get_entry(refreshed_key)

        assert refreshed_key == original_key

        assert entry.cached_at == refreshed_time

        assert entry.expires_at == refreshed_time + 3600

        assert entry.synopsis == updated

        assert cache.get_stats()["total_entries"] == 1


def test_stored_ttl_survives_reinitialization(
    cache,
    prompt_request,
    synopsis,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        key = cache.set(
            prompt_request,
            synopsis,
            ttl=3600,
        )

        reopened = GeminiCache(
            cache.database_path,
            ttl=60,
        )

        assert reopened.ttl == 60

        assert reopened.get_entry(key).ttl == 3600


# ============================================================
# 20. CACHE PAYLOAD CORRUPTION DETECTION
# ============================================================

def test_modified_payload_with_original_hash_rejected(
    cache,
    stored_key,
    synopsis,
):

    payload = synopsis.to_dict()

    payload["synopsis"] = "Modified synthetic content."

    replace_stored_payload(
        cache,
        stored_key,
        serialize_cache_payload(payload),
        update_hash=False,
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


@pytest.mark.parametrize(
    "invalid_hash",
    [
        "z" * 64,
        "A" * 64,
        " " * 64,
        "0" * 64,
    ],
)
def test_invalid_stored_payload_hash(
    cache,
    stored_key,
    invalid_hash,
):

    execute_sql(
        cache.database_path,
        """
        UPDATE gemini_cache
        SET payload_hash = ?
        WHERE cache_key = ?;
        """,
        (
            invalid_hash,
            stored_key,
        ),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


@pytest.mark.parametrize(
    "payload",
    [
        "",
        " ",
        '{"movie_id":',
        '{"invalid":}',
        "[]",
        "[1,2]",
        "null",
        "true",
        "123",
        '"invalid"',
        "{}",
    ],
)
def test_invalid_stored_json_payload(
    cache,
    stored_key,
    payload,
):

    replace_stored_payload(
        cache,
        stored_key,
        payload,
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("movie_id", -1),
        ("movie_id", 0),
        ("movie_id", True),
        ("movie_id", "1"),
        ("title", ""),
        ("title", None),
        ("title", "x" * 501),
        ("release_year", 1700),
        ("release_year", 2200),
        ("release_year", True),
        ("synopsis", ""),
        ("synopsis", None),
        ("synopsis", "x" * 4001),
        ("spoiler_free", 1),
        ("spoiler_free", "true"),
        ("metadata", None),
        ("metadata", {}),
        ("unexpected_field", True),
    ],
)
def test_semantically_invalid_cached_payload(
    cache,
    stored_key,
    synopsis,
    field_name,
    value,
):

    payload = synopsis.to_dict()

    payload[field_name] = value

    replace_stored_payload(
        cache,
        stored_key,
        serialize_cache_payload(payload),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


@pytest.mark.parametrize(
    "field_name",
    [
        "movie_id",
        "title",
        "synopsis",
        "metadata",
    ],
)
def test_missing_required_cached_payload_field(
    cache,
    stored_key,
    synopsis,
    field_name,
):

    payload = synopsis.to_dict()

    del payload[field_name]

    replace_stored_payload(
        cache,
        stored_key,
        serialize_cache_payload(payload),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("model", ""),
        ("model", ALTERNATIVE_MODEL),
        ("language", ""),
        ("language", "en-US"),
        ("source", "cache"),
        ("source", "invalid"),
        ("generated_at", "invalid"),
        ("generated_at", "2027-01-15T08:00:00"),
        ("usage", {}),
        (
            "usage",
            {
                "input_tokens": -1,
                "output_tokens": 0,
                "total_tokens": 0,
            },
        ),
        (
            "usage",
            {
                "input_tokens": 100,
                "output_tokens": 80,
                "total_tokens": 1,
            },
        ),
    ],
)
def test_invalid_cached_generation_metadata(
    cache,
    stored_key,
    synopsis,
    field_name,
    value,
):

    payload = synopsis.to_dict()

    payload["metadata"][field_name] = value

    replace_stored_payload(
        cache,
        stored_key,
        serialize_cache_payload(payload),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


def test_oversized_stored_payload_rejected(
    cache,
    stored_key,
):

    payload = "x" * (
        MAX_CACHE_PAYLOAD_BYTES + 1
    )

    replace_stored_payload(
        cache,
        stored_key,
        payload,
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


# ============================================================
# 21. CACHE METADATA AND REQUEST CONSISTENCY
# ============================================================

@pytest.mark.parametrize(
    "statement, value",
    [
        (
            """
            UPDATE gemini_cache
            SET model = ?
            WHERE cache_key = ?;
            """,
            ALTERNATIVE_MODEL,
        ),
        (
            """
            UPDATE gemini_cache
            SET language = ?
            WHERE cache_key = ?;
            """,
            "en-US",
        ),
    ],
)
def test_stored_metadata_mismatch_rejected(
    cache,
    stored_key,
    statement,
    value,
):

    execute_sql(
        cache.database_path,
        statement,
        (value, stored_key),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get_entry(stored_key)

    assert cache.check_integrity() is False


def test_stored_prompt_version_mismatch_rejected(
    cache,
    stored_key,
    prompt_request,
):

    execute_sql(
        cache.database_path,
        """
        UPDATE gemini_cache
        SET prompt_version = ?
        WHERE cache_key = ?;
        """,
        (
            "9.9.9",
            stored_key,
        ),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get(
            prompt_request,
            MODEL,
            1,
        )


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("movie_id", 999),
        ("title", "Another Movie"),
        ("release_year", 2006),
        ("release_year", None),
        ("spoiler_free", False),
    ],
)
def test_cached_synopsis_request_mismatch(
    cache,
    stored_key,
    synopsis,
    prompt_request,
    field_name,
    value,
):

    payload = synopsis.to_dict()

    payload[field_name] = value

    replace_stored_payload(
        cache,
        stored_key,
        serialize_cache_payload(payload),
    )

    with pytest.raises(GeminiCacheIntegrityError):

        cache.get(
            prompt_request,
            MODEL,
            1,
        )


def test_corrupted_entry_can_be_replaced(
    cache,
    stored_key,
    prompt_request,
    synopsis,
):

    replace_stored_payload(
        cache,
        stored_key,
        '{"invalid":}',
    )

    assert cache.check_integrity() is False

    restored_key = cache.set(
        prompt_request,
        synopsis,
    )

    assert restored_key == stored_key

    assert cache.check_integrity() is True

    assert cache.get(
        prompt_request,
        MODEL,
        1,
    ).synopsis == synopsis.synopsis

    assert cache.get_stats()["total_entries"] == 1


def test_corrupted_entry_can_be_deleted(
    cache,
    stored_key,
):

    replace_stored_payload(
        cache,
        stored_key,
        "invalid",
    )

    assert cache.check_integrity() is False

    assert cache.delete(stored_key) is True

    assert cache.check_integrity() is True


# ============================================================
# 22. CACHE STATISTICS
# ============================================================

@pytest.mark.parametrize(
    "field_name, expected",
    [
        ("schema_version", CACHE_SCHEMA_VERSION),
        ("default_ttl", DEFAULT_CACHE_TTL),
        ("total_entries", 0),
        ("active_entries", 0),
        ("expired_entries", 0),
        ("payload_bytes", 0),
        ("oldest_cached_at", None),
        ("newest_cached_at", None),
        ("models", {}),
        ("languages", {}),
    ],
)
def test_empty_cache_statistics(
    cache,
    field_name,
    expected,
):

    assert cache.get_stats()[field_name] == expected


def test_cache_database_path_statistics(cache):

    assert cache.get_stats()["database_path"] == str(
        cache.database_path
    )


def test_cache_database_size_statistics(cache):

    assert cache.get_stats()["database_size_bytes"] > 0


def test_cache_statistics_after_storage(
    cache,
    stored_key,
):

    stats = cache.get_stats()

    assert stats["total_entries"] == 1

    assert stats["active_entries"] == 1

    assert stats["expired_entries"] == 0

    assert stats["payload_bytes"] > 0

    assert stats["models"] == {MODEL: 1}

    assert stats["languages"] == {"es-ES": 1}


def test_cache_payload_byte_statistics(
    cache,
    stored_key,
):

    payload = execute_sql(
        cache.database_path,
        """
        SELECT payload
        FROM gemini_cache
        WHERE cache_key = ?;
        """,
        (stored_key,),
    )[0][0]

    assert cache.get_stats()["payload_bytes"] == len(
        payload.encode("utf-8")
    )


def test_cache_model_and_language_statistics(
    cache,
    generation_factory,
):

    generations = [
        generation_factory(1),
        generation_factory(2),
        generation_factory(3, language="en-US"),
        generation_factory(4, model=ALTERNATIVE_MODEL),
    ]

    for request, synopsis in generations:

        cache.set(
            request,
            synopsis,
        )

    stats = cache.get_stats()

    assert stats["total_entries"] == 4

    assert stats["models"] == {
        MODEL: 3,
        ALTERNATIVE_MODEL: 1,
    }

    assert stats["languages"] == {
        "es-ES": 3,
        "en-US": 1,
    }


def test_cache_timestamp_statistics(
    cache,
    generation_factory,
):

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        cache.set(
            *generation_factory(1)
        )

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + 100,
    ):

        cache.set(
            *generation_factory(2)
        )

        stats = cache.get_stats()

        assert stats["oldest_cached_at"] == BASE_TIME

        assert stats["newest_cached_at"] == BASE_TIME + 100


# ============================================================
# 23. CACHE MAINTENANCE
# ============================================================

def test_delete_existing_cache_entry(
    cache,
    stored_key,
):

    assert cache.delete(stored_key) is True

    assert cache.exists(stored_key) is False


def test_delete_missing_cache_entry(cache):

    assert cache.delete(VALID_KEY) is False


def test_repeated_cache_deletion(
    cache,
    stored_key,
):

    assert cache.delete(stored_key) is True

    assert cache.delete(stored_key) is False


def test_selective_deletion_preserves_other_entries(
    cache,
    generation_factory,
):

    first_key = cache.set(
        *generation_factory(1)
    )

    second_key = cache.set(
        *generation_factory(2)
    )

    assert cache.delete(first_key) is True

    assert not cache.exists(first_key)

    assert cache.exists(second_key)

    assert cache.get_stats()["total_entries"] == 1


def test_delete_expired_on_empty_cache(cache):

    assert cache.delete_expired() == 0


def test_delete_expired_preserves_active_entry(
    cache,
    stored_key,
):

    assert cache.delete_expired() == 0

    assert cache.exists(stored_key)


@pytest.mark.parametrize(
    "elapsed, expected_deleted",
    [
        (0, 0),
        (59, 0),
        (60, 1),
        (119, 1),
        (120, 2),
        (3599, 2),
        (3600, 3),
        (7200, 3),
    ],
)
def test_selective_expired_entry_cleanup(
    cache,
    generation_factory,
    elapsed,
    expected_deleted,
):

    ttls = [60, 120, 3600]

    keys = []

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        for movie_id, ttl in enumerate(
            ttls,
            start=1,
        ):

            key = cache.set(
                *generation_factory(movie_id),
                ttl=ttl,
            )

            keys.append(key)

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + elapsed,
    ):

        assert cache.delete_expired() == expected_deleted

        for key, ttl in zip(keys, ttls):

            assert cache.exists(
                key,
                include_expired=True,
            ) == (ttl > elapsed)

        stats = cache.get_stats()

        assert stats["total_entries"] == 3 - expected_deleted

        assert stats["expired_entries"] == 0

        assert cache.delete_expired() == 0

        assert cache.check_integrity() is True


def test_clear_empty_cache(cache):

    assert cache.clear() == 0


@pytest.mark.parametrize(
    "entry_count",
    [1, 2, 5, 10],
)
def test_clear_multiple_cache_entries(
    cache,
    generation_factory,
    entry_count,
):

    for movie_id in range(
        1,
        entry_count + 1,
    ):

        cache.set(
            *generation_factory(movie_id)
        )

    assert cache.clear() == entry_count

    assert cache.get_stats()["total_entries"] == 0

    assert cache.clear() == 0

    assert cache.database_path.is_file()

    assert cache.check_integrity() is True


def test_clear_resets_cache_statistics(
    cache,
    stored_key,
):

    cache.clear()

    stats = cache.get_stats()

    assert stats["total_entries"] == 0

    assert stats["active_entries"] == 0

    assert stats["expired_entries"] == 0

    assert stats["payload_bytes"] == 0

    assert stats["models"] == {}

    assert stats["languages"] == {}

    assert stats["oldest_cached_at"] is None

    assert stats["newest_cached_at"] is None


def test_cache_reusable_after_clear(
    cache,
    prompt_request,
    synopsis,
    stored_key,
):

    assert cache.clear() == 1

    new_key = cache.set(
        prompt_request,
        synopsis,
    )

    assert new_key == stored_key

    assert cache.exists(new_key)

    assert cache.get_stats()["total_entries"] == 1


# ============================================================
# 24. INVALID CACHE OPERATIONS
# ============================================================

@pytest.mark.parametrize(
    "operation",
    ["get_entry", "exists", "delete"],
)
@pytest.mark.parametrize(
    "invalid_key",
    [
        None,
        "",
        "invalid",
        True,
        123,
        "z" * 64,
    ],
)
def test_invalid_cache_operation_keys(
    cache,
    operation,
    invalid_key,
):

    method = getattr(
        cache,
        operation,
    )

    with pytest.raises(ValueError):

        method(invalid_key)


@pytest.mark.parametrize(
    "operation",
    ["get_entry", "exists"],
)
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
def test_invalid_include_expired_flags(
    cache,
    stored_key,
    operation,
    value,
):

    method = getattr(
        cache,
        operation,
    )

    with pytest.raises(ValueError):

        method(
            stored_key,
            include_expired=value,
        )


@pytest.mark.parametrize(
    "ttl",
    [
        0,
        -1,
        True,
        False,
        "60",
        60.0,
        MAX_CACHE_TTL + 1,
    ],
)
def test_invalid_cache_write_ttl(
    cache,
    prompt_request,
    synopsis,
    ttl,
):

    with pytest.raises(ValueError):

        cache.set(
            prompt_request,
            synopsis,
            ttl=ttl,
        )

    assert cache.get_stats()["total_entries"] == 0


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        [],
        "",
        123,
        True,
    ],
)
def test_invalid_synopsis_type(
    cache,
    prompt_request,
    value,
):

    with pytest.raises(ValueError):

        cache.set(
            prompt_request,
            value,
        )


@pytest.mark.parametrize(
    "field_name, value",
    [
        ("title", "Another Movie"),
        ("release_year", 2006),
        ("release_year", None),
        ("spoiler_free", False),
    ],
)
def test_inconsistent_synopsis_write_rejected(
    cache,
    prompt_request,
    synopsis,
    field_name,
    value,
):

    modified = replace(
        synopsis,
        **{field_name: value},
    )

    with pytest.raises(ValueError):

        cache.set(
            prompt_request,
            modified,
        )


def test_synopsis_language_mismatch_rejected(
    cache,
    prompt_request,
    synopsis,
):

    modified = replace(
        synopsis,
        metadata=replace(
            synopsis.metadata,
            language="en-US",
        ),
    )

    with pytest.raises(ValueError):

        cache.set(
            prompt_request,
            modified,
        )


def test_previously_cached_synopsis_write_rejected(
    cache,
    prompt_request,
    stored_key,
):

    cached_synopsis = cache.get(
        prompt_request,
        MODEL,
        1,
    )

    with pytest.raises(ValueError):

        cache.set(
            prompt_request,
            cached_synopsis,
        )


@pytest.mark.parametrize(
    "prompt",
    [
        "Invalid synthetic prompt.",
        "TASK\n\n{}",
        "TASK\n\n[]",
        'TASK\n\n{"movie":null}',
        'TASK\n\n{"movie":[]}',
        'TASK\n\n{"movie":{}}',
    ],
)
def test_malformed_synopsis_prompt_rejected(
    cache,
    prompt_request,
    synopsis,
    prompt,
):

    malformed_request = replace(
        prompt_request,
        prompt=prompt,
    )

    with pytest.raises(ValueError):

        cache.set(
            malformed_request,
            synopsis,
        )


def test_invalid_writes_preserve_original_entry(
    cache,
    prompt_request,
    synopsis,
    stored_key,
):

    with pytest.raises(ValueError):

        cache.set(
            prompt_request,
            synopsis,
            ttl=0,
        )

    assert cache.exists(stored_key)

    assert cache.get_stats()["total_entries"] == 1

    assert cache.get(
        prompt_request,
        MODEL,
        1,
    ).synopsis == synopsis.synopsis

    assert cache.check_integrity() is True


# ============================================================
# 25. PRIVACY AND DATA MINIMIZATION
# ============================================================

@pytest.mark.parametrize(
    "index",
    range(4),
)
def test_non_cacheable_write_rejected(
    cache,
    movie,
    synopsis,
    index,
):

    request = build_non_cacheable_requests(movie)[index]

    with pytest.raises(ValueError):

        cache.set(
            request,
            synopsis,
        )

    assert cache.get_stats()["total_entries"] == 0


@pytest.mark.parametrize(
    "index",
    range(4),
)
def test_non_cacheable_lookup_returns_none(
    cache,
    movie,
    index,
):

    request = build_non_cacheable_requests(movie)[index]

    assert cache.get(
        request,
        MODEL,
        1,
    ) is None


def test_cache_does_not_store_raw_prompt(
    cache,
    prompt_request,
    synopsis,
):

    key = cache.set(
        prompt_request,
        synopsis,
    )

    payload = execute_sql(
        cache.database_path,
        """
        SELECT payload
        FROM gemini_cache
        WHERE cache_key = ?;
        """,
        (key,),
    )[0][0]

    assert prompt_request.prompt not in payload

    assert prompt_request.system_instruction not in payload

    assert json.loads(payload) == synopsis.to_dict()


def test_excluded_private_fields_not_persisted(
    cache,
    movie,
    synopsis,
):

    private_marker = "FRAMEO_SYNTHETIC_PRIVATE_MARKER"

    enriched_movie = {
        **movie,
        "api_key": private_marker,
        "internal_notes": private_marker,
        "user_history": [
            private_marker,
        ],
        "tmdb_metadata": {
            "overview": private_marker,
        },
    }

    request = build_synopsis_prompt(
        enriched_movie
    )

    key = cache.set(
        request,
        synopsis,
    )

    rows = execute_sql(
        cache.database_path,
        """
        SELECT *
        FROM gemini_cache
        WHERE cache_key = ?;
        """,
        (key,),
    )

    assert private_marker not in str(rows)


def test_rejected_personal_query_not_persisted(
    cache,
    synopsis,
):

    request = build_preference_prompt(
        "FRAMEO_SYNTHETIC_PRIVATE_QUERY"
    )

    with pytest.raises(ValueError):

        cache.set(
            request,
            synopsis,
        )

    assert cache.get_stats()["total_entries"] == 0

    assert execute_sql(
        cache.database_path,
        "SELECT * FROM gemini_cache;",
    ) == []


# ============================================================
# 26. SQLITE ERROR HANDLING
# ============================================================

def test_sqlite_connection_error_translated(cache):

    with patch(
        "frameo.integrations.gemini.cache.sqlite3.connect",
        side_effect=sqlite3.OperationalError(
            "Synthetic connection failure."
        ),
    ):

        with pytest.raises(GeminiCacheError):

            cache.get_stats()


@pytest.mark.parametrize(
    "error_class",
    [
        sqlite3.OperationalError,
        sqlite3.DatabaseError,
        sqlite3.IntegrityError,
    ],
)
def test_sqlite_errors_are_sanitized(
    cache,
    error_class,
):

    sensitive_marker = "SYNTHETIC_SENSITIVE_DATABASE_ERROR"

    with patch(
        "frameo.integrations.gemini.cache.sqlite3.connect",
        side_effect=error_class(
            sensitive_marker
        ),
    ):

        with pytest.raises(GeminiCacheError) as error:

            cache.get_stats()

    assert sensitive_marker not in str(error.value)


def test_cache_recovers_after_connection_failure(
    cache,
    prompt_request,
    synopsis,
):

    with patch(
        "frameo.integrations.gemini.cache.sqlite3.connect",
        side_effect=sqlite3.OperationalError(
            "Synthetic connection failure."
        ),
    ):

        with pytest.raises(GeminiCacheError):

            cache.set(
                prompt_request,
                synopsis,
            )

    key = cache.set(
        prompt_request,
        synopsis,
    )

    assert cache.exists(key)

    assert cache.check_integrity() is True


def test_missing_cache_table_translates_sqlite_error(cache):

    execute_sql(
        cache.database_path,
        "DROP TABLE gemini_cache;",
    )

    with pytest.raises(GeminiCacheError):

        cache.get_stats()


# ============================================================
# 27. MULTIPLE CACHE INSTANCE ISOLATION
# ============================================================

def test_independent_cache_databases(
    tmp_path,
    prompt_request,
    synopsis,
):

    first = GeminiCache(
        tmp_path / "first.db"
    )

    second = GeminiCache(
        tmp_path / "second.db"
    )

    first_key = first.set(
        prompt_request,
        synopsis,
    )

    assert first.exists(first_key)

    assert second.exists(first_key) is False

    assert first.get_stats()["total_entries"] == 1

    assert second.get_stats()["total_entries"] == 0


def test_instances_share_persistent_cache(
    cache,
    prompt_request,
    synopsis,
):

    second = GeminiCache(
        cache.database_path
    )

    key = cache.set(
        prompt_request,
        synopsis,
    )

    assert second.exists(key)

    assert second.get(
        prompt_request,
        MODEL,
        1,
    ).is_cached is True


def test_deletion_visible_to_other_cache_instance(
    cache,
    stored_key,
):

    second = GeminiCache(
        cache.database_path
    )

    assert second.exists(stored_key)

    assert cache.delete(stored_key)

    assert second.exists(stored_key) is False


def test_clear_does_not_affect_independent_database(
    tmp_path,
    prompt_request,
    synopsis,
):

    first = GeminiCache(
        tmp_path / "first.db"
    )

    second = GeminiCache(
        tmp_path / "second.db"
    )

    first.set(
        prompt_request,
        synopsis,
    )

    second_key = second.set(
        prompt_request,
        synopsis,
    )

    assert first.clear() == 1

    assert first.get_stats()["total_entries"] == 0

    assert second.exists(second_key)

    assert second.get_stats()["total_entries"] == 1


# ============================================================
# 28. COMPLETE CACHE LIFECYCLE
# ============================================================

def test_complete_cache_lifecycle(
    tmp_path,
    generation_factory,
):

    database_path = (
        tmp_path / "lifecycle.db"
    )

    cache = GeminiCache(
        database_path
    )

    request, synopsis = generation_factory(1)

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME,
    ):

        assert cache.get(
            request,
            MODEL,
            1,
        ) is None

        key = cache.set(
            request,
            synopsis,
            ttl=60,
        )

        assert cache.exists(key)

        assert cache.get(
            request,
            MODEL,
            1,
        ).is_cached

        assert cache.check_integrity()

    reopened = GeminiCache(
        database_path
    )

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + 59,
    ):

        assert reopened.exists(key)

        assert reopened.get(
            request,
            MODEL,
            1,
        ).synopsis == synopsis.synopsis

    with patch(
        CLOCK_PATH,
        return_value=BASE_TIME + 60,
    ):

        assert reopened.get(
            request,
            MODEL,
            1,
        ) is None

        assert reopened.exists(
            key,
            include_expired=True,
        )

        assert reopened.delete_expired() == 1

        assert reopened.get_stats()["total_entries"] == 0

        updated_key = reopened.set(
            request,
            synopsis,
            ttl=3600,
        )

        assert updated_key == key

        assert reopened.exists(updated_key)

        assert reopened.clear() == 1

        assert reopened.get_stats()["total_entries"] == 0

        assert reopened.check_integrity() is True
