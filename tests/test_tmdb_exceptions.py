# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for the TMDB integration exception hierarchy."""

import pytest

from frameo.integrations.tmdb.exceptions import (
    TMDBError,
    TMDBConfigurationError,
    TMDBConnectionError,
    TMDBTimeoutError,
    TMDBAPIError,
    TMDBAuthenticationError,
    TMDBNotFoundError,
    TMDBRateLimitError,
    TMDBServerError,
    TMDBResponseError,
)


ALL_ERRORS = (
    TMDBError,
    TMDBConfigurationError,
    TMDBConnectionError,
    TMDBTimeoutError,
    TMDBAPIError,
    TMDBAuthenticationError,
    TMDBNotFoundError,
    TMDBRateLimitError,
    TMDBServerError,
    TMDBResponseError,
)

API_ERRORS = (
    TMDBAPIError,
    TMDBAuthenticationError,
    TMDBNotFoundError,
    TMDBRateLimitError,
    TMDBServerError,
)

NON_API_ERRORS = (
    TMDBConfigurationError,
    TMDBConnectionError,
    TMDBTimeoutError,
    TMDBResponseError,
)


@pytest.mark.parametrize("error_type", ALL_ERRORS)
def test_inherits_base_exception(error_type):
    assert issubclass(error_type, TMDBError)
    assert issubclass(error_type, Exception)


@pytest.mark.parametrize("error_type", ALL_ERRORS)
@pytest.mark.parametrize("message", ["Request failed.", "", "Invalid response: café"])
def test_preserves_exception_message(error_type, message):
    error = error_type(message)
    assert str(error) == message
    assert error.args == (message,)


@pytest.mark.parametrize("error_type", ALL_ERRORS)
def test_caught_by_base_exception(error_type):
    error = error_type("Simulated failure.")
    with pytest.raises(TMDBError) as captured:
        raise error
    assert captured.value is error
    assert type(captured.value) is error_type


@pytest.mark.parametrize("error_type", API_ERRORS)
def test_api_error_inheritance(error_type):
    assert issubclass(error_type, TMDBAPIError)


@pytest.mark.parametrize("error_type", NON_API_ERRORS)
def test_non_api_error_inheritance(error_type):
    assert not issubclass(error_type, TMDBAPIError)
    assert not hasattr(error_type("Failure."), "status_code")


def test_timeout_inherits_connection_error():
    assert issubclass(TMDBTimeoutError, TMDBConnectionError)
    assert not issubclass(TMDBConnectionError, TMDBTimeoutError)


def test_timeout_caught_as_connection_error():
    with pytest.raises(TMDBConnectionError) as captured:
        raise TMDBTimeoutError("Timed out.")
    assert type(captured.value) is TMDBTimeoutError


@pytest.mark.parametrize("error_type,status", [
    (TMDBAPIError, 400),
    (TMDBAuthenticationError, 401),
    (TMDBAuthenticationError, 403),
    (TMDBNotFoundError, 404),
    (TMDBRateLimitError, 429),
    (TMDBServerError, 500),
    (TMDBServerError, 502),
    (TMDBServerError, 503),
    (TMDBServerError, 504),
])
def test_explicit_http_status(error_type, status):
    error = error_type("HTTP failure.", status_code=status)
    assert error.status_code == status
    assert str(error) == "HTTP failure."


@pytest.mark.parametrize("error_type", [
    TMDBAPIError,
    TMDBAuthenticationError,
    TMDBNotFoundError,
    TMDBServerError,
])
def test_default_http_status_is_none(error_type):
    assert error_type("Failure.").status_code is None


@pytest.mark.parametrize("error_type", API_ERRORS)
def test_caught_by_api_exception(error_type):
    with pytest.raises(TMDBAPIError) as captured:
        raise error_type("API failure.")
    assert type(captured.value) is error_type


def test_rate_limit_defaults():
    error = TMDBRateLimitError("Rate limited.")
    assert error.status_code == 429
    assert error.retry_after is None


@pytest.mark.parametrize("delay", [None, 0.0, 0.5, 1.0, 5.0, 60.0, 120.0])
def test_rate_limit_preserves_retry_after(delay):
    error = TMDBRateLimitError("Rate limited.", retry_after=delay)
    assert error.retry_after == delay
    assert error.status_code == 429
    assert error.args == ("Rate limited.",)


def test_rate_limit_explicit_status_and_delay():
    error = TMDBRateLimitError("Rate limited.", status_code=429, retry_after=15.0)
    assert error.status_code == 429
    assert error.retry_after == 15.0


def test_rate_limit_instances_are_independent():
    first = TMDBRateLimitError("First.", retry_after=5.0)
    second = TMDBRateLimitError("Second.", retry_after=10.0)
    assert first.retry_after == 5.0
    assert second.retry_after == 10.0
    assert str(first) == "First."
    assert str(second) == "Second."
