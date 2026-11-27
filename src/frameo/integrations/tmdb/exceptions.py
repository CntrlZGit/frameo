# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Custom exceptions for the TMDB API integration."""


# ============================================================
# 01. BASE EXCEPTION
# ============================================================

class TMDBError(Exception):
    """Base exception for all TMDB integration errors."""


# ============================================================
# 02. CONFIGURATION ERRORS
# ============================================================

class TMDBConfigurationError(TMDBError):
    """Raised when TMDB configuration is invalid."""


# ============================================================
# 03. CONNECTION ERRORS
# ============================================================

class TMDBConnectionError(TMDBError):
    """Raised when a connection to TMDB cannot be established."""


class TMDBTimeoutError(TMDBConnectionError):
    """Raised when a TMDB request exceeds its timeout."""


# ============================================================
# 04. API RESPONSE ERRORS
# ============================================================

class TMDBAPIError(TMDBError):
    """Raised when TMDB returns an unsuccessful HTTP response."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ):
        super().__init__(message)

        self.status_code = status_code


class TMDBAuthenticationError(TMDBAPIError):
    """Raised when TMDB rejects the authentication credentials."""


class TMDBNotFoundError(TMDBAPIError):
    """Raised when a requested TMDB resource does not exist."""


class TMDBRateLimitError(TMDBAPIError):
    """Raised when the TMDB request limit is exceeded."""

    def __init__(
        self,
        message: str,
        status_code: int = 429,
        retry_after: float | None = None,
    ):
        super().__init__(message, status_code)

        self.retry_after = retry_after


class TMDBServerError(TMDBAPIError):
    """Raised when TMDB experiences a server-side error."""


# ============================================================
# 05. RESPONSE VALIDATION ERRORS
# ============================================================

class TMDBResponseError(TMDBError):
    """Raised when a TMDB response contains invalid data."""