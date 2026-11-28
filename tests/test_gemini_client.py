
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Automated tests for the Gemini API client."""

from types import SimpleNamespace
from unittest.mock import Mock, patch, call

import httpx
import httpx2
import pytest

from google.genai import errors, types

from frameo.integrations.gemini.config import GeminiConfig

from frameo.integrations.gemini.client import (
    GeminiClient,
    MAX_RETRY_DELAY,
)

from frameo.integrations.gemini.exceptions import (
    GeminiError,
    GeminiConfigurationError,
    GeminiConnectionError,
    GeminiTimeoutError,
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiInvalidRequestError,
    GeminiModelNotFoundError,
    GeminiRateLimitError,
    GeminiQuotaExceededError,
    GeminiServerError,
    GeminiResponseError,
    GeminiEmptyResponseError,
    GeminiContentBlockedError,
    GeminiTruncatedResponseError,
    GeminiStructuredResponseError,
)


# ============================================================
# 01. TEST CONSTANTS
# ============================================================

TEST_API_KEY = "synthetic-gemini-test-key"

TEST_PROMPT = "Recommend a science fiction movie."

TEST_RESPONSE = "Synthetic Gemini response."

TEST_SYSTEM_INSTRUCTION = (
    "You are Frameo's movie discovery assistant."
)

SLEEP_PATH = (
    "frameo.integrations.gemini.client.time.sleep"
)


# ============================================================
# 02. RESPONSE BUILDERS
# ============================================================

def build_response(
    text=TEST_RESPONSE,
    finish_reason="STOP",
    block_reason=None,
    include_candidates=True,
    include_usage=True,
    input_tokens=10,
    output_tokens=5,
    total_tokens=15,
):

    return SimpleNamespace(
        text=text,
        candidates=(
            [
                SimpleNamespace(
                    finish_reason=finish_reason,
                )
            ]
            if include_candidates
            else []
        ),
        prompt_feedback=SimpleNamespace(
            block_reason=block_reason,
        ),
        usage_metadata=(
            SimpleNamespace(
                prompt_token_count=input_tokens,
                candidates_token_count=output_tokens,
                total_token_count=total_tokens,
            )
            if include_usage
            else None
        ),
    )


def build_api_error(
    status_code,
    details=None,
    response=None,
):

    error_class = (
        errors.ServerError
        if status_code >= 500
        else errors.ClientError
    )

    payload = {
        "error": {
            "code": status_code,
            "message": "Synthetic provider error.",
            "details": (
                []
                if details is None
                else details
            ),
        }
    }

    error = error_class(
        status_code,
        payload,
    )

    if response is not None:
        error.response = response

    return error


def build_quota_error(
    quota_id,
    retry_after=None,
):

    details = [
        {
            "@type": "type.googleapis.com/google.rpc.QuotaFailure",
            "violations": [
                {
                    "quotaId": quota_id,
                }
            ],
        }
    ]

    if retry_after is not None:
        details.append(
            {
                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                "retryDelay": retry_after,
            }
        )

    return build_api_error(
        429,
        details=details,
    )


# ============================================================
# 03. TEST FIXTURES
# ============================================================

@pytest.fixture
def config():

    return GeminiConfig(
        api_key=TEST_API_KEY,
        max_retries=2,
        retry_delay=2.0,
    )


@pytest.fixture
def sdk_client():

    sdk = Mock()

    sdk.models.generate_content.return_value = (
        build_response()
    )

    return sdk


@pytest.fixture(autouse=True)
def prevent_real_sdk_initialization(monkeypatch):

    def forbidden_sdk(*args, **kwargs):

        raise AssertionError(
            "Real Gemini SDK initialization is forbidden in tests."
        )

    monkeypatch.setattr(
        "frameo.integrations.gemini.client.genai.Client",
        forbidden_sdk,
    )


@pytest.fixture(autouse=True)
def mock_sleep():

    with patch(SLEEP_PATH) as sleeper:

        yield sleeper


@pytest.fixture
def client(config, sdk_client):

    with GeminiClient(
        config=config,
        sdk_client=sdk_client,
    ) as instance:

        yield instance


# ============================================================
# 04. INITIALIZATION TESTS
# ============================================================

def test_client_initialization(client):

    assert isinstance(client, GeminiClient)
    assert not client.is_closed


def test_client_preserves_configuration(
    client,
    config,
):

    assert client.config is config


def test_client_uses_injected_sdk(
    client,
    sdk_client,
):

    assert client._client is sdk_client


def test_initial_last_usage(client):

    assert client.get_last_usage() is None


def test_initial_usage_statistics(client):

    assert client.get_usage_stats() == {
        "request_count": 0,
        "successful_requests": 0,
        "failed_requests": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }


@pytest.mark.parametrize(
    "invalid_config",
    [
        "",
        "invalid",
        123,
        True,
        [],
        {},
        object(),
    ],
)
def test_invalid_configuration(
    invalid_config,
    sdk_client,
):

    with pytest.raises(GeminiConfigurationError):

        GeminiClient(
            config=invalid_config,
            sdk_client=sdk_client,
        )


@pytest.mark.parametrize(
    "exception_class",
    [
        ValueError,
        TypeError,
        OSError,
    ],
)
def test_configuration_loading_failure(
    exception_class,
    sdk_client,
):

    with patch(
        "frameo.integrations.gemini.client.load_gemini_config",
        side_effect=exception_class("Sensitive error."),
    ):

        with pytest.raises(
            GeminiConfigurationError
        ) as error:

            GeminiClient(
                sdk_client=sdk_client,
            )

    assert "Sensitive error." not in str(error.value)


def test_automatic_configuration_loading(
    config,
    sdk_client,
):

    with patch(
        "frameo.integrations.gemini.client.load_gemini_config",
        return_value=config,
    ) as loader:

        with GeminiClient(
            sdk_client=sdk_client,
        ) as client:

            assert client.config is config

    loader.assert_called_once_with()


def test_sdk_initialization_parameters(
    config,
    sdk_client,
):

    with patch(
        "frameo.integrations.gemini.client.genai.Client",
        return_value=sdk_client,
    ) as factory:

        with GeminiClient(config=config):

            factory.assert_called_once()

            arguments = factory.call_args.kwargs

            assert arguments["api_key"] == TEST_API_KEY
            assert arguments["vertexai"] is False

            options = arguments["http_options"]

            assert options.timeout == 30000
            assert options.retry_options.attempts == 1

    sdk_client.close.assert_called_once_with()


@pytest.mark.parametrize(
    "exception_class",
    [
        ValueError,
        TypeError,
        OverflowError,
    ],
)
def test_sdk_initialization_failure(
    config,
    exception_class,
):

    with patch(
        "frameo.integrations.gemini.client.genai.Client",
        side_effect=exception_class("Sensitive SDK error."),
    ):

        with pytest.raises(
            GeminiConfigurationError
        ) as error:

            GeminiClient(config=config)

    assert "Sensitive SDK error." not in str(error.value)


# ============================================================
# 05. CLIENT LIFECYCLE TESTS
# ============================================================

def test_context_manager_returns_client(
    config,
    sdk_client,
):

    client = GeminiClient(
        config=config,
        sdk_client=sdk_client,
    )

    with client as instance:

        assert instance is client
        assert not instance.is_closed

    assert client.is_closed


def test_close_client(client):

    client.close()

    assert client.is_closed


def test_repeated_close(client):

    client.close()
    client.close()

    assert client.is_closed


def test_injected_sdk_is_not_closed(
    client,
    sdk_client,
):

    client.close()

    sdk_client.close.assert_not_called()


def test_owned_sdk_is_closed_once(
    config,
    sdk_client,
):

    with patch(
        "frameo.integrations.gemini.client.genai.Client",
        return_value=sdk_client,
    ):

        client = GeminiClient(config=config)

        client.close()
        client.close()

    sdk_client.close.assert_called_once_with()


def test_context_closes_after_exception(
    config,
    sdk_client,
):

    client = GeminiClient(
        config=config,
        sdk_client=sdk_client,
    )

    with pytest.raises(RuntimeError):

        with client:

            raise RuntimeError(
                "Synthetic failure."
            )

    assert client.is_closed


@pytest.mark.parametrize(
    "method",
    [
        "generate_text",
        "generate_json",
    ],
)
def test_closed_client_rejects_generation(
    client,
    sdk_client,
    method,
):

    client.close()

    with pytest.raises(GeminiConnectionError):

        getattr(client, method)(TEST_PROMPT)

    sdk_client.models.generate_content.assert_not_called()


def test_closed_client_rejects_context_entry(
    client,
):

    client.close()

    with pytest.raises(GeminiConnectionError):

        with client:
            pass


# ============================================================
# 06. PROMPT VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "prompt",
    [
        None,
        "",
        " ",
        "   ",
        "\n",
        "\t",
        0,
        123,
        True,
        False,
        [],
        {},
        b"prompt",
    ],
)
@pytest.mark.parametrize(
    "method",
    [
        "generate_text",
        "generate_json",
    ],
)
def test_invalid_prompt(
    client,
    sdk_client,
    prompt,
    method,
):

    with pytest.raises(ValueError):

        getattr(client, method)(prompt)

    sdk_client.models.generate_content.assert_not_called()

    assert client.get_usage_stats()["request_count"] == 0


def test_prompt_whitespace_is_stripped(
    client,
    sdk_client,
):

    client.generate_text(
        "  Synthetic prompt.  "
    )

    arguments = (
        sdk_client.models.generate_content.call_args.kwargs
    )

    assert arguments["contents"] == "Synthetic prompt."


# ============================================================
# 07. SYSTEM INSTRUCTION TESTS
# ============================================================

@pytest.mark.parametrize(
    "system_instruction",
    [
        "",
        " ",
        "\n",
        "\t",
        123,
        True,
        [],
        {},
        b"instruction",
    ],
)
def test_invalid_system_instruction(
    client,
    sdk_client,
    system_instruction,
):

    with pytest.raises(ValueError):

        client.generate_text(
            TEST_PROMPT,
            system_instruction=system_instruction,
        )

    sdk_client.models.generate_content.assert_not_called()


def test_system_instruction_is_preserved(
    client,
    sdk_client,
):

    client.generate_text(
        TEST_PROMPT,
        system_instruction=TEST_SYSTEM_INSTRUCTION,
    )

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert (
        generation_config.system_instruction
        == TEST_SYSTEM_INSTRUCTION
    )


def test_system_instruction_is_stripped(
    client,
    sdk_client,
):

    client.generate_text(
        TEST_PROMPT,
        system_instruction="  Test instruction.  ",
    )

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert (
        generation_config.system_instruction
        == "Test instruction."
    )


def test_system_instruction_is_optional(
    client,
    sdk_client,
):

    client.generate_text(TEST_PROMPT)

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert generation_config.system_instruction is None


# ============================================================
# 08. TEMPERATURE VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "temperature",
    [
        -1,
        -0.1,
        2.1,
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
def test_invalid_temperature(
    client,
    sdk_client,
    temperature,
):

    with pytest.raises(ValueError):

        client.generate_text(
            TEST_PROMPT,
            temperature=temperature,
        )

    sdk_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "temperature",
    [
        0,
        0.0,
        0.1,
        0.3,
        0.7,
        1.0,
        1.5,
        2.0,
    ],
)
def test_valid_temperature(
    client,
    sdk_client,
    temperature,
):

    client.generate_text(
        TEST_PROMPT,
        temperature=temperature,
    )

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert generation_config.temperature == temperature


def test_default_temperature(
    client,
    sdk_client,
    config,
):

    client.generate_text(TEST_PROMPT)

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert generation_config.temperature == config.temperature


# ============================================================
# 09. TOKEN BUDGET VALIDATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "max_output_tokens",
    [
        0,
        -1,
        -100,
        1.5,
        256.0,
        True,
        False,
        "256",
        [],
        {},
        float("nan"),
        float("inf"),
        1025,
        1000000,
    ],
)
def test_invalid_output_token_budget(
    client,
    sdk_client,
    max_output_tokens,
):

    with pytest.raises(ValueError):

        client.generate_text(
            TEST_PROMPT,
            max_output_tokens=max_output_tokens,
        )

    sdk_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "max_output_tokens",
    [
        1,
        64,
        128,
        256,
        512,
        1024,
    ],
)
def test_valid_output_token_budget(
    client,
    sdk_client,
    max_output_tokens,
):

    client.generate_text(
        TEST_PROMPT,
        max_output_tokens=max_output_tokens,
    )

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert (
        generation_config.max_output_tokens
        == max_output_tokens
    )


def test_default_output_token_budget(
    client,
    sdk_client,
    config,
):

    client.generate_text(TEST_PROMPT)

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert (
        generation_config.max_output_tokens
        == config.max_output_tokens
    )


def test_custom_configuration_token_limit(
    sdk_client,
):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_output_tokens=128,
    )

    with GeminiClient(
        config=config,
        sdk_client=sdk_client,
    ) as client:

        with pytest.raises(ValueError):

            client.generate_text(
                TEST_PROMPT,
                max_output_tokens=129,
            )

    sdk_client.models.generate_content.assert_not_called()


# ============================================================
# 10. TEXT GENERATION TESTS
# ============================================================

def test_generate_text(client):

    result = client.generate_text(
        TEST_PROMPT
    )

    assert result == TEST_RESPONSE
    assert isinstance(result, str)


def test_text_generation_parameters(
    client,
    sdk_client,
    config,
):

    client.generate_text(
        TEST_PROMPT,
        system_instruction=TEST_SYSTEM_INSTRUCTION,
        temperature=0.5,
        max_output_tokens=256,
    )

    arguments = (
        sdk_client.models.generate_content.call_args.kwargs
    )

    generation_config = arguments["config"]

    assert arguments["model"] == config.model
    assert arguments["contents"] == TEST_PROMPT

    assert isinstance(
        generation_config,
        types.GenerateContentConfig,
    )

    assert generation_config.temperature == 0.5
    assert generation_config.max_output_tokens == 256
    assert generation_config.candidate_count == 1
    assert generation_config.response_mime_type == "text/plain"


def test_text_response_is_stripped(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(text="  Generated text.  ")
    )

    assert (
        client.generate_text(TEST_PROMPT)
        == "Generated text."
    )


def test_text_generation_updates_statistics(client):

    client.generate_text(TEST_PROMPT)

    assert client.get_usage_stats() == {
        "request_count": 1,
        "successful_requests": 1,
        "failed_requests": 0,
        "input_tokens": 10,
        "output_tokens": 5,
        "total_tokens": 15,
    }


def test_text_generation_does_not_retry(
    client,
    sdk_client,
    mock_sleep,
):

    client.generate_text(TEST_PROMPT)

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()


# ============================================================
# 11. JSON GENERATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "text,expected",
    [
        ('{"genre":"Drama"}', {"genre": "Drama"}),
        ('{"rating":4.5}', {"rating": 4.5}),
        ('{"year":2000}', {"year": 2000}),
        ('{"value":null}', {"value": None}),
        ('{"enabled":true}', {"enabled": True}),
        ('{"enabled":false}', {"enabled": False}),
        ('["Drama","Comedy"]', ["Drama", "Comedy"]),
        ('[1,2,3]', [1, 2, 3]),
        ('{}', {}),
        ('[]', []),
        (
            '{"genres":["Sci-Fi","Adventure"]}',
            {"genres": ["Sci-Fi", "Adventure"]},
        ),
        (
            '{"movie":{"title":"Toy Story","year":1995}}',
            {
                "movie": {
                    "title": "Toy Story",
                    "year": 1995,
                }
            },
        ),
        ('  {"valid":true}  ', {"valid": True}),
    ],
)
def test_valid_json_generation(
    client,
    sdk_client,
    text,
    expected,
):

    sdk_client.models.generate_content.return_value = (
        build_response(text=text)
    )

    assert (
        client.generate_json(TEST_PROMPT)
        == expected
    )


def test_json_response_mime_type(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(text='{"valid":true}')
    )

    client.generate_json(TEST_PROMPT)

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert (
        generation_config.response_mime_type
        == "application/json"
    )


def test_json_generation_schema(
    client,
    sdk_client,
):

    schema = {
        "type": "OBJECT",
        "properties": {
            "genre": {
                "type": "STRING",
            }
        },
        "required": ["genre"],
    }

    sdk_client.models.generate_content.return_value = (
        build_response(text='{"genre":"Drama"}')
    )

    result = client.generate_json(
        TEST_PROMPT,
        response_schema=schema,
    )

    generation_config = (
        sdk_client.models.generate_content
        .call_args.kwargs["config"]
    )

    assert result == {"genre": "Drama"}
    assert generation_config.response_schema is not None


@pytest.mark.parametrize(
    "text",
    [
        '{"genre":',
        '{"genre":"Drama",}',
        '{"genre":"Drama"} trailing',
        'not-json',
        '42',
        '4.5',
        'true',
        'false',
        'null',
        '"text"',
        '{"value":NaN}',
        '{"value":Infinity}',
        '{"value":-Infinity}',
        '{"value":1e999}',
        '{"value":-1e999}',
        '{"genre":"Drama","genre":"Comedy"}',
        '{"nested":{"key":1,"key":2}}',
        '[{"key":1,"key":2}]',
        '```json\n{"genre":"Drama"}\n```',
    ],
)
def test_invalid_json_generation(
    client,
    sdk_client,
    mock_sleep,
    text,
):

    sdk_client.models.generate_content.return_value = (
        build_response(text=text)
    )

    with pytest.raises(
        GeminiStructuredResponseError
    ):

        client.generate_json(TEST_PROMPT)

    assert client.get_usage_stats()["request_count"] == 1

    mock_sleep.assert_not_called()


def test_invalid_json_preserves_token_usage(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(text="invalid-json")
    )

    with pytest.raises(
        GeminiStructuredResponseError
    ):

        client.generate_json(TEST_PROMPT)

    assert client.get_last_usage() == {
        "input_tokens": 10,
        "output_tokens": 5,
        "total_tokens": 15,
    }


def test_invalid_json_request_statistics(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(text="invalid-json")
    )

    with pytest.raises(
        GeminiStructuredResponseError
    ):

        client.generate_json(TEST_PROMPT)

    stats = client.get_usage_stats()

    # Generation succeeded, but local JSON parsing failed.
    assert stats["request_count"] == 1
    assert stats["successful_requests"] == 1
    assert stats["failed_requests"] == 0


# ============================================================
# 12. HTTP ERROR CLASSIFICATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "status_code,expected_exception",
    [
        (400, GeminiInvalidRequestError),
        (401, GeminiAuthenticationError),
        (403, GeminiAuthenticationError),
        (404, GeminiModelNotFoundError),
        (408, GeminiTimeoutError),
        (409, GeminiAPIError),
        (418, GeminiAPIError),
        (422, GeminiInvalidRequestError),
        (429, GeminiRateLimitError),
        (500, GeminiServerError),
        (501, GeminiServerError),
        (502, GeminiServerError),
        (503, GeminiServerError),
        (504, GeminiServerError),
        (599, GeminiServerError),
    ],
)
def test_http_error_classification(
    sdk_client,
    status_code,
    expected_exception,
):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_retries=0,
    )

    sdk_client.models.generate_content.side_effect = (
        build_api_error(status_code)
    )

    with GeminiClient(
        config=config,
        sdk_client=sdk_client,
    ) as client:

        with pytest.raises(
            expected_exception
        ) as error:

            client.generate_text(TEST_PROMPT)

        assert type(error.value) is expected_exception

        if status_code != 408:
            assert error.value.status_code == status_code

        assert (
            "Synthetic provider error."
            not in str(error.value)
        )

        assert TEST_API_KEY not in str(error.value)

        stats = client.get_usage_stats()

        assert stats["request_count"] == 1
        assert stats["failed_requests"] == 1
        assert stats["successful_requests"] == 0


# ============================================================
# 13. NONRETRYABLE API ERRORS
# ============================================================

@pytest.mark.parametrize(
    "status_code",
    [
        400,
        401,
        403,
        404,
        409,
        418,
        422,
        501,
        505,
        599,
    ],
)
def test_nonretryable_api_errors(
    client,
    sdk_client,
    mock_sleep,
    status_code,
):

    sdk_client.models.generate_content.side_effect = (
        build_api_error(status_code)
    )

    with pytest.raises(GeminiError):

        client.generate_text(TEST_PROMPT)

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()


# ============================================================
# 14. RETRYABLE API ERRORS
# ============================================================

@pytest.mark.parametrize(
    "status_code",
    [
        408,
        429,
        500,
        502,
        503,
        504,
    ],
)
def test_retryable_api_errors(
    client,
    sdk_client,
    mock_sleep,
    status_code,
):

    sdk_client.models.generate_content.side_effect = (
        build_api_error(status_code)
    )

    with pytest.raises(GeminiError):

        client.generate_text(TEST_PROMPT)

    assert (
        sdk_client.models.generate_content.call_count
        == 3
    )

    assert mock_sleep.call_args_list == [
        call(2.0),
        call(4.0),
    ]

    stats = client.get_usage_stats()

    assert stats["request_count"] == 3
    assert stats["failed_requests"] == 3
    assert stats["successful_requests"] == 0


# ============================================================
# 15. CONNECTION AND TIMEOUT TESTS
# ============================================================

@pytest.mark.parametrize(
    "source_exception,expected_exception",
    [
        (httpx.ConnectError, GeminiConnectionError),
        (httpx.ReadError, GeminiConnectionError),
        (httpx.WriteError, GeminiConnectionError),
        (httpx.ReadTimeout, GeminiTimeoutError),
        (httpx.ConnectTimeout, GeminiTimeoutError),
        (httpx.WriteTimeout, GeminiTimeoutError),
        (httpx.PoolTimeout, GeminiTimeoutError),
        (httpx2.ConnectError, GeminiConnectionError),
        (httpx2.ReadError, GeminiConnectionError),
        (httpx2.WriteError, GeminiConnectionError),
        (httpx2.ReadTimeout, GeminiTimeoutError),
        (httpx2.ConnectTimeout, GeminiTimeoutError),
        (httpx2.WriteTimeout, GeminiTimeoutError),
        (httpx2.PoolTimeout, GeminiTimeoutError),
        (ConnectionError, GeminiConnectionError),
        (TimeoutError, GeminiTimeoutError),
    ],
)
def test_connection_error_classification(
    client,
    sdk_client,
    mock_sleep,
    source_exception,
    expected_exception,
):

    sdk_client.models.generate_content.side_effect = (
        source_exception("Sensitive transport error.")
    )

    with pytest.raises(
        expected_exception
    ) as error:

        client.generate_text(TEST_PROMPT)

    assert type(error.value) is expected_exception

    assert (
        "Sensitive transport error."
        not in str(error.value)
    )

    assert TEST_API_KEY not in str(error.value)

    assert (
        sdk_client.models.generate_content.call_count
        == 3
    )

    assert mock_sleep.call_args_list == [
        call(2.0),
        call(4.0),
    ]


# ============================================================
# 16. DAILY QUOTA TESTS
# ============================================================

@pytest.mark.parametrize(
    "quota_id",
    [
        "GenerateRequestsPerDayPerProject",
        "GenerateTokensPerDayPerProject",
        "generate_requests_per_day",
        "daily_request_quota",
        "requests per day",
    ],
)
def test_daily_quota_is_not_retried(
    client,
    sdk_client,
    mock_sleep,
    quota_id,
):

    sdk_client.models.generate_content.side_effect = (
        build_quota_error(
            quota_id=quota_id,
            retry_after="120s",
        )
    )

    with pytest.raises(
        GeminiQuotaExceededError
    ) as error:

        client.generate_text(TEST_PROMPT)

    assert error.value.status_code == 429
    assert error.value.retry_after == 120.0

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()


# ============================================================
# 17. RATE LIMIT RETRY TESTS
# ============================================================

@pytest.mark.parametrize(
    "retry_after,expected_waits",
    [
        ("0s", [call(2.0), call(4.0)]),
        ("1s", [call(2.0), call(4.0)]),
        ("2s", [call(2.0), call(4.0)]),
        ("3s", [call(3.0), call(4.0)]),
        ("5s", [call(5.0), call(5.0)]),
        ("10s", [call(10.0), call(10.0)]),
        ("60s", [call(60.0), call(60.0)]),
        (None, [call(2.0), call(4.0)]),
    ],
)
def test_rate_limit_retry_delays(
    client,
    sdk_client,
    mock_sleep,
    retry_after,
    expected_waits,
):

    sdk_client.models.generate_content.side_effect = (
        build_quota_error(
            quota_id="GenerateRequestsPerMinutePerProject",
            retry_after=retry_after,
        )
    )

    with pytest.raises(GeminiRateLimitError):

        client.generate_text(TEST_PROMPT)

    assert (
        mock_sleep.call_args_list
        == expected_waits
    )


@pytest.mark.parametrize(
    "retry_after",
    [
        "60.1s",
        "90s",
        "120s",
        "3600s",
    ],
)
def test_excessive_retry_delay_stops_retrying(
    client,
    sdk_client,
    mock_sleep,
    retry_after,
):

    sdk_client.models.generate_content.side_effect = (
        build_quota_error(
            quota_id="GenerateRequestsPerMinutePerProject",
            retry_after=retry_after,
        )
    )

    with pytest.raises(GeminiRateLimitError):

        client.generate_text(TEST_PROMPT)

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()


# ============================================================
# 18. RETRY-AFTER PARSING TESTS
# ============================================================

@pytest.mark.parametrize(
    "value,expected",
    [
        ("0", 0.0),
        ("1", 1.0),
        ("2.5", 2.5),
        ("60", 60.0),
        (0, 0.0),
        (5, 5.0),
        (5.5, 5.5),
    ],
)
def test_valid_retry_after_values(
    client,
    value,
    expected,
):

    assert (
        client._parse_retry_after(value)
        == expected
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "invalid",
        "5s",
        "-1",
        "-0.5",
        "NaN",
        "Infinity",
        "-Infinity",
        float("nan"),
        float("inf"),
        -1,
        True,
        False,
        [],
        {},
    ],
)
def test_invalid_retry_after_values(
    client,
    value,
):

    assert client._parse_retry_after(value) is None


def test_retry_after_http_header(client):

    error = build_api_error(
        429,
        response=SimpleNamespace(
            headers={"Retry-After": "7.5"},
        ),
    )

    assert client._extract_retry_after(error) == 7.5


def test_retry_after_header_has_priority(client):

    error = build_api_error(
        429,
        details=[
            {
                "retryDelay": "20s",
            }
        ],
        response=SimpleNamespace(
            headers={"Retry-After": "5"},
        ),
    )

    assert client._extract_retry_after(error) == 5.0


def test_retry_after_falls_back_to_details(client):

    error = build_api_error(
        429,
        details=[
            {
                "retryDelay": "10s",
            }
        ],
        response=SimpleNamespace(
            headers={"Retry-After": "invalid"},
        ),
    )

    assert client._extract_retry_after(error) == 10.0


# ============================================================
# 19. RETRY CONFIGURATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "max_retries",
    [
        0,
        1,
        2,
        3,
        5,
    ],
)
def test_configured_retry_limit(
    sdk_client,
    max_retries,
):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_retries=max_retries,
        retry_delay=0,
    )

    sdk_client.models.generate_content.side_effect = (
        build_api_error(503)
    )

    with GeminiClient(
        config=config,
        sdk_client=sdk_client,
    ) as client:

        with pytest.raises(GeminiServerError):

            client.generate_text(TEST_PROMPT)

        assert (
            client.get_usage_stats()["request_count"]
            == max_retries + 1
        )


def test_zero_retry_delay(
    sdk_client,
    mock_sleep,
):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_retries=2,
        retry_delay=0,
    )

    sdk_client.models.generate_content.side_effect = (
        build_api_error(503)
    )

    with GeminiClient(
        config=config,
        sdk_client=sdk_client,
    ) as client:

        with pytest.raises(GeminiServerError):

            client.generate_text(TEST_PROMPT)

    mock_sleep.assert_not_called()


def test_exponential_retry_delay_cap(
    sdk_client,
    mock_sleep,
):

    config = GeminiConfig(
        api_key=TEST_API_KEY,
        max_retries=3,
        retry_delay=30,
    )

    sdk_client.models.generate_content.side_effect = (
        build_api_error(503)
    )

    with GeminiClient(
        config=config,
        sdk_client=sdk_client,
    ) as client:

        with pytest.raises(GeminiServerError):

            client.generate_text(TEST_PROMPT)

    assert mock_sleep.call_args_list == [
        call(30.0),
        call(MAX_RETRY_DELAY),
        call(MAX_RETRY_DELAY),
    ]


# ============================================================
# 20. RETRY RECOVERY TESTS
# ============================================================

@pytest.mark.parametrize(
    "status_code",
    [
        408,
        429,
        500,
        502,
        503,
        504,
    ],
)
def test_recovery_after_api_error(
    client,
    sdk_client,
    mock_sleep,
    status_code,
):

    sdk_client.models.generate_content.side_effect = [
        build_api_error(status_code),
        build_response(),
    ]

    assert (
        client.generate_text(TEST_PROMPT)
        == TEST_RESPONSE
    )

    stats = client.get_usage_stats()

    assert stats["request_count"] == 2
    assert stats["successful_requests"] == 1
    assert stats["failed_requests"] == 1
    assert stats["total_tokens"] == 15

    mock_sleep.assert_called_once_with(2.0)


@pytest.mark.parametrize(
    "exception_class",
    [
        httpx.ConnectError,
        httpx2.ConnectError,
        httpx.ReadTimeout,
        httpx2.ReadTimeout,
        ConnectionError,
        TimeoutError,
    ],
)
def test_recovery_after_connection_error(
    client,
    sdk_client,
    mock_sleep,
    exception_class,
):

    sdk_client.models.generate_content.side_effect = [
        exception_class("Synthetic connection failure."),
        build_response(),
    ]

    assert (
        client.generate_text(TEST_PROMPT)
        == TEST_RESPONSE
    )

    assert client.get_usage_stats()["request_count"] == 2

    mock_sleep.assert_called_once_with(2.0)


def test_recovery_after_multiple_errors(
    client,
    sdk_client,
    mock_sleep,
):

    sdk_client.models.generate_content.side_effect = [
        build_api_error(503),
        httpx2.ReadTimeout("Synthetic timeout."),
        build_response(),
    ]

    assert (
        client.generate_text(TEST_PROMPT)
        == TEST_RESPONSE
    )

    stats = client.get_usage_stats()

    assert stats["request_count"] == 3
    assert stats["failed_requests"] == 2
    assert stats["successful_requests"] == 1

    assert mock_sleep.call_args_list == [
        call(2.0),
        call(4.0),
    ]


def test_recovery_respects_provider_retry_delay(
    client,
    sdk_client,
    mock_sleep,
):

    sdk_client.models.generate_content.side_effect = [
        build_quota_error(
            quota_id="GenerateRequestsPerMinutePerProject",
            retry_after="8s",
        ),
        build_response(),
    ]

    assert (
        client.generate_text(TEST_PROMPT)
        == TEST_RESPONSE
    )

    mock_sleep.assert_called_once_with(8.0)


# ============================================================
# 21. EMPTY RESPONSE TESTS
# ============================================================

@pytest.mark.parametrize(
    "response",
    [
        None,
        build_response(include_candidates=False),
        build_response(text=None),
        build_response(text=""),
        build_response(text=" "),
        build_response(text="\n"),
        build_response(text=123),
        build_response(text=[]),
        build_response(text={}),
    ],
)
def test_empty_or_unusable_response(
    client,
    sdk_client,
    mock_sleep,
    response,
):

    sdk_client.models.generate_content.return_value = (
        response
    )

    with pytest.raises(GeminiEmptyResponseError):

        client.generate_text(TEST_PROMPT)

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()


# ============================================================
# 22. BLOCKED RESPONSE TESTS
# ============================================================

@pytest.mark.parametrize(
    "reason",
    [
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "MODEL_ARMOR",
    ],
)
def test_blocked_generation(
    client,
    sdk_client,
    mock_sleep,
    reason,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            finish_reason=reason,
        )
    )

    with pytest.raises(
        GeminiContentBlockedError
    ) as error:

        client.generate_text(TEST_PROMPT)

    assert error.value.reason == reason

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()


@pytest.mark.parametrize(
    "reason",
    [
        "SAFETY",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "OTHER",
    ],
)
def test_blocked_prompt(
    client,
    sdk_client,
    reason,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            block_reason=reason,
        )
    )

    with pytest.raises(
        GeminiContentBlockedError
    ) as error:

        client.generate_text(TEST_PROMPT)

    assert error.value.reason == reason


@pytest.mark.parametrize(
    "reason",
    [
        None,
        "",
        "UNSPECIFIED",
        "BLOCK_REASON_UNSPECIFIED",
    ],
)
def test_unblocked_prompt(
    client,
    sdk_client,
    reason,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            block_reason=reason,
        )
    )

    assert (
        client.generate_text(TEST_PROMPT)
        == TEST_RESPONSE
    )


# ============================================================
# 23. FINISH REASON TESTS
# ============================================================

def test_truncated_response(
    client,
    sdk_client,
    mock_sleep,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            finish_reason="MAX_TOKENS",
        )
    )

    with pytest.raises(
        GeminiTruncatedResponseError
    ):

        client.generate_text(TEST_PROMPT)

    mock_sleep.assert_not_called()


@pytest.mark.parametrize(
    "reason",
    [
        None,
        "",
        "OTHER",
        "FINISH_REASON_UNSPECIFIED",
        "MALFORMED_FUNCTION_CALL",
        "UNEXPECTED_TOOL_CALL",
        123,
    ],
)
def test_unexpected_finish_reason(
    client,
    sdk_client,
    reason,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            finish_reason=reason,
        )
    )

    with pytest.raises(GeminiResponseError) as error:

        client.generate_text(TEST_PROMPT)

    assert type(error.value) is GeminiResponseError


@pytest.mark.parametrize(
    "reason",
    [
        "STOP",
        "stop",
        " Stop ",
        types.FinishReason.STOP,
    ],
)
def test_successful_finish_reason(
    client,
    sdk_client,
    reason,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            finish_reason=reason,
        )
    )

    assert (
        client.generate_text(TEST_PROMPT)
        == TEST_RESPONSE
    )


# ============================================================
# 24. TOKEN USAGE TESTS
# ============================================================

def test_last_usage_after_success(client):

    client.generate_text(TEST_PROMPT)

    assert client.get_last_usage() == {
        "input_tokens": 10,
        "output_tokens": 5,
        "total_tokens": 15,
    }


def test_cumulative_token_usage(client):

    client.generate_text(TEST_PROMPT)
    client.generate_text(TEST_PROMPT)
    client.generate_text(TEST_PROMPT)

    assert client.get_usage_stats() == {
        "request_count": 3,
        "successful_requests": 3,
        "failed_requests": 0,
        "input_tokens": 30,
        "output_tokens": 15,
        "total_tokens": 45,
    }


def test_missing_usage_metadata(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            include_usage=False,
        )
    )

    client.generate_text(TEST_PROMPT)

    assert client.get_last_usage() is None
    assert client.get_usage_stats()["total_tokens"] == 0


@pytest.mark.parametrize(
    "value",
    [
        None,
        -1,
        -100,
        1.5,
        "10",
        True,
        False,
        float("nan"),
        float("inf"),
        [],
        {},
    ],
)
def test_invalid_token_counts(
    client,
    sdk_client,
    value,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            input_tokens=value,
            output_tokens=value,
            total_tokens=value,
        )
    )

    client.generate_text(TEST_PROMPT)

    assert client.get_last_usage() == {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }


@pytest.mark.parametrize(
    "total_tokens",
    [
        None,
        0,
        -1,
        "invalid",
    ],
)
def test_missing_total_token_count(
    client,
    sdk_client,
    total_tokens,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            input_tokens=12,
            output_tokens=8,
            total_tokens=total_tokens,
        )
    )

    client.generate_text(TEST_PROMPT)

    assert (
        client.get_last_usage()["total_tokens"]
        == 20
    )


def test_provider_reported_total_tokens(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            input_tokens=10,
            output_tokens=5,
            total_tokens=25,
        )
    )

    client.generate_text(TEST_PROMPT)

    assert (
        client.get_last_usage()["total_tokens"]
        == 25
    )


def test_blocked_response_preserves_usage(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.return_value = (
        build_response(
            finish_reason="SAFETY",
        )
    )

    with pytest.raises(GeminiContentBlockedError):

        client.generate_text(TEST_PROMPT)

    assert client.get_usage_stats()["total_tokens"] == 15

    assert client.get_usage_stats()["failed_requests"] == 1


def test_last_usage_returns_independent_copy(client):

    client.generate_text(TEST_PROMPT)

    usage = client.get_last_usage()

    usage["total_tokens"] = 999

    assert client.get_last_usage()["total_tokens"] == 15


def test_usage_statistics_returns_independent_copy(client):

    stats = client.get_usage_stats()

    stats["request_count"] = 999

    assert client.get_usage_stats()["request_count"] == 0


def test_failed_request_resets_last_usage(
    client,
    sdk_client,
):

    client.generate_text(TEST_PROMPT)

    assert client.get_last_usage() is not None

    sdk_client.models.generate_content.side_effect = (
        build_api_error(401)
    )

    with pytest.raises(GeminiAuthenticationError):

        client.generate_text(TEST_PROMPT)

    assert client.get_last_usage() is None

    assert client.get_usage_stats()["total_tokens"] == 15


# ============================================================
# 25. CLIENT INSTANCE ISOLATION TESTS
# ============================================================

def test_client_statistics_are_independent(config):

    first_sdk = Mock()

    second_sdk = Mock()

    first_sdk.models.generate_content.return_value = (
        build_response()
    )

    with GeminiClient(
        config=config,
        sdk_client=first_sdk,
    ) as first:

        with GeminiClient(
            config=config,
            sdk_client=second_sdk,
        ) as second:

            first.generate_text(TEST_PROMPT)

            assert first.get_usage_stats()["request_count"] == 1

            assert second.get_usage_stats()["request_count"] == 0


def test_client_lifecycle_is_independent(
    config,
    sdk_client,
):

    first = GeminiClient(
        config=config,
        sdk_client=sdk_client,
    )

    second = GeminiClient(
        config=config,
        sdk_client=sdk_client,
    )

    first.close()

    assert first.is_closed
    assert not second.is_closed

    second.close()


# ============================================================
# 26. UNEXPECTED ERROR TESTS
# ============================================================

def test_unexpected_error_is_not_retried(
    client,
    sdk_client,
    mock_sleep,
):

    sdk_client.models.generate_content.side_effect = (
        RuntimeError("Unexpected synthetic failure.")
    )

    with pytest.raises(RuntimeError):

        client.generate_text(TEST_PROMPT)

    sdk_client.models.generate_content.assert_called_once()

    mock_sleep.assert_not_called()

    stats = client.get_usage_stats()

    assert stats["request_count"] == 1
    assert stats["failed_requests"] == 1
    assert stats["successful_requests"] == 0


def test_generation_config_creation_failure(
    client,
    sdk_client,
):

    with patch(
        "frameo.integrations.gemini.client.types.GenerateContentConfig",
        side_effect=ValueError("Sensitive configuration error."),
    ):

        with pytest.raises(
            GeminiConfigurationError
        ) as error:

            client.generate_text(TEST_PROMPT)

    assert (
        "Sensitive configuration error."
        not in str(error.value)
    )

    sdk_client.models.generate_content.assert_not_called()


# ============================================================
# 27. SECURITY TESTS
# ============================================================

def test_api_error_does_not_expose_credentials(
    client,
    sdk_client,
):

    sdk_client.models.generate_content.side_effect = (
        errors.ClientError(
            401,
            {
                "error": {
                    "code": 401,
                    "message": f"Invalid key: {TEST_API_KEY}",
                }
            },
        )
    )

    with pytest.raises(
        GeminiAuthenticationError
    ) as error:

        client.generate_text(TEST_PROMPT)

    assert TEST_API_KEY not in str(error.value)
    assert TEST_API_KEY not in repr(error.value)


def test_response_error_does_not_expose_generated_text(
    client,
    sdk_client,
):

    sensitive_text = (
        "Synthetic sensitive generated content."
    )

    sdk_client.models.generate_content.return_value = (
        build_response(text=sensitive_text)
    )

    with pytest.raises(
        GeminiStructuredResponseError
    ) as error:

        client.generate_json(TEST_PROMPT)

    assert sensitive_text not in str(error.value)


def test_invalid_input_does_not_consume_requests(
    client,
    sdk_client,
):

    with pytest.raises(ValueError):

        client.generate_text("")

    assert client.get_usage_stats() == {
        "request_count": 0,
        "successful_requests": 0,
        "failed_requests": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }

    sdk_client.models.generate_content.assert_not_called()
