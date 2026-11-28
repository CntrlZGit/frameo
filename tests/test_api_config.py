
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for API configuration and application lifecycle."""

from dataclasses import replace

import pytest

from fastapi.testclient import TestClient

from frameo.api.app import create_app
from frameo.api.config import APIConfig, load_api_config
from frameo.api.dependencies import ApplicationResources


# ============================================================
# 01. API CONFIGURATION
# ============================================================

def test_default_api_configuration():
    config = APIConfig()

    assert config.app_name == "Frameo"
    assert config.api_prefix == "/api/v1"
    assert config.port == 8000
    assert config.default_page_size == 20
    assert config.max_page_size == 100
    assert config.debug is False


@pytest.mark.parametrize(
    "parameters",
    [
        {"environment": "invalid"},
        {"port": 0},
        {"port": 65536},
        {"default_page_size": 0},
        {"max_page_size": 101},
        {"default_page_size": 50, "max_page_size": 20},
        {"environment": "production", "debug": True},
    ],
)
def test_invalid_api_configuration(parameters):
    with pytest.raises(ValueError):
        APIConfig(**parameters)


def test_production_environment_defaults(tmp_path, monkeypatch):
    for name in (
        "FRAMEO_ENVIRONMENT",
        "FRAMEO_DEBUG",
        "FRAMEO_DOCS_ENABLED",
        "FRAMEO_TMDB_ENABLED",
        "FRAMEO_GEMINI_ENABLED",
        "FRAMEO_CORS_ORIGINS",
    ):
        monkeypatch.delenv(name, raising=False)

    env_path = tmp_path / ".env"

    env_path.write_text(
        "FRAMEO_ENVIRONMENT=production\n",
        encoding="utf-8",
    )

    config = load_api_config(env_path)

    assert config.is_production
    assert config.debug is False
    assert config.docs_enabled is False
    assert config.tmdb_enabled is False
    assert config.gemini_enabled is False
    assert config.cors_origins == ()


# ============================================================
# 02. APPLICATION FACTORY AND LIFECYCLE
# ============================================================

def test_application_initial_state(api_app):
    assert api_app.state.started is False
    assert api_app.state.resources is None
    assert hasattr(api_app.state, "security_manager")


def test_application_lifecycle(api_app):
    with TestClient(api_app):
        assert api_app.state.started is True

        resources = api_app.state.resources

        assert isinstance(resources, ApplicationResources)
        assert resources.is_closed is False

    assert api_app.state.started is False
    assert api_app.state.resources is None
    assert resources.is_closed is True


def test_missing_catalog_prevents_startup(api_config, tmp_path):
    config = replace(
        api_config,
        database_path=tmp_path / "missing.db",
    )

    app = create_app(config)

    with pytest.raises(FileNotFoundError):
        with TestClient(app):
            pass


# ============================================================
# 03. SHARED APPLICATION RESOURCES
# ============================================================

def test_resources_initialize_lazily(api_app, api_client):
    resources = api_app.state.resources

    stats = resources.get_resource_stats()

    assert stats["initialized_resource_count"] == 0
    assert stats["initialized_resources"] == []


def test_repository_resource_is_reused(api_app, api_client):
    resources = api_app.state.resources

    first_repository = resources.get_repository()
    second_repository = resources.get_repository()

    assert first_repository is second_repository

    stats = resources.get_resource_stats()

    assert stats["repository_initialized"] is True
    assert stats["initialized_resource_count"] == 1


def test_root_application_metadata(api_client, api_config):
    response = api_client.get("/")

    assert response.status_code == 200

    payload = response.json()

    assert payload["name"] == api_config.app_name
    assert payload["version"] == api_config.app_version
    assert payload["api_prefix"] == api_config.api_prefix
    assert payload["message"] == "Your next favorite movie."
    assert payload["documentation"] == api_config.docs_url
