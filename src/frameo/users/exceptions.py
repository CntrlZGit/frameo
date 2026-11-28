
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Domain exceptions for user management and personalization."""


# 01. BASE EXCEPTIONS

class UserError(Exception):
    """Base exception for the Frameo user module."""


class UserValidationError(UserError):
    """Raised when user input fails domain validation."""


class UserStorageError(UserError):
    """Raised when a user database operation fails."""


# 02. ACCOUNT EXCEPTIONS

class UserNotFoundError(UserError):
    """Raised when a requested user account does not exist."""


class UsernameAlreadyExistsError(UserError):
    """Raised when a username is already registered."""


class UserInactiveError(UserError):
    """Raised when an account is inactive."""


# 03. AUTHENTICATION EXCEPTIONS

class AuthenticationError(UserError):
    """Base exception for authentication failures."""


class InvalidCredentialsError(AuthenticationError):
    """Raised when authentication credentials are invalid."""


class InvalidSessionError(AuthenticationError):
    """Raised when a session token is invalid or unknown."""


class ExpiredSessionError(InvalidSessionError):
    """Raised when a session has expired."""


# 04. PERSONALIZATION EXCEPTIONS

class UserMovieNotFoundError(UserError):
    """Raised when a movie does not exist in the catalog."""


class UserRatingNotFoundError(UserError):
    """Raised when a personal movie rating does not exist."""
