
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Integration tests for TMDB and Gemini API endpoints."""

from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from frameo.api.app import create_app
from frameo.api.dependencies import ApplicationResources
from frameo.integrations.gemini.exceptions import (
    GeminiQuotaExceededError,
    GeminiTimeoutError,
    GeminiResponseError,
)
from frameo.integrations.gemini.schemas import (
    GeminiGenerationMetadata,
    GeneratedMovieSynopsis,
    MoviePreferences,
    RecommendationExplanation,
    MovieAssistantResponse,
)


# ============================================================
# 01. MOCKED INTEGRATION FIXTURES
# ============================================================

@pytest.fixture
def tmdb_service():
    """Provide a simulated TMDB enrichment service."""

    return Mock()


@pytest.fixture
def gemini_service():
    """Provide a simulated Gemini generation service."""

    return Mock()


@pytest.fixture
def integration_client(
    api_config,
    tmdb_service,
    gemini_service,
    monkeypatch,
):
    """Enable integrations without contacting external providers."""

    monkeypatch.delenv(
        "FRAMEO_API_ACCESS_TOKEN",
        raising=False,
    )

    monkeypatch.setattr(
        ApplicationResources,
        "create_tmdb_service",
        lambda self: tmdb_service,
    )

    monkeypatch.setattr(
        ApplicationResources,
        "create_gemini_service",
        lambda self: gemini_service,
    )

    config = replace(
        api_config,
        tmdb_enabled=True,
        gemini_enabled=True,
    )

    app = create_app(config)

    with TestClient(app) as client:
        yield client


@pytest.fixture
def generation_metadata():
    """Provide deterministic AI generation metadata."""

    return GeminiGenerationMetadata(
        model="gemini-3.5-flash-lite",
        generated_at="2026-01-01T12:00:00+00:00",
        language="es-ES",
        source="gemini",
    )


@pytest.fixture
def catalog_movie(api_database_path):
    """Retrieve a real movie from the isolated test catalog."""

    from frameo.storage.repository import MovieRepository

    repository = MovieRepository(api_database_path)

    return repository.get_movie_by_id(1)


# ============================================================
# 02. PUBLIC INTEGRATION INFORMATION
# ============================================================

def test_tmdb_attribution(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/tmdb/attribution"
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["provider"] == "TMDB"
    assert payload["website"] == "https://www.themoviedb.org/"

    assert payload["attribution"] == (
        "This product uses the TMDB API but "
        "is not endorsed or certified by TMDB."
    )


def test_gemini_disclosure(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/gemini/disclosure"
    )

    assert response.status_code == 200
    assert response.json()


# ============================================================
# 03. TMDB ENRICHMENT
# ============================================================

def test_tmdb_unavailable_metadata(
    integration_client,
    api_prefix,
    tmdb_service,
    catalog_movie,
):
    tmdb_service.enrich_movie.return_value = {
        **catalog_movie,
        "tmdb_metadata": None,
        "tmdb_metadata_available": False,
        "tmdb_metadata_source": None,
        "tmdb_enrichment_status": "temporarily_unavailable",
        "tmdb_identity_validation": None,
        "tmdb_cache_saved": False,
        "tmdb_error": "PRIVATE_PROVIDER_ERROR",
        "tmdb_directors": [],
        "tmdb_trailer_url": None,
    }

    response = integration_client.get(
        f"{api_prefix}/tmdb/movies/1",
        params={
            "language": "es-ES",
            "allow_stale": True,
        },
    )

    assert response.status_code == 200, response.text

    payload = response.json()

    assert payload["movie_id"] == 1
    assert payload["tmdb_metadata_available"] is False
    assert payload["tmdb_metadata"] is None

    assert payload["tmdb_error"] == (
        "TMDB is temporarily unavailable."
    )

    assert "PRIVATE_PROVIDER_ERROR" not in response.text

    tmdb_service.enrich_movie.assert_called_once_with(
        movie_id=1,
        language="es-ES",
        force_refresh=False,
        allow_stale=True,
    )


def test_tmdb_unknown_movie(
    integration_client,
    api_prefix,
    tmdb_service,
):
    tmdb_service.enrich_movie.return_value = None

    response = integration_client.get(
        f"{api_prefix}/tmdb/movies/999999999"
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "movie_not_found"


def test_tmdb_invalid_language(
    integration_client,
    api_prefix,
    tmdb_service,
):
    response = integration_client.get(
        f"{api_prefix}/tmdb/movies/1",
        params={"language": "invalid"},
    )

    assert response.status_code == 422

    tmdb_service.enrich_movie.assert_not_called()


# ============================================================
# 04. GEMINI SYNOPSIS GENERATION
# ============================================================

def test_gemini_synopsis(
    integration_client,
    api_prefix,
    gemini_service,
    generation_metadata,
    catalog_movie,
):
    synopsis = GeneratedMovieSynopsis(
        movie_id=1,
        title=catalog_movie["title"],
        release_year=1995,
        synopsis="Una aventura animada sobre juguetes.",
        spoiler_free=True,
        metadata=generation_metadata,
    )

    gemini_service.generate_synopsis.return_value = synopsis

    response = integration_client.post(
        f"{api_prefix}/gemini/synopsis/1",
        json={
            "language": "es-ES",
            "spoiler_free": True,
        },
    )

    assert response.status_code == 200, response.text

    payload = response.json()

    assert payload["movie_id"] == 1
    assert payload["synopsis"] == synopsis.synopsis
    assert payload["spoiler_free"] is True
    assert payload["ai_generated"] is True

    gemini_service.generate_synopsis.assert_called_once_with(
        movie_id=1,
        language="es-ES",
        spoiler_free=True,
        force_refresh=False,
    )


def test_gemini_forced_refresh_rejected(
    integration_client,
    api_prefix,
    gemini_service,
):
    response = integration_client.post(
        f"{api_prefix}/gemini/synopsis/1",
        json={"force_refresh": True},
    )

    assert response.status_code == 422

    gemini_service.generate_synopsis.assert_not_called()


# ============================================================
# 05. NATURAL LANGUAGE SEARCH
# ============================================================

def test_gemini_movie_search(
    integration_client,
    api_prefix,
    gemini_service,
    catalog_movie,
):
    preferences = MoviePreferences(
        genres=("Animation",),
        limit=3,
    )

    gemini_service.extract_preferences.return_value = preferences

    gemini_service.search_movies_from_preferences.return_value = [
        catalog_movie
    ]

    response = integration_client.post(
        f"{api_prefix}/gemini/search",
        json={
            "query": "Peliculas de animacion",
            "language": "es-ES",
            "limit": 3,
        },
    )

    assert response.status_code == 200, response.text

    payload = response.json()

    assert payload["result_count"] == 1
    assert payload["movies"][0]["movie_id"] == 1
    assert payload["preferences"]["genres"] == ["Animation"]

    gemini_service.search_movies_from_preferences.assert_called_once_with(
        preferences=preferences,
        limit=3,
    )


# ============================================================
# 06. RECOMMENDATION EXPLANATION
# ============================================================

def test_gemini_recommendation_explanation(
    integration_client,
    api_prefix,
    gemini_service,
    generation_metadata,
    catalog_movie,
):
    explanation = RecommendationExplanation(
        movie_id=1,
        title=catalog_movie["title"],
        explanation="Una pelicula de animacion y aventuras.",
        recommendation_type="unavailable",
        matching_genres=("Animation",),
        metadata=generation_metadata,
    )

    gemini_service.explain_recommendation.return_value = explanation

    response = integration_client.post(
        f"{api_prefix}/gemini/explanation/1",
        json={
            "language": "es-ES",
            "preferences": {
                "genres": ["Animation"],
            },
        },
    )

    assert response.status_code == 200, response.text

    payload = response.json()

    assert payload["movie_id"] == 1
    assert payload["explanation"] == explanation.explanation

    arguments = (
        gemini_service.explain_recommendation.call_args.kwargs
    )

    recommendation = arguments["recommendation"]

    assert recommendation["movie_id"] == 1
    assert recommendation["title"] == catalog_movie["title"]
    assert recommendation["recommendation_type"] == "unavailable"


# ============================================================
# 07. CONVERSATIONAL ASSISTANT
# ============================================================

def test_gemini_assistant(
    integration_client,
    api_prefix,
    gemini_service,
    generation_metadata,
):
    query = "Recomiendame una pelicula de animacion"

    result = MovieAssistantResponse(
        query=query,
        answer="Toy Story es una buena opcion.",
        intent="recommendation",
        metadata=generation_metadata,
        preferences=MoviePreferences(
            genres=("Animation",),
        ),
        recommended_movie_ids=(1,),
        requires_clarification=False,
    )

    gemini_service.ask_assistant.return_value = result

    response = integration_client.post(
        f"{api_prefix}/gemini/assistant",
        json={
            "query": query,
            "language": "es-ES",
            "movie_ids": [1],
        },
    )

    assert response.status_code == 200, response.text

    payload = response.json()

    assert payload["query"] == query
    assert payload["answer"] == result.answer
    assert payload["recommended_movie_ids"] == [1]
    assert payload["requires_clarification"] is False

    gemini_service.ask_assistant.assert_called_once()

    assert (
        gemini_service.ask_assistant.call_args.kwargs["movie_ids"]
        == [1]
    )


def test_gemini_unknown_context_movie(
    integration_client,
    api_prefix,
    gemini_service,
):
    response = integration_client.post(
        f"{api_prefix}/gemini/assistant",
        json={
            "query": "Tell me about this movie.",
            "movie_ids": [999999999],
        },
    )

    assert response.status_code == 422

    gemini_service.ask_assistant.assert_not_called()


# ============================================================
# 08. PROVIDER ERROR HANDLING
# ============================================================

def test_gemini_quota_exhaustion(
    integration_client,
    api_prefix,
    gemini_service,
):
    gemini_service.generate_synopsis.side_effect = (
        GeminiQuotaExceededError(
            "PRIVATE_QUOTA_ERROR",
            retry_after=120.4,
        )
    )

    response = integration_client.post(
        f"{api_prefix}/gemini/synopsis/1",
        json={},
    )

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "121"

    assert response.json()["error"]["code"] == (
        "ai_quota_exceeded"
    )

    assert "PRIVATE_QUOTA_ERROR" not in response.text


@pytest.mark.parametrize(
    ("exception", "expected_status"),
    [
        (GeminiTimeoutError, 504),
        (GeminiResponseError, 502),
    ],
)
def test_gemini_provider_errors(
    integration_client,
    api_prefix,
    gemini_service,
    exception,
    expected_status,
):
    gemini_service.generate_synopsis.side_effect = exception(
        "PRIVATE_PROVIDER_ERROR"
    )

    response = integration_client.post(
        f"{api_prefix}/gemini/synopsis/1",
        json={},
    )

    assert response.status_code == expected_status

    assert "PRIVATE_PROVIDER_ERROR" not in response.text
    assert "error" in response.json()


# ============================================================
# 09. DISABLED INTEGRATIONS
# ============================================================

@pytest.mark.parametrize(
    ("method", "endpoint"),
    [
        ("GET", "/tmdb/movies/1"),
        ("POST", "/gemini/synopsis/1"),
    ],
)
def test_disabled_integrations(
    api_client,
    api_prefix,
    method,
    endpoint,
):
    response = api_client.request(
        method,
        f"{api_prefix}{endpoint}",
    )

    assert response.status_code == 503

    assert response.json()["error"]["code"] == (
        "service_unavailable"
    )
