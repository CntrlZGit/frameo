
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Authentication, account management, and personal movie services."""

from pathlib import Path
from threading import RLock, BoundedSemaphore

from frameo.storage.repository import MovieRepository

from frameo.users.database import DEFAULT_USERS_DATABASE_PATH
from frameo.users.repository import UserRepository

from frameo.users.exceptions import (
    UserValidationError,
    UserNotFoundError,
    UsernameAlreadyExistsError,
    InvalidCredentialsError,
    InvalidSessionError,
    ExpiredSessionError,
    UserMovieNotFoundError,
)

from frameo.users.schemas import (
    UserProfile,
    AuthenticatedSession,
    UserPreferences,
    UserRating,
    UserMovieEntry,
    validate_identifier,
    validate_rating,
    normalize_username,
    normalize_display_name,
)

from frameo.users.security import (
    validate_password,
    hash_password,
    verify_password,
    generate_session_token,
    hash_session_token,
    get_current_timestamp,
    get_session_expiration,
    is_session_expired,
)


# 01. SERVICE CONFIGURATION

DEFAULT_CATALOG_DATABASE_PATH = Path(
    "data/processed/frameo.db"
)

MAX_PERSONAL_RATINGS = 500
MAX_FAVORITES = 500
MAX_WATCHLIST_MOVIES = 500

_PASSWORD_GATE = BoundedSemaphore(1)
_ACCOUNT_LOCK = RLock()

DUMMY_PASSWORD_HASH = (
    "scrypt$1$"
    + "0" * 32
    + "$"
    + "0" * 64
)


# 02. SERVICE INITIALIZATION

class UserService:
    """Manage authenticated users and personal movie data."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_USERS_DATABASE_PATH,
        catalog_database_path: str | Path = DEFAULT_CATALOG_DATABASE_PATH,
        repository: UserRepository | None = None,
        movie_repository: MovieRepository | None = None,
    ):
        users_path = Path(
            repository.database_path
            if repository is not None
            else database_path
        ).expanduser().resolve()

        catalog_path = Path(
            movie_repository.database_path
            if movie_repository is not None
            else catalog_database_path
        ).expanduser().resolve()

        if users_path == catalog_path:
            raise UserValidationError(
                "User and catalog databases must be different."
            )

        self.movie_repository = (
            movie_repository
            if movie_repository is not None
            else MovieRepository(catalog_path)
        )

        self.repository = (
            repository
            if repository is not None
            else UserRepository(users_path)
        )

    # 03. INTERNAL VALIDATION

    def _require_user(self, user_id: int) -> UserProfile:
        validate_identifier(user_id)

        user = self.repository.get_user(user_id)

        if user is None:
            raise UserNotFoundError("User not found.")

        if not user.is_active:
            raise InvalidCredentialsError(
                "Account is unavailable."
            )

        return user

    def _require_movie(self, movie_id: int) -> dict:
        validate_identifier(movie_id)

        movie = self.movie_repository.get_movie_by_id(movie_id)

        if movie is None:
            raise UserMovieNotFoundError(
                "Movie not found in the catalog."
            )

        return movie

    @staticmethod
    def _validate_password(password: str) -> None:
        try:
            validate_password(password)
        except ValueError as error:
            raise UserValidationError(str(error)) from None

    @staticmethod
    def _hash_token(token: str) -> str:
        try:
            return hash_session_token(token)
        except ValueError:
            raise InvalidSessionError(
                "Invalid session."
            ) from None

    @staticmethod
    def _hash_password(password: str) -> str:
        with _PASSWORD_GATE:
            return hash_password(password)

    @staticmethod
    def _verify_password(
        password: str,
        password_hash: str,
    ) -> bool:
        with _PASSWORD_GATE:
            return verify_password(password, password_hash)

    # 04. ACCOUNT REGISTRATION

    def register(
        self,
        username: str,
        password: str,
        display_name: str,
    ) -> UserProfile:
        """Create a new Frameo account."""

        username = normalize_username(username)
        display_name = normalize_display_name(display_name)

        self._validate_password(password)

        with _ACCOUNT_LOCK:
            if self.repository.get_user_by_username(username):
                raise UsernameAlreadyExistsError(
                    "Username is already registered."
                )

            password_hash = self._hash_password(password)

            return self.repository.create_user(
                username=username,
                password_hash=password_hash,
                display_name=display_name,
            )

    # 05. SESSION CREATION

    def _create_session(
        self,
        user: UserProfile,
    ) -> AuthenticatedSession:
        """Issue a new persistent authenticated session."""

        token = generate_session_token()
        token_hash = hash_session_token(token)

        created_at = get_current_timestamp()
        expires_at = get_session_expiration(created_at)

        self.repository.delete_expired_sessions(created_at)

        self.repository.create_session(
            user_id=user.user_id,
            token_hash=token_hash,
            created_at=created_at,
            expires_at=expires_at,
        )

        return AuthenticatedSession(
            user=user,
            token=token,
            expires_at=expires_at,
        )

    # 06. AUTHENTICATION

    def login(
        self,
        username: str,
        password: str,
    ) -> AuthenticatedSession:
        """Authenticate credentials and issue a session."""

        try:
            username = normalize_username(username)
            validate_password(password)
        except (ValueError, UserValidationError):
            raise InvalidCredentialsError(
                "Invalid username or password."
            ) from None

        with _ACCOUNT_LOCK:
            credentials = self.repository.get_credentials(username)

            if credentials is None:
                self._verify_password(
                    password,
                    DUMMY_PASSWORD_HASH,
                )

                raise InvalidCredentialsError(
                    "Invalid username or password."
                )

            user, password_hash = credentials

            valid_password = self._verify_password(
                password,
                password_hash,
            )

            if not valid_password or not user.is_active:
                raise InvalidCredentialsError(
                    "Invalid username or password."
                )

            return self._create_session(user)

    def authenticate(self, token: str) -> UserProfile:
        """Resolve an active user from a valid session token."""

        token_hash = self._hash_token(token)

        session = self.repository.get_session(token_hash)

        if session is None:
            raise InvalidSessionError("Invalid session.")

        if is_session_expired(session["expires_at"]):
            self.repository.delete_session(token_hash)

            raise ExpiredSessionError("Session has expired.")

        user = self.repository.get_user(session["user_id"])

        if user is None or not user.is_active:
            self.repository.delete_session(token_hash)

            raise InvalidSessionError("Invalid session.")

        return user

    def logout(self, token: str) -> bool:
        """Revoke an authenticated session."""

        return self.repository.delete_session(
            self._hash_token(token)
        )

    def logout_all(self, token: str) -> int:
        """Revoke every session belonging to the current user."""

        with _ACCOUNT_LOCK:
            user = self.authenticate(token)

            return self.repository.delete_user_sessions(
                user.user_id
            )

    # 07. ACCOUNT MANAGEMENT

    def get_profile(self, token: str) -> UserProfile:
        """Retrieve the authenticated user's profile."""

        return self.authenticate(token)

    def update_profile(
        self,
        token: str,
        display_name: str,
    ) -> UserProfile:
        """Update the authenticated user's display name."""

        user = self.authenticate(token)

        return self.repository.update_display_name(
            user.user_id,
            display_name,
        )

    def change_password(
        self,
        token: str,
        current_password: str,
        new_password: str,
    ) -> None:
        """Change credentials and revoke all existing sessions."""

        self._validate_password(new_password)

        with _ACCOUNT_LOCK:
            user = self.authenticate(token)

            credentials = self.repository.get_credentials(
                user.username
            )

            if (
                credentials is None
                or not self._verify_password(
                    current_password,
                    credentials[1],
                )
            ):
                raise InvalidCredentialsError(
                    "Invalid current password."
                )

            if self._verify_password(
                new_password,
                credentials[1],
            ):
                raise UserValidationError(
                    "New password must differ from the current password."
                )

            password_hash = self._hash_password(new_password)

            self.repository.update_password_hash(
                user.user_id,
                password_hash,
            )

    def delete_account(
        self,
        token: str,
        password: str,
    ) -> bool:
        """Delete an authenticated account after password confirmation."""

        with _ACCOUNT_LOCK:
            user = self.authenticate(token)

            credentials = self.repository.get_credentials(
                user.username
            )

            if (
                credentials is None
                or not self._verify_password(
                    password,
                    credentials[1],
                )
            ):
                raise InvalidCredentialsError(
                    "Invalid password."
                )

            return self.repository.delete_user(user.user_id)

    # 08. PERSONAL PREFERENCES

    def get_preferences(self, token: str) -> UserPreferences:
        """Retrieve the authenticated user's preferences."""

        user = self.authenticate(token)

        return self.repository.get_preferences(user.user_id)

    def set_preferences(
        self,
        token: str,
        preferences: UserPreferences,
    ) -> UserPreferences:
        """Validate and persist personal movie preferences."""

        user = self.authenticate(token)

        if not isinstance(preferences, UserPreferences):
            raise UserValidationError(
                "Invalid user preferences."
            )

        available_genres = {
            item["name"].casefold(): item["name"]
            for item in self.movie_repository.get_genres()
        }

        def resolve_genres(genres):
            normalized = []

            for genre in genres:
                canonical = available_genres.get(
                    genre.casefold()
                )

                if canonical is None:
                    raise UserValidationError(
                        f"Unknown catalog genre: {genre}."
                    )

                normalized.append(canonical)

            return tuple(normalized)

        normalized_preferences = UserPreferences(
            favorite_genres=resolve_genres(
                preferences.favorite_genres
            ),
            excluded_genres=resolve_genres(
                preferences.excluded_genres
            ),
            year_from=preferences.year_from,
            year_to=preferences.year_to,
            min_rating=preferences.min_rating,
        )

        return self.repository.set_preferences(
            user.user_id,
            normalized_preferences,
        )

    # 09. PERSONAL RATINGS

    def set_rating(
        self,
        token: str,
        movie_id: int,
        rating: float,
    ) -> UserRating:
        """Create or update a personal movie rating."""

        with _ACCOUNT_LOCK:
            user = self.authenticate(token)

            self._require_movie(movie_id)
            rating = validate_rating(rating)

            existing = self.repository.get_rating(
                user.user_id,
                movie_id,
            )

            if existing is None:
                ratings = self.repository.get_ratings(
                    user.user_id
                )

                if len(ratings) >= MAX_PERSONAL_RATINGS:
                    raise UserValidationError(
                        "Personal rating limit reached."
                    )

            return self.repository.set_rating(
                user.user_id,
                movie_id,
                rating,
            )

    def get_rating(
        self,
        token: str,
        movie_id: int,
    ) -> UserRating | None:
        """Retrieve an individual personal movie rating."""

        user = self.authenticate(token)

        return self.repository.get_rating(
            user.user_id,
            movie_id,
        )

    def get_ratings(self, token: str) -> list[UserRating]:
        """Retrieve the authenticated user's personal ratings."""

        user = self.authenticate(token)

        return self.repository.get_ratings(user.user_id)

    def delete_rating(
        self,
        token: str,
        movie_id: int,
    ) -> bool:
        """Remove a personal movie rating."""

        user = self.authenticate(token)

        return self.repository.delete_rating(
            user.user_id,
            movie_id,
        )

    # 10. FAVORITES

    def add_favorite(
        self,
        token: str,
        movie_id: int,
    ) -> UserMovieEntry:
        """Add a catalog movie to the user's favorites."""

        with _ACCOUNT_LOCK:
            user = self.authenticate(token)
            self._require_movie(movie_id)

            favorites = self.repository.get_favorites(
                user.user_id
            )

            if (
                len(favorites) >= MAX_FAVORITES
                and not any(
                    entry.movie_id == movie_id
                    for entry in favorites
                )
            ):
                raise UserValidationError(
                    "Favorites limit reached."
                )

            return self.repository.add_favorite(
                user.user_id,
                movie_id,
            )

    def get_favorites(
        self,
        token: str,
    ) -> list[UserMovieEntry]:
        """Retrieve the authenticated user's favorites."""

        user = self.authenticate(token)

        return self.repository.get_favorites(user.user_id)

    def remove_favorite(
        self,
        token: str,
        movie_id: int,
    ) -> bool:
        """Remove a favorite movie."""

        user = self.authenticate(token)

        return self.repository.remove_favorite(
            user.user_id,
            movie_id,
        )

    # 11. WATCHLIST

    def add_watchlist_movie(
        self,
        token: str,
        movie_id: int,
    ) -> UserMovieEntry:
        """Add a catalog movie to the user's watchlist."""

        with _ACCOUNT_LOCK:
            user = self.authenticate(token)
            self._require_movie(movie_id)

            watchlist = self.repository.get_watchlist(
                user.user_id
            )

            if (
                len(watchlist) >= MAX_WATCHLIST_MOVIES
                and not any(
                    entry.movie_id == movie_id
                    for entry in watchlist
                )
            ):
                raise UserValidationError(
                    "Watchlist limit reached."
                )

            return self.repository.add_watchlist_movie(
                user.user_id,
                movie_id,
            )

    def get_watchlist(
        self,
        token: str,
    ) -> list[UserMovieEntry]:
        """Retrieve the authenticated user's watchlist."""

        user = self.authenticate(token)

        return self.repository.get_watchlist(user.user_id)

    def remove_watchlist_movie(
        self,
        token: str,
        movie_id: int,
    ) -> bool:
        """Remove a movie from the user's watchlist."""

        user = self.authenticate(token)

        return self.repository.remove_watchlist_movie(
            user.user_id,
            movie_id,
        )

    # 12. SESSION MAINTENANCE

    def clean_expired_sessions(self) -> int:
        """Remove expired sessions from persistent storage."""

        return self.repository.delete_expired_sessions(
            get_current_timestamp()
        )
