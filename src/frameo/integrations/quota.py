
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Persistent quota protection for external API providers."""

import logging
import math
import sqlite3

from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import time
from typing import Callable


# ============================================================
# 01. MODULE CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

DEFAULT_QUOTA_PATH = Path(
    "data/processed/provider_quota.db"
)

SECONDS_PER_MINUTE = 60
SECONDS_PER_DAY = 86400

SQLITE_TIMEOUT = 5.0

SUPPORTED_PROVIDERS = frozenset({
    "gemini",
    "tmdb",
})


# ============================================================
# 02. QUOTA EXCEPTIONS
# ============================================================

class ProviderQuotaError(Exception):
    """Base exception for provider quota protection."""


class ProviderQuotaStorageError(ProviderQuotaError):
    """Raised when persistent quota storage is unavailable."""


class ProviderQuotaExceededError(ProviderQuotaError):
    """Raised when an external request exceeds its local budget."""

    def __init__(
        self,
        provider: str,
        retry_after: int,
        window: str,
    ):
        super().__init__(
            f"Local request quota exceeded for {provider}."
        )

        self.provider = provider
        self.retry_after = retry_after
        self.window = window


# ============================================================
# 03. QUOTA POLICIES
# ============================================================

@dataclass(frozen=True, slots=True)
class ProviderQuotaPolicy:
    """Define provider request limits."""

    requests_per_minute: int
    requests_per_day: int

    def __post_init__(self):

        for value in (
            self.requests_per_minute,
            self.requests_per_day,
        ):

            if type(value) is not int or value <= 0:
                raise ValueError(
                    "Quota limits must be positive integers."
                )

        if self.requests_per_minute > self.requests_per_day:
            raise ValueError(
                "Minute quota cannot exceed daily quota."
            )


DEFAULT_PROVIDER_POLICIES = {
    "gemini": ProviderQuotaPolicy(
        requests_per_minute=10,
        requests_per_day=200,
    ),
    "tmdb": ProviderQuotaPolicy(
        requests_per_minute=20,
        requests_per_day=1000,
    ),
}


# ============================================================
# 04. QUOTA DECISIONS
# ============================================================

@dataclass(frozen=True, slots=True)
class ProviderQuotaDecision:
    """Represent the result of a quota reservation."""

    provider: str
    allowed: bool
    remaining_minute: int
    remaining_day: int
    retry_after: int | None = None
    exceeded_window: str | None = None


# ============================================================
# 05. PERSISTENT QUOTA MANAGER
# ============================================================

class ProviderQuotaManager:
    """Manage persistent, atomic external request reservations."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_QUOTA_PATH,
        policies: dict[str, ProviderQuotaPolicy] | None = None,
        clock: Callable[[], float] = time,
    ):

        self.database_path = (
            Path(database_path)
            .expanduser()
            .resolve()
        )

        if self.database_path.suffix.lower() not in {
            ".db",
            ".sqlite",
            ".sqlite3",
        }:
            raise ValueError(
                "Invalid quota database extension."
            )

        self.policies = dict(
            DEFAULT_PROVIDER_POLICIES
            if policies is None
            else policies
        )

        if not self.policies:
            raise ValueError(
                "At least one provider policy is required."
            )

        for provider, policy in self.policies.items():

            if provider not in SUPPORTED_PROVIDERS:
                raise ValueError(
                    "Unsupported quota provider."
                )

            if not isinstance(policy, ProviderQuotaPolicy):
                raise ValueError(
                    "Invalid provider quota policy."
                )

        if not callable(clock):
            raise ValueError(
                "Quota clock must be callable."
            )

        self._clock = clock

        self._initialize_database()

    # --------------------------------------------------------
    # 05.01. DATABASE CONNECTION
    # --------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        """Open a quota database connection."""

        return sqlite3.connect(
            self.database_path,
            timeout=SQLITE_TIMEOUT,
            isolation_level=None,
        )

    # --------------------------------------------------------
    # 05.02. DATABASE INITIALIZATION
    # --------------------------------------------------------

    def _initialize_database(self) -> None:
        """Initialize the persistent quota storage."""

        try:

            self.database_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with closing(self._connect()) as connection:

                connection.execute(
                    "PRAGMA journal_mode = WAL"
                )

                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS provider_requests (
                        request_id INTEGER PRIMARY KEY,
                        provider TEXT NOT NULL,
                        requested_at REAL NOT NULL
                            CHECK (requested_at >= 0),
                        CHECK (provider IN ('gemini', 'tmdb'))
                    )
                    """
                )

                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                        idx_provider_requests_timestamp
                    ON provider_requests (
                        provider,
                        requested_at
                    )
                    """
                )

                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                        idx_provider_requests_expiration
                    ON provider_requests (requested_at)
                    """
                )

        except (sqlite3.Error, OSError):

            logger.error(
                "Provider quota storage initialization failed."
            )

            raise ProviderQuotaStorageError(
                "Unable to initialize provider quota storage."
            ) from None

    # --------------------------------------------------------
    # 05.03. ATOMIC TRANSACTIONS
    # --------------------------------------------------------

    @contextmanager
    def _transaction(self):
        """Execute an atomic quota database transaction."""

        try:

            with closing(self._connect()) as connection:

                connection.execute("BEGIN IMMEDIATE")

                try:

                    yield connection

                    connection.commit()

                except BaseException:

                    connection.rollback()

                    raise

        except (sqlite3.Error, OSError):

            logger.error(
                "Provider quota storage operation failed."
            )

            raise ProviderQuotaStorageError(
                "Provider quota storage is unavailable."
            ) from None

    # --------------------------------------------------------
    # 05.04. INPUT VALIDATION
    # --------------------------------------------------------

    def _validate_provider(
        self,
        provider: str,
    ) -> ProviderQuotaPolicy:
        """Validate a provider and return its quota policy."""

        if (
            not isinstance(provider, str)
            or provider not in self.policies
        ):
            raise ValueError(
                "Unknown quota provider."
            )

        return self.policies[provider]

    def _get_current_time(self) -> float:
        """Return a valid persistent Unix timestamp."""

        value = self._clock()

        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or value < 0
        ):
            raise ProviderQuotaStorageError(
                "Invalid quota clock value."
            )

        return float(value)

    # --------------------------------------------------------
    # 05.05. EXPIRED REQUEST CLEANUP
    # --------------------------------------------------------

    @staticmethod
    def _delete_expired(
        connection: sqlite3.Connection,
        now: float,
    ) -> int:
        """Remove reservations outside the daily window."""

        cursor = connection.execute(
            """
            DELETE FROM provider_requests
            WHERE requested_at <= ?
            """,
            (now - SECONDS_PER_DAY,),
        )

        return cursor.rowcount

    # --------------------------------------------------------
    # 05.06. WINDOW QUOTA USAGE
    # --------------------------------------------------------

    @staticmethod
    def _get_window_usage(
        connection: sqlite3.Connection,
        provider: str,
        now: float,
        window_seconds: int,
    ) -> tuple[int, float | None]:
        """Return the request count and oldest active reservation."""

        count, oldest = connection.execute(
            """
            SELECT COUNT(*), MIN(requested_at)
            FROM provider_requests
            WHERE provider = ?
              AND requested_at > ?
            """,
            (
                provider,
                now - window_seconds,
            ),
        ).fetchone()

        return count, oldest

    # --------------------------------------------------------
    # 05.07. RETRY DELAY
    # --------------------------------------------------------

    @staticmethod
    def _calculate_retry_after(
        oldest: float,
        now: float,
        window_seconds: int,
    ) -> int:
        """Calculate the remaining quota window delay."""

        return max(
            1,
            math.ceil(
                oldest + window_seconds - now
            ),
        )

    # --------------------------------------------------------
    # 05.08. ATOMIC QUOTA RESERVATION
    # --------------------------------------------------------

    def reserve(
        self,
        provider: str,
    ) -> ProviderQuotaDecision:
        """Reserve one external request if quota is available."""

        policy = self._validate_provider(provider)

        with self._transaction() as connection:

            now = self._get_current_time()

            self._delete_expired(
                connection,
                now,
            )

            minute_count, minute_oldest = (
                self._get_window_usage(
                    connection,
                    provider,
                    now,
                    SECONDS_PER_MINUTE,
                )
            )

            day_count, day_oldest = (
                self._get_window_usage(
                    connection,
                    provider,
                    now,
                    SECONDS_PER_DAY,
                )
            )

            remaining_minute = max(
                0,
                policy.requests_per_minute - minute_count,
            )

            remaining_day = max(
                0,
                policy.requests_per_day - day_count,
            )

            blocked_windows = {}

            if remaining_minute == 0:

                blocked_windows["minute"] = (
                    self._calculate_retry_after(
                        minute_oldest,
                        now,
                        SECONDS_PER_MINUTE,
                    )
                )

            if remaining_day == 0:

                blocked_windows["day"] = (
                    self._calculate_retry_after(
                        day_oldest,
                        now,
                        SECONDS_PER_DAY,
                    )
                )

            if blocked_windows:

                exceeded_window = max(
                    blocked_windows,
                    key=blocked_windows.get,
                )

                return ProviderQuotaDecision(
                    provider=provider,
                    allowed=False,
                    remaining_minute=remaining_minute,
                    remaining_day=remaining_day,
                    retry_after=blocked_windows[
                        exceeded_window
                    ],
                    exceeded_window=exceeded_window,
                )

            connection.execute(
                """
                INSERT INTO provider_requests (
                    provider,
                    requested_at
                )
                VALUES (?, ?)
                """,
                (provider, now),
            )

            return ProviderQuotaDecision(
                provider=provider,
                allowed=True,
                remaining_minute=remaining_minute - 1,
                remaining_day=remaining_day - 1,
            )

    # --------------------------------------------------------
    # 05.09. REQUIRED QUOTA RESERVATION
    # --------------------------------------------------------

    def require_request(
        self,
        provider: str,
    ) -> ProviderQuotaDecision:
        """Reserve quota or raise a controlled exception."""

        decision = self.reserve(provider)

        if not decision.allowed:

            raise ProviderQuotaExceededError(
                provider=provider,
                retry_after=decision.retry_after or 1,
                window=(
                    decision.exceeded_window
                    or "unknown"
                ),
            )

        return decision

    # --------------------------------------------------------
    # 05.10. PROVIDER STATISTICS
    # --------------------------------------------------------

    def get_stats(
        self,
        provider: str,
    ) -> dict:
        """Return current quota statistics for a provider."""

        policy = self._validate_provider(provider)

        with self._transaction() as connection:

            now = self._get_current_time()

            minute_count, _ = self._get_window_usage(
                connection,
                provider,
                now,
                SECONDS_PER_MINUTE,
            )

            day_count, _ = self._get_window_usage(
                connection,
                provider,
                now,
                SECONDS_PER_DAY,
            )

            return {
                "provider": provider,
                "minute_limit": policy.requests_per_minute,
                "minute_used": minute_count,
                "minute_remaining": max(
                    0,
                    policy.requests_per_minute - minute_count,
                ),
                "day_limit": policy.requests_per_day,
                "day_used": day_count,
                "day_remaining": max(
                    0,
                    policy.requests_per_day - day_count,
                ),
            }

    def get_all_stats(self) -> dict:
        """Return quota statistics for all configured providers."""

        return {
            provider: self.get_stats(provider)
            for provider in sorted(self.policies)
        }

    # --------------------------------------------------------
    # 05.11. MANUAL STORAGE CLEANUP
    # --------------------------------------------------------

    def delete_expired(self) -> int:
        """Remove expired quota reservations."""

        with self._transaction() as connection:

            now = self._get_current_time()

            return self._delete_expired(
                connection,
                now,
            )
