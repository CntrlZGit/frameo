
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Domain models for user accounts and movie personalization."""

import math
import re

from dataclasses import dataclass, field, asdict

from frameo.users.exceptions import UserValidationError


# 01. VALIDATION CONSTANTS

MAX_SQLITE_INTEGER = 2**63 - 1

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,32}$")

MAX_DISPLAY_NAME_LENGTH = 80
MAX_GENRES = 19
MAX_GENRE_LENGTH = 100


# 02. VALIDATION UTILITIES

def validate_identifier(value: int) -> int:
    """Validate a positive SQLite-compatible identifier."""

    if type(value) is not int or not 1 <= value <= MAX_SQLITE_INTEGER:
        raise UserValidationError("Invalid identifier.")

    return value


def normalize_username(username: str) -> str:
    """Validate and normalize an account username."""

    if not isinstance(username, str):
        raise UserValidationError("Username must be a string.")

    username = username.strip()

    if USERNAME_PATTERN.fullmatch(username) is None:
        raise UserValidationError(
            "Username must contain 3 to 32 letters, "
            "numbers, or underscores."
        )

    return username.lower()


def normalize_display_name(display_name: str) -> str:
    """Validate a public display name."""

    if not isinstance(display_name, str):
        raise UserValidationError("Display name must be a string.")

    display_name = display_name.strip()

    if not 1 <= len(display_name) <= MAX_DISPLAY_NAME_LENGTH:
        raise UserValidationError(
            "Display name must contain 1 to 80 characters."
        )

    if not display_name.isprintable():
        raise UserValidationError(
            "Display name contains invalid characters."
        )

    return display_name


def validate_rating(
    rating: float,
    half_star: bool = True,
) -> float:
    """Validate a movie rating."""

    if type(rating) not in (int, float):
        raise UserValidationError("Rating must be numeric.")

    if not 0.5 <= rating <= 5.0 or not math.isfinite(rating):
        raise UserValidationError(
            "Rating must be between 0.5 and 5.0."
        )

    if half_star and rating * 2 != int(rating * 2):
        raise UserValidationError(
            "Rating must use half-star increments."
        )

    return float(rating)


def validate_year(year: int | None) -> int | None:
    """Validate an optional movie release year."""

    if year is None:
        return None

    if type(year) is not int or not 1800 <= year <= 2100:
        raise UserValidationError("Invalid release year.")

    return year


def normalize_genres(
    genres: tuple[str, ...] | list[str],
) -> tuple[str, ...]:
    """Normalize a collection of unique genre names."""

    if not isinstance(genres, (tuple, list)):
        raise UserValidationError("Genres must be a collection.")

    if len(genres) > MAX_GENRES:
        raise UserValidationError("Too many genres.")

    normalized = []
    seen = set()

    for genre in genres:
        if not isinstance(genre, str):
            raise UserValidationError("Invalid genre name.")

        genre = genre.strip()

        if not 1 <= len(genre) <= MAX_GENRE_LENGTH:
            raise UserValidationError("Invalid genre length.")

        if not genre.isprintable():
            raise UserValidationError(
                "Genre contains invalid characters."
            )

        key = genre.casefold()

        if key in seen:
            raise UserValidationError("Duplicate genre.")

        seen.add(key)
        normalized.append(genre)

    return tuple(normalized)


# 03. PUBLIC USER PROFILE

@dataclass(frozen=True, slots=True)
class UserProfile:
    """Public account information without credentials."""

    user_id: int
    username: str
    display_name: str
    created_at: str
    updated_at: str

    is_active: bool = True

    def __post_init__(self):
        validate_identifier(self.user_id)

        object.__setattr__(
            self,
            "username",
            normalize_username(self.username),
        )

        object.__setattr__(
            self,
            "display_name",
            normalize_display_name(self.display_name),
        )

        if type(self.is_active) is not bool:
            raise UserValidationError("Invalid account status.")

    def to_dict(self) -> dict:
        """Serialize public account information."""

        return asdict(self)


# 04. AUTHENTICATED SESSION

@dataclass(frozen=True, slots=True)
class AuthenticatedSession:
    """Represent a newly issued authenticated session."""

    user: UserProfile
    token: str = field(repr=False)
    expires_at: int

    def __post_init__(self):
        from frameo.users.security import validate_session_token

        if not isinstance(self.user, UserProfile):
            raise UserValidationError("Invalid session user.")

        try:
            validate_session_token(self.token)
        except ValueError:
            raise UserValidationError("Invalid session token.") from None

        validate_identifier(self.expires_at)

    def to_dict(self) -> dict:
        """Serialize the session for its authenticated recipient."""

        return {
            "user": self.user.to_dict(),
            "token": self.token,
            "token_type": "bearer",
            "expires_at": self.expires_at,
        }


# 05. USER PREFERENCES

@dataclass(frozen=True, slots=True)
class UserPreferences:
    """Represent personal movie discovery preferences."""

    favorite_genres: tuple[str, ...] = ()
    excluded_genres: tuple[str, ...] = ()

    year_from: int | None = None
    year_to: int | None = None
    min_rating: float | None = None

    def __post_init__(self):
        favorites = normalize_genres(self.favorite_genres)
        excluded = normalize_genres(self.excluded_genres)

        favorite_keys = {
            genre.casefold() for genre in favorites
        }

        excluded_keys = {
            genre.casefold() for genre in excluded
        }

        if favorite_keys & excluded_keys:
            raise UserValidationError(
                "Favorite and excluded genres cannot overlap."
            )

        object.__setattr__(
            self,
            "favorite_genres",
            favorites,
        )

        object.__setattr__(
            self,
            "excluded_genres",
            excluded,
        )

        validate_year(self.year_from)
        validate_year(self.year_to)

        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise UserValidationError("Invalid release year range.")

        if self.min_rating is not None:
            object.__setattr__(
                self,
                "min_rating",
                validate_rating(
                    self.min_rating,
                    half_star=False,
                ),
            )

    @property
    def has_preferences(self) -> bool:
        """Determine whether personal preferences are configured."""

        return bool(
            self.favorite_genres
            or self.excluded_genres
            or self.year_from is not None
            or self.year_to is not None
            or self.min_rating is not None
        )

    def to_dict(self) -> dict:
        """Serialize movie preferences."""

        return {
            "favorite_genres": list(self.favorite_genres),
            "excluded_genres": list(self.excluded_genres),
            "year_from": self.year_from,
            "year_to": self.year_to,
            "min_rating": self.min_rating,
        }


# 06. PERSONAL MOVIE RATINGS

@dataclass(frozen=True, slots=True)
class UserRating:
    """Represent a personal movie rating."""

    user_id: int
    movie_id: int
    rating: float
    created_at: str
    updated_at: str

    def __post_init__(self):
        validate_identifier(self.user_id)
        validate_identifier(self.movie_id)

        object.__setattr__(
            self,
            "rating",
            validate_rating(self.rating),
        )

    def to_dict(self) -> dict:
        """Serialize the personal rating."""

        return asdict(self)


# 07. PERSONAL MOVIE COLLECTIONS

@dataclass(frozen=True, slots=True)
class UserMovieEntry:
    """Represent a favorite or watchlist movie entry."""

    user_id: int
    movie_id: int
    created_at: str

    def __post_init__(self):
        validate_identifier(self.user_id)
        validate_identifier(self.movie_id)

    def to_dict(self) -> dict:
        """Serialize the movie collection entry."""

        return asdict(self)
