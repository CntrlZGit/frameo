
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Automated tests for the Gemini exception hierarchy."""

import pytest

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

TEST_MESSAGE = "Synthetic Gemini error."

ALL_EXCEPTIONS = [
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
]

API_EXCEPTIONS = [
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiInvalidRequestError,
    GeminiModelNotFoundError,
    GeminiRateLimitError,
    GeminiQuotaExceededError,
    GeminiServerError,
]

RESPONSE_EXCEPTIONS = [
    GeminiResponseError,
    GeminiEmptyResponseError,
    GeminiContentBlockedError,
    GeminiTruncatedResponseError,
    GeminiStructuredResponseError,
]


# ============================================================
# 02. BASE EXCEPTION TESTS
# ============================================================

def test_base_exception_inherits_from_exception():

    assert issubclass(
        GeminiError,
        Exception,
    )


@pytest.mark.parametrize(
    "exception_class",
    ALL_EXCEPTIONS,
)
def test_all_exceptions_inherit_from_base(
    exception_class,
):

    assert issubclass(
        exception_class,
        GeminiError,
    )


# ============================================================
# 03. MESSAGE PRESERVATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "exception_class",
    ALL_EXCEPTIONS,
)
def test_exception_message_preservation(
    exception_class,
):

    error = exception_class(
        TEST_MESSAGE,
    )

    assert str(error) == TEST_MESSAGE


@pytest.mark.parametrize(
    "exception_class",
    ALL_EXCEPTIONS,
)
def test_exception_arguments(
    exception_class,
):

    error = exception_class(
        TEST_MESSAGE,
    )

    assert error.args == (TEST_MESSAGE,)


# ============================================================
# 04. CONFIGURATION ERROR TESTS
# ============================================================

def test_configuration_error_hierarchy():

    assert issubclass(
        GeminiConfigurationError,
        GeminiError,
    )


def test_configuration_error_message():

    error = GeminiConfigurationError(
        "Invalid Gemini configuration."
    )

    assert str(error) == (
        "Invalid Gemini configuration."
    )


# ============================================================
# 05. CONNECTION ERROR TESTS
# ============================================================

def test_connection_error_hierarchy():

    assert issubclass(
        GeminiConnectionError,
        GeminiError,
    )


def test_timeout_error_hierarchy():

    assert issubclass(
        GeminiTimeoutError,
        GeminiConnectionError,
    )


def test_timeout_is_connection_error():

    error = GeminiTimeoutError(
        "Request timed out."
    )

    assert isinstance(
        error,
        GeminiConnectionError,
    )


def test_timeout_is_not_api_error():

    error = GeminiTimeoutError(
        "Request timed out."
    )

    assert not isinstance(
        error,
        GeminiAPIError,
    )


# ============================================================
# 06. API ERROR HIERARCHY TESTS
# ============================================================

@pytest.mark.parametrize(
    "exception_class",
    API_EXCEPTIONS,
)
def test_api_exception_hierarchy(
    exception_class,
):

    assert issubclass(
        exception_class,
        GeminiAPIError,
    )


# ============================================================
# 07. HTTP STATUS CODE TESTS
# ============================================================

@pytest.mark.parametrize(
    "status_code",
    [
        None,
        400,
        401,
        403,
        404,
        408,
        418,
        422,
        429,
        500,
        502,
        503,
        504,
    ],
)
def test_api_error_status_code(
    status_code,
):

    error = GeminiAPIError(
        TEST_MESSAGE,
        status_code=status_code,
    )

    assert error.status_code == status_code


def test_api_error_default_status_code():

    error = GeminiAPIError(
        TEST_MESSAGE,
    )

    assert error.status_code is None


@pytest.mark.parametrize(
    "exception_class,status_code",
    [
        (GeminiAuthenticationError, 401),
        (GeminiAuthenticationError, 403),
        (GeminiInvalidRequestError, 400),
        (GeminiInvalidRequestError, 422),
        (GeminiModelNotFoundError, 404),
        (GeminiRateLimitError, 429),
        (GeminiQuotaExceededError, 429),
        (GeminiServerError, 500),
        (GeminiServerError, 502),
        (GeminiServerError, 503),
        (GeminiServerError, 504),
    ],
)
def test_specialized_api_status_codes(
    exception_class,
    status_code,
):

    error = exception_class(
        TEST_MESSAGE,
        status_code=status_code,
    )

    assert error.status_code == status_code
    assert str(error) == TEST_MESSAGE


# ============================================================
# 08. RATE LIMIT ERROR TESTS
# ============================================================

def test_rate_limit_default_status_code():

    error = GeminiRateLimitError(
        TEST_MESSAGE,
    )

    assert error.status_code == 429


def test_rate_limit_default_retry_after():

    error = GeminiRateLimitError(
        TEST_MESSAGE,
    )

    assert error.retry_after is None


@pytest.mark.parametrize(
    "retry_after",
    [
        None,
        0,
        0.0,
        0.5,
        1.0,
        2.0,
        5.0,
        30.0,
        60.0,
        120.0,
    ],
)
def test_rate_limit_retry_after(
    retry_after,
):

    error = GeminiRateLimitError(
        TEST_MESSAGE,
        retry_after=retry_after,
    )

    assert error.retry_after == retry_after


def test_rate_limit_custom_attributes():

    error = GeminiRateLimitError(
        "Temporary rate limit exceeded.",
        status_code=429,
        retry_after=5.0,
    )

    assert error.status_code == 429
    assert error.retry_after == 5.0

    assert str(error) == (
        "Temporary rate limit exceeded."
    )


# ============================================================
# 09. QUOTA EXCEEDED ERROR TESTS
# ============================================================

def test_quota_error_hierarchy():

    assert issubclass(
        GeminiQuotaExceededError,
        GeminiRateLimitError,
    )


def test_quota_error_is_api_error():

    error = GeminiQuotaExceededError(
        TEST_MESSAGE,
    )

    assert isinstance(
        error,
        GeminiAPIError,
    )


def test_quota_error_default_status_code():

    error = GeminiQuotaExceededError(
        TEST_MESSAGE,
    )

    assert error.status_code == 429


def test_quota_error_default_retry_after():

    error = GeminiQuotaExceededError(
        TEST_MESSAGE,
    )

    assert error.retry_after is None


@pytest.mark.parametrize(
    "retry_after",
    [
        None,
        0.0,
        5.0,
        60.0,
        120.0,
        3600.0,
    ],
)
def test_quota_error_retry_after(
    retry_after,
):

    error = GeminiQuotaExceededError(
        TEST_MESSAGE,
        retry_after=retry_after,
    )

    assert error.retry_after == retry_after


# ============================================================
# 10. RESPONSE ERROR HIERARCHY TESTS
# ============================================================

@pytest.mark.parametrize(
    "exception_class",
    RESPONSE_EXCEPTIONS,
)
def test_response_exception_hierarchy(
    exception_class,
):

    assert issubclass(
        exception_class,
        GeminiResponseError,
    )


@pytest.mark.parametrize(
    "exception_class",
    RESPONSE_EXCEPTIONS,
)
def test_response_errors_are_not_api_errors(
    exception_class,
):

    assert not issubclass(
        exception_class,
        GeminiAPIError,
    )


# ============================================================
# 11. CONTENT BLOCKING ERROR TESTS
# ============================================================

def test_content_blocked_default_reason():

    error = GeminiContentBlockedError(
        TEST_MESSAGE,
    )

    assert error.reason is None


@pytest.mark.parametrize(
    "reason",
    [
        None,
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "MODEL_ARMOR",
        "OTHER",
    ],
)
def test_content_blocked_reason(
    reason,
):

    error = GeminiContentBlockedError(
        TEST_MESSAGE,
        reason=reason,
    )

    assert error.reason == reason
    assert str(error) == TEST_MESSAGE


def test_content_blocked_custom_attributes():

    error = GeminiContentBlockedError(
        "Generated content was blocked.",
        reason="SAFETY",
    )

    assert error.reason == "SAFETY"

    assert str(error) == (
        "Generated content was blocked."
    )


# ============================================================
# 12. EXCEPTION CATCHING TESTS
# ============================================================

@pytest.mark.parametrize(
    "exception_class",
    ALL_EXCEPTIONS,
)
def test_catch_all_errors_using_base_exception(
    exception_class,
):

    with pytest.raises(
        GeminiError,
        match=TEST_MESSAGE,
    ):

        raise exception_class(
            TEST_MESSAGE,
        )


@pytest.mark.parametrize(
    "exception_class",
    API_EXCEPTIONS,
)
def test_catch_api_errors_using_parent_exception(
    exception_class,
):

    with pytest.raises(GeminiAPIError):

        raise exception_class(
            TEST_MESSAGE,
        )


@pytest.mark.parametrize(
    "exception_class",
    RESPONSE_EXCEPTIONS,
)
def test_catch_response_errors_using_parent_exception(
    exception_class,
):

    with pytest.raises(GeminiResponseError):

        raise exception_class(
            TEST_MESSAGE,
        )


def test_catch_timeout_as_connection_error():

    with pytest.raises(GeminiConnectionError):

        raise GeminiTimeoutError(
            TEST_MESSAGE,
        )


def test_catch_quota_as_rate_limit_error():

    with pytest.raises(GeminiRateLimitError):

        raise GeminiQuotaExceededError(
            TEST_MESSAGE,
        )


# ============================================================
# 13. EXCEPTION ISOLATION TESTS
# ============================================================

def test_api_error_is_not_connection_error():

    assert not issubclass(
        GeminiAPIError,
        GeminiConnectionError,
    )


def test_connection_error_is_not_response_error():

    assert not issubclass(
        GeminiConnectionError,
        GeminiResponseError,
    )


def test_configuration_error_is_not_api_error():

    assert not issubclass(
        GeminiConfigurationError,
        GeminiAPIError,
    )


def test_authentication_error_is_not_rate_limit_error():

    assert not issubclass(
        GeminiAuthenticationError,
        GeminiRateLimitError,
    )


def test_rate_limit_error_is_not_server_error():

    assert not issubclass(
        GeminiRateLimitError,
        GeminiServerError,
    )


def test_empty_response_is_not_blocked_response():

    assert not issubclass(
        GeminiEmptyResponseError,
        GeminiContentBlockedError,
    )


def test_truncated_response_is_not_structured_error():

    assert not issubclass(
        GeminiTruncatedResponseError,
        GeminiStructuredResponseError,
    )


# ============================================================
# 14. INSTANCE INDEPENDENCE TESTS
# ============================================================

def test_api_error_instances_are_independent():

    first = GeminiAPIError(
        "First error.",
        status_code=400,
    )

    second = GeminiAPIError(
        "Second error.",
        status_code=500,
    )

    assert first.status_code == 400
    assert second.status_code == 500

    assert str(first) == "First error."
    assert str(second) == "Second error."


def test_rate_limit_instances_are_independent():

    first = GeminiRateLimitError(
        "First rate limit.",
        retry_after=2.0,
    )

    second = GeminiRateLimitError(
        "Second rate limit.",
        retry_after=10.0,
    )

    assert first.retry_after == 2.0
    assert second.retry_after == 10.0


def test_blocked_response_instances_are_independent():

    first = GeminiContentBlockedError(
        "First blocked response.",
        reason="SAFETY",
    )

    second = GeminiContentBlockedError(
        "Second blocked response.",
        reason="RECITATION",
    )

    assert first.reason == "SAFETY"
    assert second.reason == "RECITATION"


# ============================================================
# 15. EXCEPTION REPRESENTATION TESTS
# ============================================================

@pytest.mark.parametrize(
    "exception_class",
    ALL_EXCEPTIONS,
)
def test_exception_representation(
    exception_class,
):

    error = exception_class(
        TEST_MESSAGE,
    )

    representation = repr(error)

    assert exception_class.__name__ in representation
    assert TEST_MESSAGE in representation


def test_api_error_string_excludes_status_code():

    error = GeminiAPIError(
        TEST_MESSAGE,
        status_code=503,
    )

    assert str(error) == TEST_MESSAGE


def test_rate_limit_string_excludes_retry_after():

    error = GeminiRateLimitError(
        TEST_MESSAGE,
        retry_after=120.0,
    )

    assert str(error) == TEST_MESSAGE


def test_content_blocked_string_excludes_reason():

    error = GeminiContentBlockedError(
        TEST_MESSAGE,
        reason="SAFETY",
    )

    assert str(error) == TEST_MESSAGE
