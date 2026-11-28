
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Automated tests for the Gemini movie discovery service."""

from dataclasses import replace
from unittest.mock import Mock, patch

import pytest

from frameo.integrations.gemini.config import GeminiConfig

from frameo.integrations.gemini.client import GeminiClient

from frameo.integrations.gemini.cache import (
    GeminiCache,
    GeminiCacheError,
    GeminiCacheIntegrityError,
)

from frameo.integrations.gemini.exceptions import (
    GeminiError,
    GeminiConfigurationError,
    GeminiStructuredResponseError,
    GeminiConnectionError,
    GeminiRateLimitError,
)

from frameo.integrations.gemini.service import (
    GeminiService,
    GeminiServiceError,
    GeminiMovieNotFoundError,
    GeminiServiceClosedError,
)

from frameo.integrations.gemini.schemas import (
    MoviePreferences,
    GeneratedMovieSynopsis,
    RecommendationExplanation,
    MovieAssistantResponse,
)


# ============================================================
# 01. TEST CONSTANTS
# ============================================================

MODEL = "gemini-3.5-flash-lite"

QUERY = "Recommend science fiction adventure movies."

SYNOPSIS = "A synthetic movie synopsis for testing."

EXPLANATION = "This movie matches the requested genres."

TOKEN_USAGE = {
    "input_tokens": 100,
    "output_tokens": 50,
    "total_tokens": 150,
}

EMPTY_USAGE_STATS = {
    "request_count": 0,
    "successful_requests": 0,
    "failed_requests": 0,
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0,
}


# ============================================================
# 02. REUSABLE FIXTURES
# ============================================================

@pytest.fixture(autouse=True)
def prevent_real_api_requests():
    """Prevent accidental Gemini SDK initialization."""

    with patch(
        "google.genai.Client",
        side_effect=AssertionError(
            "Real API requests are forbidden during service tests."
        ),
    ) as sdk_client:

        yield

        sdk_client.assert_not_called()


@pytest.fixture
def config():
    """Return an isolated Gemini configuration."""

    return GeminiConfig(
        api_key="synthetic_test_key",
        model=MODEL,
    )


@pytest.fixture
def movies():
    """Return a small synthetic MovieLens catalog."""

    return [
        {
            "movie_id": 1,
            "title": "Space Adventure",
            "original_title": "Space Adventure (2005)",
            "release_year": 2005,
            "genres": ["Sci-Fi", "Adventure"],
            "average_rating": 4.5,
            "rating_count": 150,
            "tags": [
                {"tag": "space", "frequency": 5},
                {"tag": "exploration", "frequency": 3},
            ],
        },
        {
            "movie_id": 2,
            "title": "Space Mystery",
            "original_title": "Space Mystery (2010)",
            "release_year": 2010,
            "genres": ["Sci-Fi", "Mystery"],
            "average_rating": 4.2,
            "rating_count": 100,
            "tags": [
                {"tag": "space", "frequency": 4},
            ],
        },
        {
            "movie_id": 3,
            "title": "Future Journey",
            "original_title": "Future Journey (2015)",
            "release_year": 2015,
            "genres": ["Sci-Fi", "Adventure"],
            "average_rating": 4.3,
            "rating_count": 80,
            "tags": [
                {"tag": "exploration", "frequency": 4},
            ],
        },
        {
            "movie_id": 4,
            "title": "Classic Adventure",
            "original_title": "Classic Adventure (1995)",
            "release_year": 1995,
            "genres": ["Adventure"],
            "average_rating": 3.8,
            "rating_count": 50,
            "tags": [],
        },
    ]


@pytest.fixture
def repository(movies):
    """Return an isolated in-memory repository mock."""

    repository = Mock(
        spec=[
            "get_movie_by_id",
            "search_movies",
        ]
    )

    def get_movie_by_id(movie_id):

        for movie in movies:

            if movie["movie_id"] == movie_id:

                return movie.copy()

        return None

    def search_movies(
        title=None,
        genre=None,
        year_from=None,
        year_to=None,
        min_rating=None,
        min_votes=0,
        sort_by="popularity",
        limit=100,
        offset=0,
    ):

        results = []

        for movie in movies:

            if title is not None:

                if title.casefold() not in movie["title"].casefold():

                    continue

            if genre is not None:

                if genre not in movie["genres"]:

                    continue

            if year_from is not None:

                if movie["release_year"] < year_from:

                    continue

            if year_to is not None:

                if movie["release_year"] > year_to:

                    continue

            if min_rating is not None:

                if movie["average_rating"] < min_rating:

                    continue

            if movie["rating_count"] < min_votes:

                continue

            results.append(movie.copy())

        return results[offset:offset + limit]

    repository.get_movie_by_id.side_effect = (
        get_movie_by_id
    )

    repository.search_movies.side_effect = (
        search_movies
    )

    return repository


@pytest.fixture
def mock_client():
    """Return a mocked Gemini client."""

    client = Mock(
        spec=GeminiClient
    )

    client.generate_text.return_value = SYNOPSIS

    client.get_last_usage.return_value = (
        TOKEN_USAGE.copy()
    )

    client.get_usage_stats.return_value = (
        EMPTY_USAGE_STATS.copy()
    )

    return client


@pytest.fixture
def client_factory(mock_client):
    """Return an injectable Gemini client factory."""

    return Mock(
        return_value=mock_client
    )


@pytest.fixture
def service(
    tmp_path,
    config,
    repository,
    client_factory,
):
    """Return an isolated Gemini service."""

    instance = GeminiService(
        config=config,
        repository=repository,
        cache_path=tmp_path / "gemini_cache.db",
        client_factory=client_factory,
    )

    yield instance

    instance.close()


@pytest.fixture
def preferences():
    """Return validated movie preferences."""

    return MoviePreferences(
        genres=("Sci-Fi", "Adventure"),
        year_from=2000,
        min_rating=4.0,
        min_votes=10,
        limit=5,
    )


@pytest.fixture
def search_intent():
    """Return a valid movie search classification."""

    return {
        "intent": "movie_search",
        "requires_clarification": False,
        "clarification_question": None,
    }


@pytest.fixture
def assistant_response():
    """Return a grounded assistant response."""

    return {
        "answer": "These movies match your preferences.",
        "intent": "movie_search",
        "recommended_movie_ids": [1, 3],
        "requires_clarification": False,
        "clarification_question": None,
    }


# ============================================================
# 03. SERVICE INITIALIZATION AND LIFECYCLE
# ============================================================

def test_service_initialization_is_lazy(
    service,
    client_factory,
):

    assert service.is_closed is False

    assert not service.cache_path.exists()

    assert service.get_usage_stats()[
        "client_initialized"
    ] is False

    client_factory.assert_not_called()


def test_service_context_manager_closes_service(service):

    with service as active_service:

        assert active_service is service

        assert service.is_closed is False

    assert service.is_closed is True


def test_service_closes_client_only_once(
    service,
    mock_client,
):

    service.generate_synopsis(1)

    service.close()

    service.close()

    mock_client.close.assert_called_once()

    assert service.is_closed is True


@pytest.mark.parametrize(
    "operation",
    [
        lambda service: service.generate_synopsis(1),
        lambda service: service.extract_preferences(QUERY),
        lambda service: service.ask_assistant(QUERY),
        lambda service: service.get_cache_stats(),
        lambda service: service.clean_expired_cache(),
    ],
)
def test_closed_service_rejects_operations(
    service,
    operation,
):

    service.close()

    with pytest.raises(GeminiServiceClosedError):

        operation(service)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"config": {}},
        {"cache_enabled": "true"},
        {"client_factory": "invalid"},
    ],
)
def test_invalid_service_configuration(
    repository,
    kwargs,
):

    with pytest.raises(ValueError):

        GeminiService(
            repository=repository,
            **kwargs,
        )


def test_missing_configuration_is_translated(
    repository,
):

    with patch(
        "frameo.integrations.gemini.service.load_gemini_config",
        side_effect=ValueError(
            "Synthetic missing configuration."
        ),
    ):

        with GeminiService(
            repository=repository
        ) as service:

            with pytest.raises(GeminiConfigurationError):

                service.extract_preferences(QUERY)


def test_service_exception_hierarchy():

    assert issubclass(
        GeminiServiceError,
        GeminiError,
    )

    assert issubclass(
        GeminiMovieNotFoundError,
        GeminiServiceError,
    )

    assert issubclass(
        GeminiServiceClosedError,
        GeminiServiceError,
    )


# ============================================================
# 04. SYNOPSIS GENERATION AND CACHING
# ============================================================

def test_fresh_synopsis_generation(
    service,
    mock_client,
):

    result = service.generate_synopsis(1)

    assert isinstance(
        result,
        GeneratedMovieSynopsis,
    )

    assert result.movie_id == 1

    assert result.title == "Space Adventure"

    assert result.synopsis == SYNOPSIS

    assert result.metadata.source == "gemini"

    assert result.metadata.model == MODEL

    assert result.metadata.usage.total_tokens == 150

    assert result.factual_verification == "unverified"

    mock_client.generate_text.assert_called_once()


def test_synopsis_cache_hit_avoids_generation(
    service,
    mock_client,
):

    fresh = service.generate_synopsis(1)

    cached = service.generate_synopsis(1)

    assert cached.is_cached is True

    assert cached.synopsis == fresh.synopsis

    assert cached.metadata.generated_at == (
        fresh.metadata.generated_at
    )

    assert cached.metadata.usage == fresh.metadata.usage

    mock_client.generate_text.assert_called_once()


def test_forced_synopsis_refresh(
    service,
    mock_client,
):

    fresh = service.generate_synopsis(1)

    mock_client.generate_text.return_value = (
        "An updated synthetic synopsis."
    )

    refreshed = service.generate_synopsis(
        1,
        force_refresh=True,
    )

    cached = service.generate_synopsis(1)

    assert refreshed.synopsis != fresh.synopsis

    assert cached.synopsis == refreshed.synopsis

    assert cached.is_cached

    assert mock_client.generate_text.call_count == 2

    assert service.get_cache_stats()[
        "total_entries"
    ] == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"language": "en-US"},
        {"spoiler_free": False},
    ],
)
def test_synopsis_cache_isolation(
    service,
    mock_client,
    kwargs,
):

    service.generate_synopsis(1)

    result = service.generate_synopsis(
        1,
        **kwargs,
    )

    assert result.is_cached is False

    assert mock_client.generate_text.call_count == 2

    assert service.get_cache_stats()[
        "total_entries"
    ] == 2


def test_synopsis_cache_survives_service_reinitialization(
    service,
    repository,
    config,
):

    original = service.generate_synopsis(1)

    factory = Mock(
        side_effect=AssertionError(
            "Cached response must not initialize Gemini."
        )
    )

    with GeminiService(
        config=config,
        repository=repository,
        cache_path=service.cache_path,
        client_factory=factory,
    ) as reopened:

        restored = reopened.generate_synopsis(1)

        assert restored.is_cached

        assert restored.synopsis == original.synopsis

        factory.assert_not_called()


def test_disabled_cache_generates_every_time(
    config,
    repository,
    client_factory,
    mock_client,
    tmp_path,
):

    with GeminiService(
        config=config,
        repository=repository,
        client_factory=client_factory,
        cache_path=tmp_path / "disabled.db",
        cache_enabled=False,
    ) as service:

        service.generate_synopsis(1)

        service.generate_synopsis(1)

        assert mock_client.generate_text.call_count == 2

        assert not service.cache_path.exists()

        assert service.get_cache_stats() is None

        assert service.clean_expired_cache() == 0


def test_missing_movie_does_not_initialize_client(
    service,
    client_factory,
):

    with pytest.raises(GeminiMovieNotFoundError):

        service.generate_synopsis(999)

    client_factory.assert_not_called()


@pytest.mark.parametrize(
    "movie_id",
    [0, -1, True, "1"],
)
def test_invalid_movie_identifier(
    service,
    movie_id,
):

    with pytest.raises(ValueError):

        service.generate_synopsis(movie_id)


def test_invalid_synopsis_is_not_cached(
    service,
    mock_client,
):

    mock_client.generate_text.return_value = ""

    with pytest.raises(GeminiStructuredResponseError):

        service.generate_synopsis(1)

    assert service.get_cache_stats()[
        "total_entries"
    ] == 0


def test_synopsis_without_token_metadata(
    service,
    mock_client,
):

    mock_client.get_last_usage.return_value = None

    result = service.generate_synopsis(1)

    assert result.metadata.usage is None


def test_configured_output_token_limit(
    repository,
    mock_client,
    client_factory,
    tmp_path,
):

    config = GeminiConfig(
        api_key="synthetic_test_key",
        max_output_tokens=128,
    )

    with GeminiService(
        config=config,
        repository=repository,
        client_factory=client_factory,
        cache_path=tmp_path / "cache.db",
    ) as service:

        service.generate_synopsis(1)

        kwargs = mock_client.generate_text.call_args.kwargs

        assert kwargs["max_output_tokens"] == 128


# ============================================================
# 05. CACHE FAILURE TOLERANCE
# ============================================================

def test_cache_read_failure_allows_generation(
    service,
    mock_client,
):

    with patch.object(
        GeminiCache,
        "get",
        side_effect=GeminiCacheError(
            "Synthetic read failure."
        ),
    ):

        result = service.generate_synopsis(1)

    assert result.synopsis == SYNOPSIS

    assert service.get_usage_stats()[
        "cache_errors"
    ] == 1

    mock_client.generate_text.assert_called_once()


def test_cache_write_failure_preserves_response(
    service,
):

    with patch.object(
        GeminiCache,
        "set",
        side_effect=GeminiCacheError(
            "Synthetic write failure."
        ),
    ):

        result = service.generate_synopsis(1)

    assert result.synopsis == SYNOPSIS

    stats = service.get_usage_stats()

    assert stats["cache_errors"] == 1

    assert stats["cache_writes"] == 0


def test_corrupted_cache_entry_is_replaced(
    service,
    mock_client,
):

    service.generate_synopsis(1)

    mock_client.generate_text.return_value = (
        "A replacement synthetic synopsis."
    )

    with patch.object(
        GeminiCache,
        "get",
        side_effect=GeminiCacheIntegrityError(
            "Synthetic corruption."
        ),
    ):

        result = service.generate_synopsis(1)

    cached = service.generate_synopsis(1)

    assert result.is_cached is False

    assert cached.is_cached is True

    assert cached.synopsis == result.synopsis

    assert service.get_cache_stats()[
        "total_entries"
    ] == 1

    assert service.get_usage_stats()[
        "cache_errors"
    ] == 1


# ============================================================
# 06. PREFERENCE EXTRACTION
# ============================================================

def test_extract_valid_preferences(
    service,
    mock_client,
    preferences,
):

    mock_client.generate_json.return_value = (
        preferences.to_dict()
    )

    result = service.extract_preferences(QUERY)

    assert result == preferences

    assert isinstance(
        result,
        MoviePreferences,
    )

    assert not service.cache_path.exists()

    mock_client.generate_json.assert_called_once()


@pytest.mark.parametrize(
    "changes",
    [
        {"min_rating": 9.0},
        {"genres": ["Invalid Genre"]},
        {"limit": 0},
        {"year_from": 2020, "year_to": 2000},
        {"unexpected_field": True},
    ],
)
def test_invalid_preferences_rejected(
    service,
    mock_client,
    preferences,
    changes,
):

    mock_client.generate_json.return_value = {
        **preferences.to_dict(),
        **changes,
    }

    with pytest.raises(GeminiStructuredResponseError):

        service.extract_preferences(QUERY)


def test_missing_preference_field_rejected(
    service,
    mock_client,
    preferences,
):

    payload = preferences.to_dict()

    del payload["genres"]

    mock_client.generate_json.return_value = payload

    with pytest.raises(GeminiStructuredResponseError):

        service.extract_preferences(QUERY)


def test_non_object_structured_response_rejected(
    service,
    mock_client,
):

    mock_client.generate_json.return_value = []

    with pytest.raises(GeminiStructuredResponseError):

        service.extract_preferences(QUERY)


# ============================================================
# 07. LOCAL MOVIE SEARCH
# ============================================================

def test_local_search_requires_all_genres(
    service,
    preferences,
    client_factory,
):

    results = service.search_movies_from_preferences(
        preferences
    )

    assert [
        movie["movie_id"]
        for movie in results
    ] == [1, 3]

    client_factory.assert_not_called()


def test_excluded_genres_filter(
    service,
):

    preferences = MoviePreferences(
        genres=("Sci-Fi",),
        excluded_genres=("Mystery",),
    )

    results = service.search_movies_from_preferences(
        preferences
    )

    assert [
        movie["movie_id"]
        for movie in results
    ] == [1, 3]


def test_keyword_search_uses_movie_tags(
    service,
):

    preferences = MoviePreferences(
        keywords=("exploration",),
    )

    results = service.search_movies_from_preferences(
        preferences
    )

    assert [
        movie["movie_id"]
        for movie in results
    ] == [1, 3]


def test_movie_search_limit_override(
    service,
    preferences,
):

    results = service.search_movies_from_preferences(
        preferences,
        limit=1,
    )

    assert len(results) == 1


def test_movie_search_without_matches(service):

    preferences = MoviePreferences(
        genres=("Western",),
    )

    assert service.search_movies_from_preferences(
        preferences
    ) == []


def test_local_search_continues_across_pages(
    service,
    repository,
):

    def search_movies(**kwargs):

        if kwargs["offset"] == 0:

            return [
                {
                    "movie_id": movie_id,
                    "title": "Synthetic Movie",
                    "genres": ["Sci-Fi"],
                }
                for movie_id in range(100, 200)
            ]

        return [
            {
                "movie_id": 1,
                "title": "Space Adventure",
                "genres": ["Sci-Fi", "Adventure"],
            }
        ]

    repository.search_movies.side_effect = (
        search_movies
    )

    preferences = MoviePreferences(
        genres=("Sci-Fi", "Adventure"),
        limit=1,
    )

    results = service.search_movies_from_preferences(
        preferences
    )

    assert len(results) == 1

    assert results[0]["movie_id"] == 1

    assert repository.search_movies.call_count == 2

    assert repository.search_movies.call_args.kwargs[
        "offset"
    ] == 100


def test_natural_language_movie_search(
    service,
    mock_client,
    preferences,
):

    mock_client.generate_json.return_value = (
        preferences.to_dict()
    )

    result = service.search_movies_from_query(
        QUERY
    )

    assert result["query"] == QUERY

    assert result["result_count"] == 2

    assert result["preferences"] == preferences.to_dict()

    mock_client.generate_json.assert_called_once()


# ============================================================
# 08. RECOMMENDATION EXPLANATIONS
# ============================================================

def test_recommendation_explanation(
    service,
    mock_client,
    preferences,
):

    mock_client.generate_text.return_value = (
        EXPLANATION
    )

    result = service.explain_recommendation(
        recommendation={
            "movie_id": 1,
            "recommendation_type": "popularity",
            "weighted_rating": 4.2,
        },
        preferences=preferences,
    )

    assert isinstance(
        result,
        RecommendationExplanation,
    )

    assert result.movie_id == 1

    assert result.title == "Space Adventure"

    assert result.explanation == EXPLANATION

    assert set(result.matching_genres) == {
        "Sci-Fi",
        "Adventure",
    }

    assert result.recommendation_type == "popularity"

    assert not service.cache_path.exists()


def test_explanation_uses_trusted_catalog_title(
    service,
    mock_client,
):

    result = service.explain_recommendation(
        recommendation={
            "movie_id": 1,
            "title": "Untrusted synthetic title",
            "recommendation_type": "popularity",
        },
    )

    prompt = mock_client.generate_text.call_args.kwargs[
        "prompt"
    ]

    assert result.title == "Space Adventure"

    assert "Untrusted synthetic title" not in prompt

    assert "Space Adventure" in prompt


def test_unknown_recommendation_movie_rejected(
    service,
    client_factory,
):

    with pytest.raises(GeminiMovieNotFoundError):

        service.explain_recommendation(
            recommendation={
                "movie_id": 999,
            },
        )

    client_factory.assert_not_called()


# ============================================================
# 09. INTENT CLASSIFICATION
# ============================================================

def test_valid_intent_classification(
    service,
    mock_client,
    search_intent,
):

    mock_client.generate_json.return_value = (
        search_intent
    )

    result = service.classify_intent(QUERY)

    assert result["intent"] == "movie_search"

    assert result["requires_clarification"] is False

    assert result["metadata"]["source"] == "gemini"


@pytest.mark.parametrize(
    "changes",
    [
        {"intent": "invalid_intent"},
        {"requires_clarification": "true"},
        {
            "requires_clarification": True,
            "clarification_question": None,
        },
        {
            "requires_clarification": False,
            "clarification_question": "Unexpected question?",
        },
    ],
)
def test_invalid_intent_response_rejected(
    service,
    mock_client,
    search_intent,
    changes,
):

    mock_client.generate_json.return_value = {
        **search_intent,
        **changes,
    }

    with pytest.raises(GeminiStructuredResponseError):

        service.classify_intent(QUERY)


# ============================================================
# 10. CONVERSATIONAL ASSISTANT
# ============================================================

def test_complete_assistant_workflow(
    service,
    mock_client,
    search_intent,
    preferences,
    assistant_response,
):

    mock_client.generate_json.side_effect = [
        search_intent,
        preferences.to_dict(),
        assistant_response,
    ]

    result = service.ask_assistant(QUERY)

    assert isinstance(
        result,
        MovieAssistantResponse,
    )

    assert result.intent == "movie_search"

    assert result.preferences == preferences

    assert result.recommended_movie_ids == (1, 3)

    assert mock_client.generate_json.call_count == 3

    assert not service.cache_path.exists()


def test_assistant_with_existing_preferences(
    service,
    mock_client,
    search_intent,
    preferences,
    assistant_response,
):

    mock_client.generate_json.side_effect = [
        search_intent,
        assistant_response,
    ]

    result = service.ask_assistant(
        QUERY,
        preferences=preferences,
    )

    assert result.recommended_movie_ids == (1, 3)

    assert mock_client.generate_json.call_count == 2


def test_assistant_filters_explicit_movie_context(
    service,
    mock_client,
    search_intent,
    preferences,
    assistant_response,
):

    mock_client.generate_json.side_effect = [
        search_intent,
        assistant_response,
    ]

    result = service.ask_assistant(
        QUERY,
        preferences=preferences,
        movie_ids=[1, 2, 3, 4],
    )

    assert result.recommended_movie_ids == (1, 3)


def test_assistant_clarification_short_circuit(
    service,
    mock_client,
):

    mock_client.generate_json.return_value = {
        "intent": "recommendation",
        "requires_clarification": True,
        "clarification_question": "Which genre do you prefer?",
    }

    result = service.ask_assistant(
        "Recommend something."
    )

    assert result.requires_clarification is True

    assert result.clarification_question == (
        "Which genre do you prefer?"
    )

    assert result.recommended_movie_ids == ()

    mock_client.generate_json.assert_called_once()


@pytest.mark.parametrize(
    "changes",
    [
        {"recommended_movie_ids": [999]},
        {"recommended_movie_ids": [2]},
        {"recommended_movie_ids": ["1"]},
        {"recommended_movie_ids": None},
        {"intent": "general_question"},
        {"answer": ""},
        {
            "requires_clarification": True,
            "clarification_question": "Which genre?",
        },
        {"unexpected_field": True},
    ],
)
def test_invalid_assistant_response_rejected(
    service,
    mock_client,
    search_intent,
    preferences,
    assistant_response,
    changes,
):

    mock_client.generate_json.side_effect = [
        search_intent,
        {
            **assistant_response,
            **changes,
        },
    ]

    with pytest.raises(GeminiStructuredResponseError):

        service.ask_assistant(
            QUERY,
            preferences=preferences,
        )


def test_general_question_without_catalog(
    service,
    mock_client,
    repository,
):

    mock_client.generate_json.side_effect = [
        {
            "intent": "general_question",
            "requires_clarification": False,
            "clarification_question": None,
        },
        {
            "answer": "A movie recommender helps discover films.",
            "intent": "general_question",
            "recommended_movie_ids": [],
            "requires_clarification": False,
            "clarification_question": None,
        },
    ]

    result = service.ask_assistant(
        "What is a movie recommender?"
    )

    assert result.intent == "general_question"

    assert result.recommended_movie_ids == ()

    repository.search_movies.assert_not_called()

    assert mock_client.generate_json.call_count == 2


# ============================================================
# 11. ERROR PROPAGATION AND PRIVACY
# ============================================================

@pytest.mark.parametrize(
    "exception_class",
    [
        GeminiConnectionError,
        GeminiRateLimitError,
    ],
)
def test_generation_errors_are_propagated(
    service,
    mock_client,
    exception_class,
):

    mock_client.generate_text.side_effect = (
        exception_class(
            "Synthetic generation failure."
        )
    )

    with pytest.raises(exception_class):

        service.generate_synopsis(1)

    assert service.get_cache_stats()[
        "total_entries"
    ] == 0


def test_external_metadata_is_not_sent_to_gemini(
    service,
    repository,
    movies,
    mock_client,
):

    private_marker = "SYNTHETIC_EXTERNAL_PRIVATE_MARKER"

    repository.get_movie_by_id.side_effect = None

    repository.get_movie_by_id.return_value = {
        **movies[0],
        "tmdb_metadata": {
            "overview": private_marker,
        },
        "api_key": private_marker,
        "internal_notes": private_marker,
    }

    service.generate_synopsis(1)

    kwargs = mock_client.generate_text.call_args.kwargs

    assert private_marker not in kwargs["prompt"]

    assert private_marker not in kwargs[
        "system_instruction"
    ]


def test_personal_preferences_are_not_cached(
    service,
    mock_client,
    preferences,
):

    mock_client.generate_json.return_value = (
        preferences.to_dict()
    )

    service.extract_preferences(
        "Synthetic personal movie preferences."
    )

    assert not service.cache_path.exists()


# ============================================================
# 12. USAGE STATISTICS AND CACHE MAINTENANCE
# ============================================================

def test_initial_service_statistics(service):

    stats = service.get_usage_stats()

    assert stats["request_count"] == 0

    assert stats["total_tokens"] == 0

    assert stats["cache_hits"] == 0

    assert stats["cache_misses"] == 0

    assert stats["cache_hit_rate"] == 0.0

    assert stats["client_initialized"] is False


def test_service_usage_and_cache_statistics(
    service,
    mock_client,
):

    service.generate_synopsis(1)

    service.generate_synopsis(1)

    mock_client.get_usage_stats.return_value = {
        "request_count": 1,
        "successful_requests": 1,
        "failed_requests": 0,
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
    }

    stats = service.get_usage_stats()

    assert stats["request_count"] == 1

    assert stats["total_tokens"] == 150

    assert stats["cache_hits"] == 1

    assert stats["cache_misses"] == 1

    assert stats["cache_writes"] == 1

    assert stats["cache_errors"] == 0

    assert stats["cache_hit_rate"] == 0.5


def test_cache_statistics_lazy_initialization(
    service,
    client_factory,
):

    stats = service.get_cache_stats()

    assert stats["total_entries"] == 0

    assert service.cache_path.is_file()

    client_factory.assert_not_called()


def test_cache_cleanup_preserves_active_entries(
    service,
):

    service.generate_synopsis(1)

    assert service.clean_expired_cache() == 0

    assert service.get_cache_stats()[
        "total_entries"
    ] == 1


def test_cache_cleanup_removes_expired_entries(
    service,
):

    clock_path = (
        "frameo.integrations.gemini.cache.time.time"
    )

    with patch(
        clock_path,
        return_value=1800000000,
    ):

        service.generate_synopsis(1)

    with patch(
        clock_path,
        return_value=1800000000 + 604800,
    ):

        assert service.clean_expired_cache() == 1

        assert service.get_cache_stats()[
            "total_entries"
        ] == 0
