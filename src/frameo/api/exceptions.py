
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Centralized exception handling for the Frameo API."""

import logging
import sqlite3

from http import HTTPStatus

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from starlette.exceptions import HTTPException as StarletteHTTPException

from frameo.api.schemas.common import (
    ErrorEnvelope,
    ErrorResponse,
    ValidationErrorDetail,
)

from frameo.users.exceptions import (
    UserError,
    UserValidationError,
    UserStorageError,
    UserNotFoundError,
    UsernameAlreadyExistsError,
    UserInactiveError,
    AuthenticationError,
    InvalidCredentialsError,
    InvalidSessionError,
    ExpiredSessionError,
    UserMovieNotFoundError,
    UserRatingNotFoundError,
)


# ============================================================
# 01. MODULE CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

MAX_VALIDATION_ERRORS = 50
MAX_ERROR_MESSAGE_LENGTH = 500

PUBLIC_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    408: "request_timeout",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "rate_limit_exceeded",
    500: "internal_server_error",
    502: "bad_gateway",
    503: "service_unavailable",
    504: "gateway_timeout",
}

PUBLIC_SERVER_MESSAGES = {
    500: "An unexpected internal error occurred.",
    502: "An upstream service returned an invalid response.",
    503: "The requested service is currently unavailable.",
    504: "An upstream service did not respond in time.",
}

PUBLIC_RESPONSE_HEADERS = frozenset({
    "allow",
    "retry-after",
    "www-authenticate",
})


# ============================================================
# 02. USER ERROR CONFIGURATION
# ============================================================

USER_ERROR_RESPONSES = {
    UserValidationError: (
        422,
        "user_validation_error",
        "The provided user data is invalid.",
    ),
    InvalidCredentialsError: (
        401,
        "invalid_credentials",
        "Invalid username or password.",
    ),
    InvalidSessionError: (
        401,
        "invalid_session",
        "The authentication session is invalid.",
    ),
    ExpiredSessionError: (
        401,
        "expired_session",
        "The authentication session has expired.",
    ),
    AuthenticationError: (
        401,
        "authentication_failed",
        "Authentication failed.",
    ),
    UserInactiveError: (
        403,
        "user_inactive",
        "The user account is inactive.",
    ),
    UserNotFoundError: (
        404,
        "user_not_found",
        "User account not found.",
    ),
    UserMovieNotFoundError: (
        404,
        "movie_not_found",
        "Movie not found.",
    ),
    UserRatingNotFoundError: (
        404,
        "user_rating_not_found",
        "Personal movie rating not found.",
    ),
    UsernameAlreadyExistsError: (
        409,
        "username_already_exists",
        "The requested username is unavailable.",
    ),
    UserStorageError: (
        503,
        "user_storage_unavailable",
        "User data is temporarily unavailable.",
    ),
}


# ============================================================
# 03. PUBLIC ERROR CODE RESOLUTION
# ============================================================

def resolve_error_code(
    status_code: int,
    message: str | None = None,
) -> str:
    """Resolve a stable public error code."""

    if (
        status_code == 404
        and message == "Movie not found."
    ):
        return "movie_not_found"

    if (
        status_code == 429
        and message == "The AI service quota has been exhausted."
    ):
        return "ai_quota_exceeded"

    if status_code in PUBLIC_ERROR_CODES:
        return PUBLIC_ERROR_CODES[status_code]

    return f"http_{status_code}"


# ============================================================
# 04. DEFAULT HTTP ERROR MESSAGES
# ============================================================

def get_default_error_message(
    status_code: int,
) -> str:
    """Return a safe default message for an HTTP status."""

    if status_code in PUBLIC_SERVER_MESSAGES:
        return PUBLIC_SERVER_MESSAGES[status_code]

    if status_code >= 500:
        return "The requested service could not complete the operation."

    try:
        return HTTPStatus(status_code).phrase

    except ValueError:
        return "The request could not be completed."


# ============================================================
# 05. PUBLIC RESPONSE HEADER FILTERING
# ============================================================

def filter_error_headers(
    headers: dict[str, str] | None,
) -> dict[str, str]:
    """Preserve only supported public HTTP error headers."""

    public_headers = {
        "Cache-Control": "no-store",
    }

    if headers is None:
        return public_headers

    for name, value in headers.items():
        if (
            isinstance(name, str)
            and isinstance(value, str)
            and name.lower() in PUBLIC_RESPONSE_HEADERS
            and "\r" not in value
            and "\n" not in value
        ):
            public_headers[name] = value

    return public_headers


# ============================================================
# 06. STANDARD ERROR RESPONSE BUILDER
# ============================================================

def build_error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[ValidationErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Construct a standardized JSON error envelope."""

    envelope = ErrorEnvelope(
        error=ErrorResponse(
            code=code,
            message=message,
            details=details or [],
        ),
    )

    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
        headers=filter_error_headers(headers),
    )


# ============================================================
# 07. VALIDATION DETAIL NORMALIZATION
# ============================================================

def normalize_validation_details(
    errors: list,
) -> list[ValidationErrorDetail]:
    """Normalize validation errors without exposing input values."""

    details = []

    for error in errors[:MAX_VALIDATION_ERRORS]:

        if not isinstance(error, dict):
            continue

        raw_location = error.get("loc", ())

        if not isinstance(raw_location, (list, tuple)):
            raw_location = ()

        location = []

        for item in raw_location:

            if type(item) is int:
                location.append(item)

            elif isinstance(item, str):
                location.append(item[:100])

        error_type = error.get(
            "type",
            "validation_error",
        )

        if not isinstance(error_type, str):
            error_type = "validation_error"

        if error_type == "missing":
            message = "A required field is missing."

        elif error_type == "extra_forbidden":
            message = "An unexpected field was provided."

        elif error_type == "json_invalid":
            message = "The request contains invalid JSON."

        else:
            message = "The provided value is invalid."

        details.append(
            ValidationErrorDetail(
                location=location,
                message=message,
                type=error_type[:100],
            )
        )

    return details


# ============================================================
# 08. HTTP EXCEPTION HANDLER
# ============================================================

async def handle_http_exception(
    request: Request,
    exception: StarletteHTTPException,
) -> JSONResponse:
    """Convert HTTP exceptions into standardized public errors."""

    status_code = exception.status_code

    message = get_default_error_message(
        status_code
    )

    details = []

    if status_code < 500:

        if isinstance(exception.detail, str):

            public_message = exception.detail.strip()

            if public_message:
                message = public_message[
                    :MAX_ERROR_MESSAGE_LENGTH
                ]

        elif isinstance(exception.detail, list):

            details = normalize_validation_details(
                exception.detail
            )

    code = resolve_error_code(
        status_code=status_code,
        message=message,
    )

    if status_code >= 500:
        logger.warning(
            "HTTP service error: status=%s code=%s",
            status_code,
            code,
        )

    return build_error_response(
        status_code=status_code,
        code=code,
        message=message,
        details=details,
        headers=exception.headers,
    )


# ============================================================
# 09. REQUEST VALIDATION EXCEPTION HANDLER
# ============================================================

async def handle_request_validation_error(
    request: Request,
    exception: RequestValidationError,
) -> JSONResponse:
    """Return safe request validation errors."""

    details = normalize_validation_details(
        exception.errors()
    )

    return build_error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="validation_error",
        message="Request validation failed.",
        details=details,
    )


# ============================================================
# 10. USER EXCEPTION RESOLUTION
# ============================================================

def resolve_user_error(
    exception: UserError,
) -> tuple[int, str, str]:
    """Resolve domain exceptions into safe public API errors."""

    for exception_type in type(exception).__mro__:

        if exception_type in USER_ERROR_RESPONSES:
            return USER_ERROR_RESPONSES[exception_type]

    return (
        500,
        "internal_server_error",
        "An unexpected internal error occurred.",
    )


# ============================================================
# 11. USER EXCEPTION HANDLER
# ============================================================

async def handle_user_error(
    request: Request,
    exception: UserError,
) -> JSONResponse:
    """Handle user errors without exposing sensitive information."""

    status_code, code, message = resolve_user_error(
        exception
    )

    headers = None

    if status_code == status.HTTP_401_UNAUTHORIZED:
        headers = {
            "WWW-Authenticate": "Bearer",
        }

    if status_code >= 500:
        logger.error(
            "User operation failed: exception_type=%s code=%s",
            type(exception).__name__,
            code,
        )

    return build_error_response(
        status_code=status_code,
        code=code,
        message=message,
        headers=headers,
    )


# ============================================================
# 12. DATABASE EXCEPTION HANDLER
# ============================================================

async def handle_database_error(
    request: Request,
    exception: sqlite3.Error,
) -> JSONResponse:
    """Handle database failures without exposing SQL details."""

    logger.error(
        "Database operation failed: exception_type=%s",
        type(exception).__name__,
    )

    return build_error_response(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        code="database_unavailable",
        message="The movie catalog is temporarily unavailable.",
    )


# ============================================================
# 13. UNEXPECTED EXCEPTION HANDLER
# ============================================================

async def handle_internal_error(
    request: Request,
    exception: Exception,
) -> JSONResponse:
    """Handle unexpected application failures safely."""

    logger.error(
        "Unexpected application error: exception_type=%s",
        type(exception).__name__,
    )

    return build_error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="internal_server_error",
        message="An unexpected internal error occurred.",
    )


# ============================================================
# 14. EXCEPTION HANDLER REGISTRATION
# ============================================================

def register_exception_handlers(
    application: FastAPI,
) -> None:
    """Register centralized exception handlers with FastAPI."""

    application.add_exception_handler(
        StarletteHTTPException,
        handle_http_exception,
    )

    application.add_exception_handler(
        RequestValidationError,
        handle_request_validation_error,
    )

    application.add_exception_handler(
        UserError,
        handle_user_error,
    )

    application.add_exception_handler(
        sqlite3.Error,
        handle_database_error,
    )

    application.add_exception_handler(
        Exception,
        handle_internal_error,
    )
