"""Regression coverage for opt-in production browser access."""
from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from frameo.api.app import create_app
from frameo.api.dependencies import ApplicationResources


@pytest.fixture
def production_app(api_config, monkeypatch):
    monkeypatch.setenv("FRAMEO_API_ACCESS_TOKEN", "a" * 40)
    monkeypatch.setattr(ApplicationResources, "create_tmdb_service", lambda self: Mock())
    monkeypatch.setattr(ApplicationResources, "create_gemini_service", lambda self: Mock())
    config = replace(api_config, environment="production", docs_enabled=False,
                     cors_origins=(), tmdb_enabled=True, gemini_enabled=True)
    app = create_app(config)
    app.state.browser_integration_access = True
    return app


def test_public_tmdb_access(production_app, api_prefix):
    with TestClient(production_app) as client:
        # Invalid movie ID reaches validation without invoking the provider.
        assert client.get(f"{api_prefix}/tmdb/movies/0").status_code == 422


@pytest.mark.parametrize("authorization", [None, "Bearer invalid-session"])
def test_ai_rejects_unauthenticated_requests(production_app, api_prefix, authorization):
    headers = {"Authorization": authorization} if authorization else {}
    with TestClient(production_app) as client:
        response = client.post(f"{api_prefix}/gemini/synopsis/0", json={}, headers=headers)
        assert response.status_code == 401


def test_ai_accepts_session_and_rejects_revocation(production_app, api_prefix):
    with TestClient(production_app) as client:
        service = production_app.state.resources.get_user_service()
        service.register("deployment_test", "Strong-test-password-123", "Deployment Test")
        session = service.login("deployment_test", "Strong-test-password-123")
        headers = {"Authorization": f"Bearer {session.token}"}
        url = f"{api_prefix}/gemini/synopsis/0"
        assert client.post(url, json={}, headers=headers).status_code == 422
        service.logout(session.token)
        assert client.post(url, json={}, headers=headers).status_code == 401


def test_standalone_policy_unchanged(production_app, api_prefix):
    production_app.state.browser_integration_access = False
    with TestClient(production_app) as client:
        assert client.get(f"{api_prefix}/tmdb/movies/0").status_code == 401


def test_missing_shared_token_fails_closed(api_config, api_prefix, monkeypatch):
    monkeypatch.delenv("FRAMEO_API_ACCESS_TOKEN", raising=False)
    app = create_app(replace(api_config, environment="production", docs_enabled=False,
                             cors_origins=(), tmdb_enabled=True))
    app.state.browser_integration_access = True
    with TestClient(app) as client:
        assert client.get(f"{api_prefix}/tmdb/movies/0").status_code == 503
