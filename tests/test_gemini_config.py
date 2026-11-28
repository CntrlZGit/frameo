
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Automated tests for the Gemini configuration module."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from frameo.integrations.gemini.config import (
    API_KEY_ENV_VARIABLE,
    DEFAULT_MODEL,
    DEFAULT_TEMPERATURE,
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_TIMEOUT,
    DEFAULT_MAX_RETRIES,
    DEFAULT_RETRY_DELAY,
    DEFAULT_LANGUAGE,
    GeminiConfig,
    load_gemini_config,
)


# ============================================================
# 01. TEST CONSTANTS
# ============================================================

TEST_API_KEY = "synthetic-gemini-test-key"


# ============================================================
# 02. TEST FIXTURES
# ============================================================

@pytest.fixture
def config():
    """Provide a valid Gemini configuration."""

    return GeminiConfig(
        api_key=TEST_API_KEY,
    )


@pytest.fixture
def isolated_environment(monkeypatch, tmp_path):
    """Isolate environment variables and dotenv files."""

    monkeypatch.delenv(
        API_KEY_ENV_VARIABLE,
        raising=False,
    )

    monkeypatch.delenv(
        "PYTHON_DOTENV_DISABLED",
        raising=False,
    )

    monkeypatch.chdir(tmp_path)

    return tmp_path


# ============================================================
# 03. DEFAULT CONFIGURATION TESTS
# ============================================================

def test_default_api_key(config):
    assert config.api_key == TEST_API_KEY


def test_default_model(config):
    assert config.model == DEFAULT_MODEL


def test_default_temperature(config):
    assert config.temperature == DEFAULT_TEMPERATURE


def test_default_max_output_tokens(config):
    assert config.max_output_tokens == DEFAULT_MAX_OUTPUT_TOKENS


def test_default_timeout(config):
    assert config.timeout == DEFAULT_TIMEOUT


def test_default_max_retries(config):
    assert config.max_retries == DEFAULT_MAX_RETRIES


def test_default_retry_delay(config):
    assert config.retry_delay == DEFAULT_RETRY_DELAY


def test_default_language(config):
    assert config.language == DEFAULT_LANGUAGE


def test_default_values():
    assert DEFAULT_MODEL == "gemini-3.5-flash-lite"
    assert DEFAULT_TEMPERATURE == 0.3
    assert DEFAULT_MAX_OUTPUT_TOKENS == 1024
    assert DEFAULT_TIMEOUT == 30.0
    assert DEFAULT_MAX_RETRIES == 2
    assert DEFAULT_RETRY_DELAY == 2.0
    assert DEFAULT_LANGUAGE == "es-ES"


def test_environment_variable_name():
    assert API_KEY_ENV_VARIABLE == "GEMINI_API_KEY"


# ============================================================
# 04. CUSTOM CONFIGURATION TESTS
# ============================================================

def test_custom_configuration():

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        model="custom-gemini-model",
        temperature=0.7,
        max_output_tokens=512,
        timeout=45.0,
        max_retries=4,
        retry_delay=3.0,
        language="en-US",
    )

    assert config.api_key == TEST_API_KEY
    assert config.model == "custom-gemini-model"
    assert config.temperature == 0.7
    assert config.max_output_tokens == 512
    assert config.timeout == 45.0
    assert config.max_retries == 4
    assert config.retry_delay == 3.0
    assert config.language == "en-US"


# ============================================================
# 05. API KEY VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "api_key",
    [
        None,
        "",
        " ",
        "   ",
        "\t",
        "\n",
        "invalid key",
        " invalid-key",
        "invalid-key ",
        "invalid\tkey",
        "invalid\nkey",
        "your_gemini_api_key_here",
        "YOUR_GEMINI_API_KEY_HERE",
        "your_api_key_here",
        "your_api_key",
        123,
        True,
        b"invalid-key",
        [],
        {},
    ],
)
def test_invalid_api_key(api_key):

    with pytest.raises(ValueError):
        GeminiConfig(api_key=api_key)


@pytest.mark.parametrize(
    "api_key",
    [
        "valid-key",
        "AIzaSyntheticTestKey123",
        "synthetic_key_123",
    ],
)
def test_valid_api_key(api_key):

    config = GeminiConfig(
        api_key=api_key,
    )

    assert config.api_key == api_key


# ============================================================
# 06. MODEL VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "model",
    [
        None,
        "",
        " ",
        "\t",
        "\n",
        "gemini model",
        " gemini-model",
        "gemini-model ",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_model(model):

    with pytest.raises(
        ValueError,
        match="Gemini model",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
            model=model,
        )


@pytest.mark.parametrize(
    "model",
    [
        "gemini-3.5-flash-lite",
        "custom-model",
        "models/custom-model",
    ],
)
def test_valid_model(model):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        model=model,
    )

    assert config.model == model


# ============================================================
# 07. TEMPERATURE VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "temperature",
    [
        None,
        -1,
        -0.01,
        2.01,
        3,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
        "0.3",
        [],
        {},
        10**1000,
    ],
)
def test_invalid_temperature(temperature):

    with pytest.raises(
        ValueError,
        match="Temperature",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
            temperature=temperature,
        )


@pytest.mark.parametrize(
    "temperature",
    [
        0,
        0.0,
        0.1,
        0.3,
        0.5,
        1,
        1.5,
        2,
        2.0,
    ],
)
def test_valid_temperature(temperature):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        temperature=temperature,
    )

    assert config.temperature == temperature


# ============================================================
# 08. OUTPUT TOKEN VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "max_output_tokens",
    [
        None,
        0,
        -1,
        -1024,
        1.5,
        1024.0,
        float("nan"),
        float("inf"),
        True,
        False,
        "1024",
        [],
        {},
    ],
)
def test_invalid_max_output_tokens(max_output_tokens):

    with pytest.raises(
        ValueError,
        match="Maximum output tokens",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
            max_output_tokens=max_output_tokens,
        )


@pytest.mark.parametrize(
    "max_output_tokens",
    [
        1,
        128,
        256,
        512,
        1024,
        2048,
    ],
)
def test_valid_max_output_tokens(max_output_tokens):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_output_tokens=max_output_tokens,
    )

    assert config.max_output_tokens == max_output_tokens


# ============================================================
# 09. TIMEOUT VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "timeout",
    [
        None,
        0,
        0.0,
        -1,
        -0.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
        "30",
        [],
        {},
        10**1000,
    ],
)
def test_invalid_timeout(timeout):

    with pytest.raises(
        ValueError,
        match="Timeout",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
            timeout=timeout,
        )


@pytest.mark.parametrize(
    "timeout",
    [
        0.1,
        1,
        5.5,
        15,
        30.0,
        60.0,
    ],
)
def test_valid_timeout(timeout):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        timeout=timeout,
    )

    assert config.timeout == timeout


# ============================================================
# 10. MAXIMUM RETRY VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "max_retries",
    [
        None,
        -1,
        -10,
        0.5,
        2.0,
        float("nan"),
        float("inf"),
        True,
        False,
        "2",
        [],
        {},
    ],
)
def test_invalid_max_retries(max_retries):

    with pytest.raises(
        ValueError,
        match="Maximum retries",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
            max_retries=max_retries,
        )


@pytest.mark.parametrize(
    "max_retries",
    [
        0,
        1,
        2,
        3,
        5,
        10,
    ],
)
def test_valid_max_retries(max_retries):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_retries=max_retries,
    )

    assert config.max_retries == max_retries


# ============================================================
# 11. RETRY DELAY VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "retry_delay",
    [
        None,
        -1,
        -0.01,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
        "2",
        [],
        {},
        10**1000,
    ],
)
def test_invalid_retry_delay(retry_delay):

    with pytest.raises(
        ValueError,
        match="Retry delay",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
            retry_delay=retry_delay,
        )


@pytest.mark.parametrize(
    "retry_delay",
    [
        0,
        0.0,
        0.1,
        1,
        2.0,
        5,
        60.0,
    ],
)
def test_valid_retry_delay(retry_delay):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        retry_delay=retry_delay,
    )

    assert config.retry_delay == retry_delay


# ============================================================
# 12. LANGUAGE VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "language",
    [
        None,
        "",
        " ",
        "   ",
        "\t",
        "\n",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_language(language):

    with pytest.raises(
        ValueError,
        match="Language",
    ):
        GeminiConfig(
            api_key=TEST_API_KEY,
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
        "es",
        "en",
    ],
)
def test_valid_language(language):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        language=language,
    )

    assert config.language == language


# ============================================================
# 13. CREDENTIAL PROTECTION TESTS
# ============================================================

def test_api_key_hidden_from_repr(config):

    assert TEST_API_KEY not in repr(config)


def test_api_key_hidden_from_str(config):

    assert TEST_API_KEY not in str(config)


def test_api_key_field_hidden_from_repr(config):

    assert "api_key=" not in repr(config)


def test_nonsecret_fields_visible_in_repr(config):

    representation = repr(config)

    assert DEFAULT_MODEL in representation
    assert DEFAULT_LANGUAGE in representation
    assert "temperature=" in representation
    assert "timeout=" in representation


def test_invalid_api_key_not_exposed_in_error():

    invalid_key = "synthetic invalid secret"

    with pytest.raises(ValueError) as error:

        GeminiConfig(
            api_key=invalid_key,
        )

    assert invalid_key not in str(error.value)


def test_configuration_error_does_not_expose_key():

    with pytest.raises(ValueError) as error:

        GeminiConfig(
            api_key=TEST_API_KEY,
            temperature=-1,
        )

    assert TEST_API_KEY not in str(error.value)


# ============================================================
# 14. IMMUTABILITY TESTS
# ============================================================

@pytest.mark.parametrize(
    "attribute,value",
    [
        ("api_key", "replacement-key"),
        ("model", "another-model"),
        ("temperature", 1.0),
        ("max_output_tokens", 256),
        ("timeout", 60.0),
        ("max_retries", 5),
        ("retry_delay", 10.0),
        ("language", "en-US"),
    ],
)
def test_configuration_is_immutable(
    config,
    attribute,
    value,
):

    with pytest.raises(FrozenInstanceError):

        setattr(
            config,
            attribute,
            value,
        )


def test_configuration_uses_slots(config):

    assert not hasattr(config, "__dict__")


def test_configuration_equality():

    first = GeminiConfig(
        api_key=TEST_API_KEY,
    )

    second = GeminiConfig(
        api_key=TEST_API_KEY,
    )

    assert first == second


def test_configuration_hashability(config):

    assert isinstance(hash(config), int)


# ============================================================
# 15. ENVIRONMENT LOADING TESTS
# ============================================================

def test_load_from_environment(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        TEST_API_KEY,
    )

    config = load_gemini_config()

    assert isinstance(config, GeminiConfig)
    assert config.api_key == TEST_API_KEY


def test_load_from_default_dotenv(
    isolated_environment,
):

    env_file = isolated_environment / ".env"

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}={TEST_API_KEY}\n",
        encoding="utf-8",
    )

    config = load_gemini_config()

    assert config.api_key == TEST_API_KEY


def test_load_from_explicit_path(
    isolated_environment,
):

    env_file = isolated_environment / "custom.env"

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}={TEST_API_KEY}\n",
        encoding="utf-8",
    )

    config = load_gemini_config(
        env_path=env_file,
    )

    assert config.api_key == TEST_API_KEY


def test_load_from_string_path(
    isolated_environment,
):

    env_file = isolated_environment / "custom.env"

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}={TEST_API_KEY}\n",
        encoding="utf-8",
    )

    config = load_gemini_config(
        env_path=str(env_file),
    )

    assert config.api_key == TEST_API_KEY


def test_load_from_relative_path(
    isolated_environment,
):

    env_file = Path("relative.env")

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}={TEST_API_KEY}\n",
        encoding="utf-8",
    )

    config = load_gemini_config(
        env_path=env_file,
    )

    assert config.api_key == TEST_API_KEY


def test_environment_has_priority_over_dotenv(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        "environment-test-key",
    )

    env_file = isolated_environment / ".env"

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}=dotenv-test-key\n",
        encoding="utf-8",
    )

    config = load_gemini_config()

    assert config.api_key == "environment-test-key"


def test_load_strips_api_key_whitespace(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        f"  {TEST_API_KEY}  ",
    )

    config = load_gemini_config()

    assert config.api_key == TEST_API_KEY


def test_load_preserves_default_configuration(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        TEST_API_KEY,
    )

    config = load_gemini_config()

    assert config == GeminiConfig(
        api_key=TEST_API_KEY,
    )


def test_load_hides_api_key(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        TEST_API_KEY,
    )

    config = load_gemini_config()

    assert TEST_API_KEY not in repr(config)


def test_load_without_dotenv_when_environment_exists(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        TEST_API_KEY,
    )

    missing_file = (
        isolated_environment / "missing.env"
    )

    config = load_gemini_config(
        env_path=missing_file,
    )

    assert config.api_key == TEST_API_KEY


# ============================================================
# 16. INVALID ENVIRONMENT TESTS
# ============================================================

def test_missing_api_key(isolated_environment):

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY is missing",
    ):
        load_gemini_config()


def test_empty_environment_api_key(
    isolated_environment,
    monkeypatch,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        "",
    )

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY is missing",
    ):
        load_gemini_config()


@pytest.mark.parametrize(
    "api_key",
    [
        "   ",
        "\t",
        "invalid key",
        "your_gemini_api_key_here",
    ],
)
def test_invalid_environment_api_key(
    isolated_environment,
    monkeypatch,
    api_key,
):

    monkeypatch.setenv(
        API_KEY_ENV_VARIABLE,
        api_key,
    )

    with pytest.raises(ValueError):
        load_gemini_config()


def test_dotenv_without_api_key(
    isolated_environment,
):

    env_file = isolated_environment / ".env"

    env_file.write_text(
        "# Synthetic environment file\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY is missing",
    ):
        load_gemini_config()


def test_dotenv_with_empty_api_key(
    isolated_environment,
):

    env_file = isolated_environment / ".env"

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}=\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY is missing",
    ):
        load_gemini_config()


def test_dotenv_with_placeholder(
    isolated_environment,
):

    env_file = isolated_environment / ".env"

    env_file.write_text(
        f"{API_KEY_ENV_VARIABLE}=your_gemini_api_key_here\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="placeholder",
    ):
        load_gemini_config()


def test_missing_explicit_dotenv_file(
    isolated_environment,
):

    missing_file = (
        isolated_environment / "missing.env"
    )

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY is missing",
    ):
        load_gemini_config(
            env_path=missing_file,
        )
