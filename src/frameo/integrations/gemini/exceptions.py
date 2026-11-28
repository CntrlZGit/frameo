
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Custom exceptions for the Gemini API integration."""


# ============================================================
# 01. BASE EXCEPTION
# ============================================================

class GeminiError(Exception):
    """Base exception for all Gemini integration errors."""


# ============================================================
# 02. CONFIGURATION ERRORS
# ============================================================

class GeminiConfigurationError(GeminiError):
    """Raised when Gemini configuration is invalid."""


# ============================================================
# 03. CONNECTION ERRORS
# ============================================================

class GeminiConnectionError(GeminiError):
    """Raised when a connection to Gemini cannot be established."""


class GeminiTimeoutError(GeminiConnectionError):
    """Raised when a Gemini request exceeds its timeout."""


# ============================================================
# 04. API RESPONSE ERRORS
# ============================================================

class GeminiAPIError(GeminiError):
    """Raised when Gemini returns an unsuccessful API response."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ):
        super().__init__(message)

        self.status_code = status_code


class GeminiAuthenticationError(GeminiAPIError):
    """Raised when Gemini rejects authentication or authorization."""


class GeminiInvalidRequestError(GeminiAPIError):
    """Raised when Gemini rejects an invalid request."""


class GeminiModelNotFoundError(GeminiAPIError):
    """Raised when the requested Gemini model is unavailable."""


class GeminiRateLimitError(GeminiAPIError):
    """Raised when a Gemini API rate limit is exceeded."""

    def __init__(
        self,
        message: str,
        status_code: int = 429,
        retry_after: float | None = None,
    ):
        super().__init__(message, status_code)

        self.retry_after = retry_after


class GeminiQuotaExceededError(GeminiRateLimitError):
    """Raised when an API usage quota has been exhausted."""


class GeminiServerError(GeminiAPIError):
    """Raised when Gemini experiences a server-side error."""


# ============================================================
# 05. RESPONSE VALIDATION ERRORS
# ============================================================

class GeminiResponseError(GeminiError):
    """Raised when Gemini returns an invalid generation response."""


class GeminiEmptyResponseError(GeminiResponseError):
    """Raised when Gemini returns no usable generated content."""


class GeminiContentBlockedError(GeminiResponseError):
    """Raised when generated content is blocked."""

    def __init__(
        self,
        message: str,
        reason: str | None = None,
    ):
        super().__init__(message)

        self.reason = reason


class GeminiTruncatedResponseError(GeminiResponseError):
    """Raised when generation ends before completion."""


class GeminiStructuredResponseError(GeminiResponseError):
    """Raised when generated structured data is invalid."""
