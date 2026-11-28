
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Low-level client for the Gemini API integration."""

import json
import math
import time

from frameo.integrations.quota import (
    ProviderQuotaManager,
    ProviderQuotaExceededError,
    ProviderQuotaStorageError,
)

from typing import Any

import httpx
import httpx2

from google import genai
from google.genai import errors, types

from frameo.integrations.gemini.config import (
    GeminiConfig,
    load_gemini_config,
)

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
# 01. CLIENT CONSTANTS
# ============================================================

MAX_RETRY_DELAY = 60.0

RETRYABLE_SERVER_STATUS_CODES = {
    500,
    502,
    503,
    504,
}

BLOCKED_FINISH_REASONS = {
    "SAFETY",
    "RECITATION",
    "BLOCKLIST",
    "PROHIBITED_CONTENT",
    "SPII",
    "IMAGE_SAFETY",
    "IMAGE_PROHIBITED_CONTENT",
    "MODEL_ARMOR",
}

TIMEOUT_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx2.TimeoutException,
    TimeoutError,
)

CONNECTION_EXCEPTIONS = (
    httpx.RequestError,
    httpx2.RequestError,
    ConnectionError,
)


# ============================================================
# 02. GEMINI CLIENT
# ============================================================

class GeminiClient:
    """Provide controlled access to Gemini generation services."""

    def __init__(
        self,
        config: GeminiConfig | None = None,
        sdk_client: Any | None = None,
        quota_manager: ProviderQuotaManager | None = None,
    ) -> None:
        """Initialize configuration and the underlying SDK client."""

        try:
            self.config = (
                load_gemini_config()
                if config is None
                else config
            )

            if not isinstance(self.config, GeminiConfig):
                raise ValueError(
                    "Invalid Gemini configuration."
                )

        except (ValueError, TypeError, OSError):
            raise GeminiConfigurationError(
                "Unable to initialize Gemini configuration."
            ) from None

        self._closed = False

        self._quota_manager = quota_manager

        self._owns_client = sdk_client is None

        self._request_count = 0

        self._successful_requests = 0

        self._failed_requests = 0

        self._input_tokens = 0

        self._output_tokens = 0

        self._total_tokens = 0

        self._last_usage = None

        if sdk_client is not None:
            self._client = sdk_client

        else:
            self._client = self._create_sdk_client()

    # ========================================================
    # 03. SDK INITIALIZATION
    # ========================================================

    def _create_sdk_client(self) -> Any:
        """Create the official Gemini SDK client."""

        try:
            return genai.Client(
                api_key=self.config.api_key,
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=max(
                        1,
                        math.ceil(
                            self.config.timeout * 1000
                        ),
                    ),
                    retry_options=types.HttpRetryOptions(
                        attempts=1,
                    ),
                ),
            )

        except (ValueError, TypeError, OverflowError):
            raise GeminiConfigurationError(
                "Unable to initialize the Gemini SDK."
            ) from None

    # ========================================================
    # 04. CLIENT LIFECYCLE
    # ========================================================

    @property
    def is_closed(self) -> bool:
        """Return whether the client has been closed."""

        return self._closed

    def _ensure_open(self) -> None:
        """Prevent requests through a closed client."""

        if self._closed:
            raise GeminiConnectionError(
                "The Gemini client is closed."
            )

    def close(self) -> None:
        """Close resources owned by this client."""

        if self._closed:
            return

        try:
            if self._owns_client:
                self._client.close()

        finally:
            self._closed = True

    def __enter__(self) -> "GeminiClient":
        """Enter the client context."""

        self._ensure_open()

        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        """Release client resources."""

        self.close()

    # ========================================================
    # 05. INPUT VALIDATION
    # ========================================================

    @staticmethod
    def _validate_prompt(prompt: str) -> str:
        """Validate and normalize a generation prompt."""

        if (
            not isinstance(prompt, str)
            or not prompt.strip()
        ):
            raise ValueError(
                "Prompt must be a nonempty string."
            )

        return prompt.strip()

    @staticmethod
    def _validate_system_instruction(
        system_instruction: str | None,
    ) -> str | None:
        """Validate an optional system instruction."""

        if system_instruction is None:
            return None

        if (
            not isinstance(system_instruction, str)
            or not system_instruction.strip()
        ):
            raise ValueError(
                "System instruction must be a nonempty string."
            )

        return system_instruction.strip()

    def _resolve_temperature(
        self,
        temperature: float | None,
    ) -> float:
        """Resolve and validate the generation temperature."""

        value = (
            self.config.temperature
            if temperature is None
            else temperature
        )

        if type(value) not in (int, float):
            raise ValueError(
                "Temperature must be a real number."
            )

        if not 0.0 <= value <= 2.0:
            raise ValueError(
                "Temperature must be between 0.0 and 2.0."
            )

        return float(value)

    def _resolve_max_output_tokens(
        self,
        max_output_tokens: int | None,
    ) -> int:
        """Resolve and validate the output token budget."""

        value = (
            self.config.max_output_tokens
            if max_output_tokens is None
            else max_output_tokens
        )

        if (
            type(value) is not int
            or value <= 0
        ):
            raise ValueError(
                "Maximum output tokens must be a positive integer."
            )

        if value > self.config.max_output_tokens:
            raise ValueError(
                "Requested output tokens exceed the configured limit."
            )

        return value

    # ========================================================
    # 06. GENERATION CONFIGURATION
    # ========================================================

    def _build_generation_config(
        self,
        system_instruction: str | None,
        temperature: float | None,
        max_output_tokens: int | None,
        response_mime_type: str,
        response_schema: Any | None = None,
    ) -> types.GenerateContentConfig:
        """Build validated SDK generation parameters."""

        instruction = self._validate_system_instruction(
            system_instruction
        )

        resolved_temperature = self._resolve_temperature(
            temperature
        )

        resolved_tokens = self._resolve_max_output_tokens(
            max_output_tokens
        )

        parameters = {
            "temperature": resolved_temperature,
            "max_output_tokens": resolved_tokens,
            "candidate_count": 1,
            "response_mime_type": response_mime_type,
        }

        if instruction is not None:
            parameters["system_instruction"] = instruction

        if response_schema is not None:
            parameters["response_schema"] = response_schema

        try:
            return types.GenerateContentConfig(
                **parameters
            )

        except (ValueError, TypeError, OverflowError):
            raise GeminiConfigurationError(
                "Invalid generation configuration."
            ) from None

    # ========================================================
    # 07. API ERROR INFORMATION
    # ========================================================

    @staticmethod
    def _get_status_code(
        error: errors.APIError,
    ) -> int | None:
        """Extract a valid HTTP status code."""

        code = getattr(error, "code", None)

        if type(code) is int:
            return code

        return None

    @staticmethod
    def _parse_retry_after(
        value: Any,
    ) -> float | None:
        """Parse a numeric retry interval in seconds."""

        if isinstance(value, bool):
            return None

        try:
            delay = float(value)

        except (TypeError, ValueError, OverflowError):
            return None

        if not math.isfinite(delay) or delay < 0:
            return None

        return delay

    def _extract_retry_after(
        self,
        error: errors.APIError,
    ) -> float | None:
        """Extract retry information from an API error."""

        response = getattr(
            error,
            "response",
            None,
        )

        headers = getattr(
            response,
            "headers",
            None,
        )

        if headers is not None:
            delay = self._parse_retry_after(
                headers.get("Retry-After")
            )

            if delay is not None:
                return delay

        details = getattr(
            error,
            "details",
            None,
        )

        if not isinstance(details, dict):
            return None

        payload = details.get(
            "error",
            details,
        )

        if not isinstance(payload, dict):
            return None

        entries = payload.get(
            "details",
            [],
        )

        if not isinstance(entries, list):
            return None

        for entry in entries:

            if not isinstance(entry, dict):
                continue

            retry_delay = entry.get("retryDelay")

            if (
                isinstance(retry_delay, str)
                and retry_delay.endswith("s")
            ):
                return self._parse_retry_after(
                    retry_delay[:-1]
                )

        return None

    @staticmethod
    def _is_daily_quota_error(
        error: errors.APIError,
    ) -> bool:
        """Detect explicit daily quota information."""

        details = getattr(
            error,
            "details",
            None,
        )

        if not isinstance(details, dict):
            return False

        payload = details.get(
            "error",
            details,
        )

        if not isinstance(payload, dict):
            return False

        entries = payload.get(
            "details",
            [],
        )

        if not isinstance(entries, list):
            return False

        for entry in entries:

            if not isinstance(entry, dict):
                continue

            violations = entry.get(
                "violations",
                [],
            )

            if not isinstance(violations, list):
                continue

            for violation in violations:

                if not isinstance(violation, dict):
                    continue

                quota_id = violation.get(
                    "quotaId",
                    "",
                )

                quota_metric = violation.get(
                    "quotaMetric",
                    "",
                )

                quota_information = (
                    f"{quota_id} {quota_metric}"
                ).casefold()

                daily_markers = (
                    "perday",
                    "per_day",
                    "daily",
                    "per day",
                )

                if any(
                    marker in quota_information
                    for marker in daily_markers
                ):
                    return True

        return False

    # ========================================================
    # 08. API ERROR TRANSLATION
    # ========================================================

    def _translate_api_error(
        self,
        error: errors.APIError,
    ) -> GeminiError:
        """Translate SDK errors into sanitized domain exceptions."""

        status_code = self._get_status_code(error)

        if status_code in (401, 403):
            return GeminiAuthenticationError(
                "Gemini authentication or authorization failed.",
                status_code=status_code,
            )

        if status_code in (400, 422):
            return GeminiInvalidRequestError(
                "Gemini rejected the generation request.",
                status_code=status_code,
            )

        if status_code == 404:
            return GeminiModelNotFoundError(
                "The configured Gemini model is unavailable.",
                status_code=status_code,
            )

        if status_code == 408:
            return GeminiTimeoutError(
                "The Gemini request timed out."
            )

        if status_code == 429:

            retry_after = self._extract_retry_after(
                error
            )

            if self._is_daily_quota_error(error):
                return GeminiQuotaExceededError(
                    "The Gemini daily usage quota was exceeded.",
                    retry_after=retry_after,
                )

            return GeminiRateLimitError(
                "A Gemini API rate limit was exceeded.",
                retry_after=retry_after,
            )

        if (
            status_code is not None
            and 500 <= status_code <= 599
        ):
            return GeminiServerError(
                "Gemini encountered a server-side error.",
                status_code=status_code,
            )

        return GeminiAPIError(
            "An unexpected Gemini API error occurred.",
            status_code=status_code,
        )

    # ========================================================
    # 09. RETRY MANAGEMENT
    # ========================================================

    @staticmethod
    def _is_retryable(
        error: GeminiError,
    ) -> bool:
        """Determine whether a failed request may be retried."""

        if isinstance(
            error,
            GeminiQuotaExceededError,
        ):
            return False

        if isinstance(
            error,
            (
                GeminiConnectionError,
                GeminiRateLimitError,
            ),
        ):
            return True

        if isinstance(error, GeminiServerError):
            return (
                error.status_code
                in RETRYABLE_SERVER_STATUS_CODES
            )

        return False

    def _get_retry_delay(
        self,
        attempt: int,
        error: GeminiError,
    ) -> float | None:
        """Calculate a bounded exponential retry delay."""

        if self.config.retry_delay == 0:
            delay = 0.0

        else:
            delay = min(
                MAX_RETRY_DELAY,
                self.config.retry_delay,
            )

            for _ in range(attempt):

                delay = min(
                    MAX_RETRY_DELAY,
                    delay * 2,
                )

                if delay >= MAX_RETRY_DELAY:
                    break

        if isinstance(error, GeminiRateLimitError):

            retry_after = error.retry_after

            if retry_after is not None:

                if retry_after > MAX_RETRY_DELAY:
                    return None

                delay = max(
                    delay,
                    retry_after,
                )

        return delay

    # ========================================================
    # 10. TOKEN USAGE TRACKING
    # ========================================================

    @staticmethod
    def _normalize_token_count(
        value: Any,
    ) -> int:
        """Normalize a token count to a nonnegative integer."""

        if (
            type(value) is int
            and value >= 0
        ):
            return value

        return 0

    def _record_usage(
        self,
        response: Any,
    ) -> None:
        """Record token consumption reported by Gemini."""

        usage = getattr(
            response,
            "usage_metadata",
            None,
        )

        self._last_usage = None

        if usage is None:
            return

        input_tokens = self._normalize_token_count(
            getattr(
                usage,
                "prompt_token_count",
                None,
            )
        )

        output_tokens = self._normalize_token_count(
            getattr(
                usage,
                "candidates_token_count",
                None,
            )
        )

        total_tokens = self._normalize_token_count(
            getattr(
                usage,
                "total_token_count",
                None,
            )
        )

        if total_tokens == 0:
            total_tokens = (
                input_tokens + output_tokens
            )

        self._input_tokens += input_tokens

        self._output_tokens += output_tokens

        self._total_tokens += total_tokens

        self._last_usage = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
        }

    def get_last_usage(
        self,
    ) -> dict[str, int] | None:
        """Return token usage for the latest received response."""

        if self._last_usage is None:
            return None

        return self._last_usage.copy()

    def get_usage_stats(
        self,
    ) -> dict[str, int]:
        """Return cumulative client-level usage statistics."""

        return {
            "request_count": self._request_count,
            "successful_requests": self._successful_requests,
            "failed_requests": self._failed_requests,
            "input_tokens": self._input_tokens,
            "output_tokens": self._output_tokens,
            "total_tokens": self._total_tokens,
        }

    # ========================================================
    # 11. RESPONSE VALIDATION
    # ========================================================

    @staticmethod
    def _normalize_reason(
        value: Any,
    ) -> str:
        """Normalize an SDK enum or textual response reason."""

        if value is None:
            return ""

        raw_value = getattr(
            value,
            "value",
            value,
        )

        if not isinstance(raw_value, str):
            return ""

        return raw_value.strip().upper()

    def _validate_response(
        self,
        response: Any,
    ) -> str:
        """Validate a Gemini response and extract usable text."""

        if response is None:
            raise GeminiEmptyResponseError(
                "Gemini returned no response."
            )

        feedback = getattr(
            response,
            "prompt_feedback",
            None,
        )

        block_reason = self._normalize_reason(
            getattr(
                feedback,
                "block_reason",
                None,
            )
        )

        if block_reason not in (
            "",
            "UNSPECIFIED",
            "BLOCK_REASON_UNSPECIFIED",
        ):
            raise GeminiContentBlockedError(
                "Gemini blocked the supplied prompt.",
                reason=block_reason,
            )

        candidates = getattr(
            response,
            "candidates",
            None,
        )

        if not candidates:
            raise GeminiEmptyResponseError(
                "Gemini returned no generation candidates."
            )

        candidate = candidates[0]

        finish_reason = self._normalize_reason(
            getattr(
                candidate,
                "finish_reason",
                None,
            )
        )

        if finish_reason in BLOCKED_FINISH_REASONS:
            raise GeminiContentBlockedError(
                "Gemini blocked the generated content.",
                reason=finish_reason,
            )

        if finish_reason == "MAX_TOKENS":
            raise GeminiTruncatedResponseError(
                "Gemini reached the output token limit."
            )

        if finish_reason != "STOP":
            raise GeminiResponseError(
                "Gemini did not complete generation normally."
            )

        try:
            text = response.text

        except (AttributeError, TypeError, ValueError):
            raise GeminiResponseError(
                "Unable to extract Gemini response text."
            ) from None

        if (
            not isinstance(text, str)
            or not text.strip()
        ):
            raise GeminiEmptyResponseError(
                "Gemini returned no usable text."
            )

        return text.strip()

    # ========================================================
    # 12. REQUEST EXECUTION
    # ========================================================

    def _execute_generation(
        self,
        prompt: str,
        generation_config: types.GenerateContentConfig,
    ) -> str:
        """Execute generation with controlled retry behavior."""

        self._ensure_open()

        self._last_usage = None

        total_attempts = (
            self.config.max_retries + 1
        )

        for attempt in range(total_attempts):

            if self._quota_manager is not None:

                try:

                    self._quota_manager.require_request(
                        "gemini"
                    )

                except ProviderQuotaExceededError as error:

                    raise GeminiQuotaExceededError(
                        "The local Gemini request quota has been exhausted.",
                        status_code=429,
                        retry_after=error.retry_after,
                    ) from None

                except ProviderQuotaStorageError:

                    raise GeminiConnectionError(
                        "Gemini quota storage is unavailable."
                    ) from None

            self._request_count += 1

            try:

                response = (
                    self._client.models.generate_content(
                        model=self.config.model,
                        contents=prompt,
                        config=generation_config,
                    )
                )

                self._record_usage(response)

                text = self._validate_response(
                    response
                )

            except errors.APIError as error:

                failure = self._translate_api_error(
                    error
                )

            except TIMEOUT_EXCEPTIONS:

                failure = GeminiTimeoutError(
                    "The Gemini request timed out."
                )

            except CONNECTION_EXCEPTIONS:

                failure = GeminiConnectionError(
                    "Unable to communicate with Gemini."
                )

            except GeminiError as error:

                failure = error

            except Exception:

                self._failed_requests += 1

                raise

            else:

                self._successful_requests += 1

                return text

            self._failed_requests += 1

            if (
                attempt >= total_attempts - 1
                or not self._is_retryable(failure)
            ):
                raise failure from None

            retry_delay = self._get_retry_delay(
                attempt,
                failure,
            )

            if retry_delay is None:
                raise failure from None

            if retry_delay > 0:
                time.sleep(retry_delay)

        raise GeminiAPIError(
            "Gemini generation attempts were exhausted."
        )

    # ========================================================
    # 13. TEXT GENERATION
    # ========================================================

    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> str:
        """Generate and return validated plain text."""

        self._ensure_open()

        normalized_prompt = self._validate_prompt(
            prompt
        )

        generation_config = self._build_generation_config(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="text/plain",
        )

        return self._execute_generation(
            normalized_prompt,
            generation_config,
        )

    # ========================================================
    # 14. JSON VALIDATION
    # ========================================================

    @staticmethod
    def _reject_json_constant(
        value: str,
    ) -> None:
        """Reject nonstandard JSON numeric constants."""

        raise ValueError(
            "Invalid JSON numeric constant."
        )

    @staticmethod
    def _parse_json_float(
        value: str,
    ) -> float:
        """Reject nonfinite JSON floating-point values."""

        number = float(value)

        if not math.isfinite(number):
            raise ValueError(
                "Invalid JSON floating-point value."
            )

        return number

    @staticmethod
    def _reject_duplicate_keys(
        pairs: list[tuple[str, Any]],
    ) -> dict[str, Any]:
        """Reject duplicated keys in generated JSON objects."""

        result = {}

        for key, value in pairs:

            if key in result:
                raise ValueError(
                    "Duplicate JSON object key."
                )

            result[key] = value

        return result

    def _parse_json_response(
        self,
        text: str,
    ) -> dict[str, Any] | list[Any]:
        """Parse a strict JSON object or array."""

        try:

            result = json.loads(
                text,
                parse_constant=self._reject_json_constant,
                parse_float=self._parse_json_float,
                object_pairs_hook=self._reject_duplicate_keys,
            )

        except (
            ValueError,
            TypeError,
            RecursionError,
            OverflowError,
        ):
            raise GeminiStructuredResponseError(
                "Gemini returned invalid JSON."
            ) from None

        if not isinstance(result, (dict, list)):
            raise GeminiStructuredResponseError(
                "Gemini JSON must contain an object or array."
            )

        return result

    # ========================================================
    # 15. STRUCTURED JSON GENERATION
    # ========================================================

    def generate_json(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        response_schema: Any | None = None,
    ) -> dict[str, Any] | list[Any]:
        """Generate and parse a structured JSON response."""

        self._ensure_open()

        normalized_prompt = self._validate_prompt(
            prompt
        )

        generation_config = self._build_generation_config(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        text = self._execute_generation(
            normalized_prompt,
            generation_config,
        )

        return self._parse_json_response(text)
