
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Regression tests for API security and error handling."""

import asyncio

from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from frameo.api.app import create_app
from frameo.api.dependencies import ApplicationResources
from frameo.api.schemas.common import ErrorEnvelope
from frameo.api.security import (
    RateLimitPolicy,
    SecurityManager,
    SecurityMiddleware,
)


# ============================================================
# 01. SECURITY MIDDLEWARE REGISTRATION
# ============================================================

@pytest.mark.parametrize(
    "origins",
    [
        (),
        ("http://localhost:3000",),
    ],
)
def test_security_registration(
    api_config,
    monkeypatch,
    origins,
):
    monkeypatch.delenv(
        "FRAMEO_API_ACCESS_TOKEN",
        raising=False,
    )

    config = replace(api_config, cors_origins=origins)
    app = create_app(config)

    assert any(
        middleware.cls is SecurityMiddleware
        for middleware in app.user_middleware
    )

    assert hasattr(app.state, "security_manager")


def test_security_headers(api_client, api_prefix):
    response = api_client.get(f"{api_prefix}/health/live")

    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"


# ============================================================
# 02. PRODUCTION AUTHENTICATION
# ============================================================

@pytest.mark.parametrize(
    ("configured_token", "authorization", "expected_status"),
    [
        (None, None, 503),
        ("a" * 40, None, 401),
        ("a" * 40, "Bearer invalid-token", 401),
    ],
)
def test_production_access_protection(
    api_config,
    api_prefix,
    monkeypatch,
    configured_token,
    authorization,
    expected_status,
):
    if configured_token is None:
        monkeypatch.delenv(
            "FRAMEO_API_ACCESS_TOKEN",
            raising=False,
        )
    else:
        monkeypatch.setenv(
            "FRAMEO_API_ACCESS_TOKEN",
            configured_token,
        )

    tmdb_factory = Mock(
        side_effect=AssertionError("Unexpected TMDB initialization.")
    )

    gemini_factory = Mock(
        side_effect=AssertionError("Unexpected Gemini initialization.")
    )

    monkeypatch.setattr(
        ApplicationResources,
        "create_tmdb_service",
        tmdb_factory,
    )

    monkeypatch.setattr(
        ApplicationResources,
        "create_gemini_service",
        gemini_factory,
    )

    config = replace(
        api_config,
        environment="production",
        docs_enabled=False,
        cors_origins=(),
        tmdb_enabled=True,
        gemini_enabled=True,
    )

    app = create_app(config)

    headers = {}

    if authorization is not None:
        headers["Authorization"] = authorization

    with TestClient(app) as client:
        for method, endpoint in [
            ("GET", "/tmdb/movies/1"),
            ("POST", "/gemini/synopsis/1"),
        ]:
            response = client.request(
                method,
                f"{api_prefix}{endpoint}",
                headers=headers,
            )

            assert response.status_code == expected_status

            ErrorEnvelope.model_validate(response.json())

            if expected_status == 401:
                assert response.headers[
                    "WWW-Authenticate"
                ] == "Bearer"

    tmdb_factory.assert_not_called()
    gemini_factory.assert_not_called()


def test_valid_production_credentials(
    api_config,
    api_prefix,
    monkeypatch,
):
    token = "a" * 40

    monkeypatch.setenv(
        "FRAMEO_API_ACCESS_TOKEN",
        token,
    )

    service = Mock()

    monkeypatch.setattr(
        ApplicationResources,
        "create_tmdb_service",
        lambda self: service,
    )

    config = replace(
        api_config,
        environment="production",
        docs_enabled=False,
        cors_origins=(),
        tmdb_enabled=True,
    )

    app = create_app(config)

    with TestClient(app) as client:
        response = client.get(
            f"{api_prefix}/tmdb/movies/0",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 422

    service.enrich_movie.assert_not_called()


# ============================================================
# 03. RATE AND CONCURRENCY LIMITS
# ============================================================

def test_rate_limit_expiration():
    current_time = [100.0]

    manager = SecurityManager(
        rate_limits={
            "general": RateLimitPolicy(2, 60),
        },
        clock=lambda: current_time[0],
    )

    for _ in range(2):
        decision = manager.acquire("client-a", "general")
        assert decision.allowed
        manager.release("general")

    decision = manager.acquire("client-a", "general")

    assert not decision.allowed
    assert decision.retry_after > 0

    current_time[0] += 61

    decision = manager.acquire("client-a", "general")

    assert decision.allowed

    manager.release("general")


def test_concurrency_limit():
    manager = SecurityManager(
        concurrency_limits={"recommendations": 1},
    )

    first = manager.acquire(
        "client-a",
        "recommendations",
    )

    second = manager.acquire(
        "client-b",
        "recommendations",
    )

    assert first.allowed
    assert not second.allowed

    manager.release("recommendations")

    third = manager.acquire(
        "client-b",
        "recommendations",
    )

    assert third.allowed

    manager.release("recommendations")

    assert manager.get_stats()["active_requests"] == {}


def test_http_rate_limit_and_cors(api_client, api_app):
    response = None

    for _ in range(121):
        response = api_client.get(
            "/",
            headers={"Origin": "http://localhost:3000"},
        )

        if response.status_code == 429:
            break

        assert response.status_code == 200

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0

    assert response.headers[
        "Access-Control-Allow-Origin"
    ] == "http://localhost:3000"

    ErrorEnvelope.model_validate(response.json())

    assert api_app.state.security_manager.get_stats()[
        "active_requests"
    ] == {}


# ============================================================
# 04. HTTP REQUEST BODY PROTECTION
# ============================================================

def test_declared_body_size_limit(api_client, api_prefix):
    response = api_client.post(
        f"{api_prefix}/recommendations/hybrid",
        content=b"x" * (128 * 1024 + 1),
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


@pytest.mark.parametrize(
    ("body", "expected_status"),
    [
        (b"abcdef", 200),
        (b"x" * 17, 413),
    ],
)
def test_actual_body_size_limit(
    api_config,
    body,
    expected_status,
):
    async def scenario():
        received = []
        responses = []

        async def downstream(scope, receive, send):
            message = await receive()
            received.append(message["body"])

            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            })

            await send({
                "type": "http.response.body",
                "body": b"OK",
            })

        manager = SecurityManager()

        middleware = SecurityMiddleware(
            app=downstream,
            config=api_config,
            manager=manager,
            max_body_bytes=16,
        )

        scope = {
            "type": "http",
            "method": "POST",
            "path": f"{api_config.api_prefix}/recommendations/hybrid",
            "headers": [],
            "client": ("127.0.0.1", 12345),
        }

        messages = iter([
            {
                "type": "http.request",
                "body": b"",
                "more_body": True,
            },
            {
                "type": "http.request",
                "body": body,
                "more_body": False,
            },
        ])

        async def receive():
            return next(messages)

        async def send(message):
            responses.append(message)

        await middleware(scope, receive, send)

        assert responses[0]["status"] == expected_status

        if expected_status == 200:
            assert received == [body]
        else:
            assert received == []

        assert manager.get_stats()["active_requests"] == {}

    asyncio.run(scenario())


# ============================================================
# 05. CENTRALIZED ERROR RESPONSES
# ============================================================

@pytest.mark.parametrize(
    ("method", "endpoint", "expected_status"),
    [
        ("GET", "/movies/0", 422),
        ("GET", "/movies/999999999", 404),
        ("POST", "/movies", 405),
        ("GET", "/unknown-endpoint", 404),
    ],
)
def test_standard_error_envelope(
    api_client,
    api_prefix,
    method,
    endpoint,
    expected_status,
):
    response = api_client.request(
        method,
        f"{api_prefix}{endpoint}",
    )

    assert response.status_code == expected_status

    envelope = ErrorEnvelope.model_validate(
        response.json()
    )

    assert envelope.error.code
    assert envelope.error.message
    assert response.headers["Cache-Control"] == "no-store"


def test_unexpected_errors_are_sanitized(api_app):
    @api_app.get("/test-internal-error")
    def failing_endpoint():
        raise RuntimeError("PRIVATE_INTERNAL_ERROR")

    with TestClient(
        api_app,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/test-internal-error")

    assert response.status_code == 500

    envelope = ErrorEnvelope.model_validate(
        response.json()
    )

    assert envelope.error.code == "internal_server_error"

    assert "PRIVATE_INTERNAL_ERROR" not in response.text


# ============================================================
# 06. OPENAPI CONTRACT VALIDATION
# ============================================================

def test_openapi_endpoint_contract(
    api_client,
    api_prefix,
):
    response = api_client.get("/openapi.json")

    assert response.status_code == 200

    document = response.json()

    assert document["info"]["title"] == "Frameo"

    paths = document["paths"]

    assert "/" in paths
    assert f"{api_prefix}/movies" in paths
    assert f"{api_prefix}/recommendations/hybrid" in paths
    assert f"{api_prefix}/tmdb/movies/{{movie_id}}" in paths
    assert f"{api_prefix}/gemini/assistant" in paths

    assert "ErrorEnvelope" in document["components"]["schemas"]


def test_openapi_references_are_resolvable(api_app):
    document = api_app.openapi()

    def inspect_references(value):
        if isinstance(value, dict):
            if "$ref" in value:
                reference = value["$ref"]

                if reference.startswith("#/"):
                    target = document

                    for part in reference[2:].split("/"):
                        part = part.replace("~1", "/")
                        part = part.replace("~0", "~")
                        target = target[part]

            for child in value.values():
                inspect_references(child)

        elif isinstance(value, list):
            for child in value:
                inspect_references(child)

    inspect_references(document)


def test_openapi_schema_is_cached(api_app):
    first = api_app.openapi()
    second = api_app.openapi()

    assert first is second
