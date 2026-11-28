# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""HTTP client for The Movie Database API."""

import math
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from frameo.integrations.quota import (
    ProviderQuotaManager,
    ProviderQuotaExceededError,
    ProviderQuotaStorageError,
)

import httpx

from frameo.integrations.tmdb.config import (
    TMDBConfig,
    load_tmdb_config,
)

from frameo.integrations.tmdb.exceptions import (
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


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

MAX_RETRY_WAIT = 60.0

RETRYABLE_STATUS_CODES = {
    429,
    500,
    502,
    503,
    504,
}


# ============================================================
# 02. TMDB HTTP CLIENT
# ============================================================

class TMDBClient:
    """Provide authenticated access to the TMDB API."""

    def __init__(
        self,
        config: TMDBConfig | None = None,
        transport: httpx.BaseTransport | None = None,
        quota_manager: ProviderQuotaManager | None = None,
    ):
        """Initialize a reusable HTTP client."""

        if config is None:
            try:
                config = load_tmdb_config()

            except ValueError as error:
                raise TMDBConfigurationError(
                    "Invalid TMDB configuration."
                ) from error

        if not isinstance(config, TMDBConfig):
            raise TMDBConfigurationError(
                "Configuration must be a TMDBConfig instance."
            )

        self.config = config
        self._quota_manager = quota_manager

        self._client = httpx.Client(
            base_url=config.base_url,
            headers=config.get_headers(),
            timeout=config.timeout,
            transport=transport,
            follow_redirects=False,
        )

    # ========================================================
    # 03. CLIENT LIFECYCLE
    # ========================================================

    @property
    def is_closed(self) -> bool:
        """Return whether the HTTP client is closed."""

        return self._client.is_closed

    def close(self) -> None:
        """Release HTTP connections."""

        self._client.close()

    def __enter__(self):
        """Support context manager usage."""

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        """Close the HTTP client automatically."""

        self.close()

        return False

    # ========================================================
    # 04. INPUT VALIDATION
    # ========================================================

    @staticmethod
    def _validate_movie_id(movie_id: int) -> None:
        """Validate a positive TMDB movie identifier."""

        if type(movie_id) is not int or movie_id <= 0:
            raise ValueError(
                "TMDB movie ID must be a positive integer."
            )

    @staticmethod
    def _validate_language(language: str) -> None:
        """Validate the requested response language."""

        if (
            not isinstance(language, str)
            or not language.strip()
        ):
            raise ValueError(
                "Language must be a nonempty string."
            )

    # ========================================================
    # 05. RETRY DELAY HANDLING
    # ========================================================

    @staticmethod
    def _parse_retry_after(
        response: httpx.Response,
    ) -> float | None:
        """Parse Retry-After seconds or an HTTP date."""

        value = response.headers.get("Retry-After")

        if not value:
            return None

        try:
            seconds = float(value)

            if math.isfinite(seconds) and seconds >= 0:
                return seconds

            return None

        except ValueError:
            pass

        try:
            retry_date = parsedate_to_datetime(value)

            if retry_date.tzinfo is None:
                retry_date = retry_date.replace(
                    tzinfo=timezone.utc
                )

            seconds = (
                retry_date
                - datetime.now(timezone.utc)
            ).total_seconds()

            return max(0.0, seconds)

        except (TypeError, ValueError, OverflowError):
            return None

    def _get_retry_delay(
        self,
        attempt: int,
        retry_after: float | None = None,
    ) -> float:
        """Calculate exponential backoff."""

        delay = min(
            self.config.retry_delay * (2 ** min(attempt, 60)),
            MAX_RETRY_WAIT,
        )

        if retry_after is not None:
            delay = max(delay, retry_after)

        return delay

    # ========================================================
    # 06. HTTP ERROR HANDLING
    # ========================================================

    def _build_api_error(
        self,
        response: httpx.Response,
    ) -> TMDBAPIError:
        """Convert HTTP errors into integration exceptions."""

        status = response.status_code

        if status in {401, 403}:
            return TMDBAuthenticationError(
                "TMDB authentication or authorization failed.",
                status_code=status,
            )

        if status == 404:
            return TMDBNotFoundError(
                "The requested TMDB resource was not found.",
                status_code=status,
            )

        if status == 429:
            return TMDBRateLimitError(
                "TMDB rate limit exceeded.",
                retry_after=self._parse_retry_after(response),
            )

        if 500 <= status < 600:
            return TMDBServerError(
                "TMDB encountered a server-side error.",
                status_code=status,
            )

        return TMDBAPIError(
            f"TMDB returned HTTP status {status}.",
            status_code=status,
        )

    # ========================================================
    # 07. RESPONSE VALIDATION
    # ========================================================

    @staticmethod
    def _parse_response(
        response: httpx.Response,
    ) -> dict:
        """Decode and validate a JSON object."""

        try:
            data = response.json()

        except ValueError:
            raise TMDBResponseError(
                "TMDB returned invalid JSON."
            ) from None

        if not isinstance(data, dict):
            raise TMDBResponseError(
                "TMDB response must contain a JSON object."
            )

        if data.get("success") is False:
            raise TMDBResponseError(
                "TMDB reported an unsuccessful operation."
            )

        return data

    # ========================================================
    # 08. HTTP REQUEST EXECUTION
    # ========================================================

    def _request(
        self,
        endpoint: str,
        params: dict | None = None,
    ) -> dict:
        """Execute a GET request with controlled retries."""

        if self.is_closed:
            raise TMDBConnectionError(
                "The TMDB HTTP client is closed."
            )

        total_attempts = self.config.max_retries + 1

        for attempt in range(total_attempts):

            if self._quota_manager is not None:

                try:

                    self._quota_manager.require_request(
                        "tmdb"
                    )

                except ProviderQuotaExceededError as error:

                    raise TMDBRateLimitError(
                        "The local TMDB request quota has been exhausted.",
                        status_code=429,
                        retry_after=error.retry_after,
                    ) from None

                except ProviderQuotaStorageError:

                    raise TMDBConnectionError(
                        "TMDB quota storage is unavailable."
                    ) from None

            try:
                response = self._client.get(
                    endpoint,
                    params=params,
                )

            except httpx.TimeoutException:

                if attempt == total_attempts - 1:
                    raise TMDBTimeoutError(
                        "The TMDB request timed out."
                    ) from None

                time.sleep(
                    self._get_retry_delay(attempt)
                )

                continue

            except httpx.RequestError:

                if attempt == total_attempts - 1:
                    raise TMDBConnectionError(
                        "Unable to connect to TMDB."
                    ) from None

                time.sleep(
                    self._get_retry_delay(attempt)
                )

                continue

            if response.is_success:
                return self._parse_response(response)

            error = self._build_api_error(response)

            if (
                response.status_code
                not in RETRYABLE_STATUS_CODES
                or attempt == total_attempts - 1
            ):
                raise error

            retry_after = self._parse_retry_after(
                response
            )

            delay = self._get_retry_delay(
                attempt,
                retry_after,
            )

            # Do not retry earlier than requested by TMDB.
            # Stop instead of blocking for excessive periods.
            if delay > MAX_RETRY_WAIT:
                raise error

            time.sleep(delay)

        raise TMDBConnectionError(
            "TMDB request attempts exhausted."
        )

    # ========================================================
    # 09. MOVIE DETAILS
    # ========================================================

    def get_movie_details(
        self,
        movie_id: int,
        language: str | None = None,
    ) -> dict:
        """Retrieve detailed movie metadata."""

        self._validate_movie_id(movie_id)

        language = (
            self.config.language
            if language is None
            else language
        )

        self._validate_language(language)

        return self._request(
            f"/movie/{movie_id}",
            params={"language": language},
        )

    # ========================================================
    # 10. MOVIE CREDITS
    # ========================================================

    def get_movie_credits(
        self,
        movie_id: int,
        language: str | None = None,
    ) -> dict:
        """Retrieve cast and crew information."""

        self._validate_movie_id(movie_id)

        language = (
            self.config.language
            if language is None
            else language
        )

        self._validate_language(language)

        return self._request(
            f"/movie/{movie_id}/credits",
            params={"language": language},
        )

    # ========================================================
    # 11. MOVIE VIDEOS
    # ========================================================

    def get_movie_videos(
        self,
        movie_id: int,
        language: str | None = None,
    ) -> dict:
        """Retrieve trailers and other movie videos."""

        self._validate_movie_id(movie_id)

        language = (
            self.config.language
            if language is None
            else language
        )

        self._validate_language(language)

        return self._request(
            f"/movie/{movie_id}/videos",
            params={"language": language},
        )

    # ========================================================
    # 12. COMPLETE MOVIE METADATA
    # ========================================================

    def get_movie_metadata(
        self,
        movie_id: int,
        language: str | None = None,
    ) -> dict:
        """Retrieve movie details, credits and videos together."""

        self._validate_movie_id(movie_id)

        language = (
            self.config.language
            if language is None
            else language
        )

        self._validate_language(language)

        return self._request(
            f"/movie/{movie_id}",
            params={
                "language": language,
                "append_to_response": "credits,videos",
            },
        )

    # ========================================================
    # 13. API CONFIGURATION
    # ========================================================

    def get_api_configuration(self) -> dict:
        """Retrieve TMDB system configuration."""

        return self._request("/configuration")