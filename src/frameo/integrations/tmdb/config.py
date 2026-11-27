# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Configuration settings for the TMDB API integration."""

import math
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE_URL = "https://image.tmdb.org/t/p"

DEFAULT_LANGUAGE = "en-US"
DEFAULT_TIMEOUT = 15.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_DELAY = 1.0

TOKEN_ENV_VARIABLE = "TMDB_READ_ACCESS_TOKEN"


# ============================================================
# 02. CONFIGURATION MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBConfig:
    """Store validated TMDB API configuration."""

    read_access_token: str = field(repr=False)

    language: str = DEFAULT_LANGUAGE
    timeout: float = DEFAULT_TIMEOUT
    max_retries: int = DEFAULT_MAX_RETRIES
    retry_delay: float = DEFAULT_RETRY_DELAY

    @property
    def base_url(self) -> str:
        """Return the official TMDB API base URL."""

        return TMDB_BASE_URL

    @property
    def image_base_url(self) -> str:
        """Return the TMDB image base URL."""

        return TMDB_IMAGE_BASE_URL

    def __post_init__(self):
        """Validate configuration values."""

        if (
            not isinstance(self.read_access_token, str)
            or not self.read_access_token.strip()
            or any(
                character.isspace()
                for character in self.read_access_token
            )
        ):
            raise ValueError(
                "A valid TMDB read access token is required."
            )

        if self.read_access_token.lower() in {
            "your_token_here",
            "your_tmdb_read_access_token_here",
        }:
            raise ValueError(
                "Replace the placeholder with a valid TMDB token."
            )

        if (
            not isinstance(self.language, str)
            or not self.language.strip()
        ):
            raise ValueError(
                "Language must be a nonempty string."
            )

        if (
            isinstance(self.timeout, bool)
            or not isinstance(self.timeout, (int, float))
            or not math.isfinite(self.timeout)
            or self.timeout <= 0
        ):
            raise ValueError(
                "Timeout must be a finite positive number."
            )

        if (
            type(self.max_retries) is not int
            or self.max_retries < 0
        ):
            raise ValueError(
                "Maximum retries must be a nonnegative integer."
            )

        if (
            isinstance(self.retry_delay, bool)
            or not isinstance(self.retry_delay, (int, float))
            or not math.isfinite(self.retry_delay)
            or self.retry_delay < 0
        ):
            raise ValueError(
                "Retry delay must be a finite nonnegative number."
            )

    def get_headers(self) -> dict[str, str]:
        """Build authentication headers for TMDB requests."""

        return {
            "Authorization": (
                f"Bearer {self.read_access_token}"
            ),
            "Accept": "application/json",
        }


# ============================================================
# 03. ENVIRONMENT CONFIGURATION LOADING
# ============================================================

def load_tmdb_config() -> TMDBConfig:
    """Load TMDB configuration from environment variables."""

    load_dotenv(override=False)

    token = os.getenv(TOKEN_ENV_VARIABLE)

    if not token:
        raise ValueError(
            "TMDB_READ_ACCESS_TOKEN is missing. "
            "Configure it in your environment or .env file."
        )

    return TMDBConfig(
        read_access_token=token.strip(),
    )