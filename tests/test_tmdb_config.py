# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for TMDB configuration and credential loading."""

from dataclasses import FrozenInstanceError
from unittest.mock import Mock

import pytest

from frameo.integrations.tmdb import config as config_module
from frameo.integrations.tmdb.config import TMDBConfig, load_tmdb_config


TOKEN = "synthetic-test-token"
ENV_KEY = "TMDB_READ_ACCESS_TOKEN"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    """Prevent tests from reading real credentials or dotenv files."""
    monkeypatch.delenv(ENV_KEY, raising=False)
    loader = Mock(return_value=False)
    monkeypatch.setattr(config_module, "load_dotenv", loader)
    return loader


def test_defaults():
    config = TMDBConfig(TOKEN)
    assert config.language == "en-US"
    assert config.timeout == 15.0
    assert config.max_retries == 3
    assert config.retry_delay == 1.0


def test_official_urls():
    config = TMDBConfig(TOKEN)
    assert config.base_url == "https://api.themoviedb.org/3"
    assert config.image_base_url == "https://image.tmdb.org/t/p"


def test_custom_configuration():
    config = TMDBConfig(TOKEN, "es-ES", 8.5, 2, 0.25)
    assert (config.language, config.timeout, config.max_retries, config.retry_delay) == (
        "es-ES", 8.5, 2, 0.25
    )


def test_headers():
    assert TMDBConfig(TOKEN).get_headers() == {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/json",
    }


def test_headers_are_independent():
    config = TMDBConfig(TOKEN)
    headers = config.get_headers()
    headers["Authorization"] = "changed"
    assert config.get_headers()["Authorization"] == f"Bearer {TOKEN}"


def test_token_hidden_in_repr_and_str():
    config = TMDBConfig(TOKEN)
    assert TOKEN not in repr(config)
    assert TOKEN not in str(config)
    assert "read_access_token" not in repr(config)


@pytest.mark.parametrize("field,value", [
    ("read_access_token", "other-token"), ("language", "es-ES"),
    ("timeout", 2), ("max_retries", 0), ("retry_delay", 0),
])
def test_configuration_is_frozen(field, value):
    with pytest.raises(FrozenInstanceError):
        setattr(TMDBConfig(TOKEN), field, value)


@pytest.mark.parametrize("token", [None, 123, True, b"token", "", " ", "a b", "a\tb", "a\nb", " token", "token "])
def test_invalid_token(token):
    with pytest.raises(ValueError, match="valid TMDB read access token"):
        TMDBConfig(token)


@pytest.mark.parametrize("token", ["your_token_here", "your_tmdb_read_access_token_here", "YOUR_TOKEN_HERE", "YOUR_TMDB_READ_ACCESS_TOKEN_HERE"])
def test_placeholder_token(token):
    with pytest.raises(ValueError, match="placeholder"):
        TMDBConfig(token)


@pytest.mark.parametrize("language", [None, 1, True, "", " ", "\t\n"])
def test_invalid_language(language):
    with pytest.raises(ValueError, match="Language"):
        TMDBConfig(TOKEN, language=language)


@pytest.mark.parametrize("language", ["en-US", "es-ES", "fr-FR"])
def test_valid_language(language):
    assert TMDBConfig(TOKEN, language=language).language == language


@pytest.mark.parametrize("timeout", [None, True, False, "15", 0, -1, float("nan"), float("inf"), -float("inf")])
def test_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="Timeout"):
        TMDBConfig(TOKEN, timeout=timeout)


@pytest.mark.parametrize("timeout", [1, 0.1, 15.0, 60])
def test_valid_timeout(timeout):
    assert TMDBConfig(TOKEN, timeout=timeout).timeout == timeout


@pytest.mark.parametrize("retries", [None, True, False, "3", -1, 1.5, 3.0, float("inf"), float("nan")])
def test_invalid_max_retries(retries):
    with pytest.raises(ValueError, match="Maximum retries"):
        TMDBConfig(TOKEN, max_retries=retries)


@pytest.mark.parametrize("retries", [0, 1, 3, 10])
def test_valid_max_retries(retries):
    assert TMDBConfig(TOKEN, max_retries=retries).max_retries == retries


@pytest.mark.parametrize("delay", [None, True, False, "1", -1, -0.1, float("inf"), -float("inf"), float("nan")])
def test_invalid_retry_delay(delay):
    with pytest.raises(ValueError, match="Retry delay"):
        TMDBConfig(TOKEN, retry_delay=delay)


@pytest.mark.parametrize("delay", [0, 0.0, 0.25, 1, 60.0])
def test_valid_retry_delay(delay):
    assert TMDBConfig(TOKEN, retry_delay=delay).retry_delay == delay


def test_load_environment_token(monkeypatch, isolated_environment):
    monkeypatch.setenv(ENV_KEY, TOKEN)
    config = load_tmdb_config()
    assert config == TMDBConfig(TOKEN)
    isolated_environment.assert_called_once_with(override=False)


def test_load_token_strips_outer_whitespace(monkeypatch):
    monkeypatch.setenv(ENV_KEY, f"  {TOKEN}  ")
    assert load_tmdb_config().read_access_token == TOKEN


@pytest.mark.parametrize("token", [None, ""])
def test_missing_environment_token(monkeypatch, token):
    if token is not None:
        monkeypatch.setenv(ENV_KEY, token)
    with pytest.raises(ValueError, match="TMDB_READ_ACCESS_TOKEN is missing"):
        load_tmdb_config()


@pytest.mark.parametrize("token", ["  ", "a b", "your_token_here", "your_tmdb_read_access_token_here"])
def test_invalid_environment_token(monkeypatch, token):
    monkeypatch.setenv(ENV_KEY, token)
    with pytest.raises(ValueError):
        load_tmdb_config()


@pytest.mark.parametrize("existing", [None, "environment-token"])
def test_dotenv_loading_and_precedence(monkeypatch, tmp_path, existing):
    """Use a real dotenv loader restricted to a temporary synthetic file."""
    from dotenv import load_dotenv

    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text(f"{ENV_KEY}={TOKEN}\n", encoding="utf-8")
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    if existing is not None:
        monkeypatch.setenv(ENV_KEY, existing)

    def load_test_file(*, override):
        return load_dotenv(dotenv_path=dotenv_path, override=override)

    monkeypatch.setattr(config_module, "load_dotenv", load_test_file)
    assert load_tmdb_config().read_access_token == (existing or TOKEN)
