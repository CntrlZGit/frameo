
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Configuration management for the Gemini API integration."""

import math
import os

from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

API_KEY_ENV_VARIABLE = "GEMINI_API_KEY"

DEFAULT_MODEL = "gemini-3.5-flash-lite"

DEFAULT_TEMPERATURE = 0.3

DEFAULT_MAX_OUTPUT_TOKENS = 1024

DEFAULT_TIMEOUT = 30.0

DEFAULT_MAX_RETRIES = 2

DEFAULT_RETRY_DELAY = 2.0

DEFAULT_LANGUAGE = "es-ES"


# ============================================================
# 02. GEMINI CONFIGURATION MODEL
# ============================================================

@dataclass(frozen=True, slots=True)
class GeminiConfig:
    """Represent immutable Gemini API configuration."""

    api_key: str = field(repr=False)

    model: str = DEFAULT_MODEL

    temperature: float = DEFAULT_TEMPERATURE

    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS

    timeout: float = DEFAULT_TIMEOUT

    max_retries: int = DEFAULT_MAX_RETRIES

    retry_delay: float = DEFAULT_RETRY_DELAY

    language: str = DEFAULT_LANGUAGE

    # ========================================================
    # 03. CONFIGURATION VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate all configuration parameters."""

        self._validate_api_key()

        self._validate_model()

        self._validate_temperature()

        self._validate_max_output_tokens()

        self._validate_timeout()

        self._validate_max_retries()

        self._validate_retry_delay()

        self._validate_language()

    # ========================================================
    # 04. API KEY VALIDATION
    # ========================================================

    def _validate_api_key(self) -> None:
        """Validate the Gemini authentication credential."""

        if (
            not isinstance(self.api_key, str)
            or not self.api_key
            or any(
                character.isspace()
                for character in self.api_key
            )
        ):
            raise ValueError(
                "A valid Gemini API key is required."
            )

        placeholders = {
            "your_gemini_api_key_here",
            "your_api_key_here",
            "your_api_key",
        }

        if self.api_key.casefold() in placeholders:
            raise ValueError(
                "Replace the placeholder with a valid Gemini API key."
            )

    # ========================================================
    # 05. MODEL VALIDATION
    # ========================================================

    def _validate_model(self) -> None:
        """Validate the configured model identifier."""

        if (
            not isinstance(self.model, str)
            or not self.model
            or any(
                character.isspace()
                for character in self.model
            )
        ):
            raise ValueError(
                "Gemini model must be a nonempty identifier."
            )

    # ========================================================
    # 06. NUMERIC VALIDATION
    # ========================================================

    @staticmethod
    def _is_finite_number(value: object) -> bool:
        """Check whether a value is a finite real number."""

        if type(value) not in (int, float):
            return False

        try:
            return math.isfinite(value)

        except (TypeError, ValueError, OverflowError):
            return False

    # ========================================================
    # 07. TEMPERATURE VALIDATION
    # ========================================================

    def _validate_temperature(self) -> None:
        """Validate the generation temperature."""

        if (
            not self._is_finite_number(self.temperature)
            or not 0.0 <= self.temperature <= 2.0
        ):
            raise ValueError(
                "Temperature must be between 0.0 and 2.0."
            )

    # ========================================================
    # 08. TOKEN LIMIT VALIDATION
    # ========================================================

    def _validate_max_output_tokens(self) -> None:
        """Validate the maximum generation token count."""

        if (
            type(self.max_output_tokens) is not int
            or self.max_output_tokens <= 0
        ):
            raise ValueError(
                "Maximum output tokens must be a positive integer."
            )

    # ========================================================
    # 09. TIMEOUT VALIDATION
    # ========================================================

    def _validate_timeout(self) -> None:
        """Validate the request timeout in seconds."""

        if (
            not self._is_finite_number(self.timeout)
            or self.timeout <= 0
        ):
            raise ValueError(
                "Timeout must be a finite positive number."
            )

    # ========================================================
    # 10. RETRY VALIDATION
    # ========================================================

    def _validate_max_retries(self) -> None:
        """Validate the maximum number of retries."""

        if (
            type(self.max_retries) is not int
            or self.max_retries < 0
        ):
            raise ValueError(
                "Maximum retries must be a nonnegative integer."
            )

    def _validate_retry_delay(self) -> None:
        """Validate the initial retry delay in seconds."""

        if (
            not self._is_finite_number(self.retry_delay)
            or self.retry_delay < 0
        ):
            raise ValueError(
                "Retry delay must be a finite nonnegative number."
            )

    # ========================================================
    # 11. LANGUAGE VALIDATION
    # ========================================================

    def _validate_language(self) -> None:
        """Validate the preferred response language."""

        if (
            not isinstance(self.language, str)
            or not self.language.strip()
        ):
            raise ValueError(
                "Language must be a nonempty string."
            )


# ============================================================
# 12. ENVIRONMENT CONFIGURATION LOADER
# ============================================================

def load_gemini_config(
    env_path: str | Path | None = None,
) -> GeminiConfig:
    """Load Gemini configuration from environment variables."""

    dotenv_path = (
        Path.cwd() / ".env"
        if env_path is None
        else Path(env_path)
    )

    # Explicit paths prevent dotenv discovery failures
    # when Python is executed through standard input.
    load_dotenv(
        dotenv_path=dotenv_path,
        override=False,
    )

    api_key = os.getenv(
        API_KEY_ENV_VARIABLE
    )

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is missing. "
            "Configure it in your environment or .env file."
        )

    return GeminiConfig(
        api_key=api_key.strip(),
    )
