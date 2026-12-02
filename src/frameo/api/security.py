
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Request protection and resource limits for the Frameo API."""

import asyncio
import logging
import secrets

from collections import deque
from dataclasses import dataclass
from math import ceil
from threading import RLock
from time import monotonic

from fastapi import FastAPI

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Receive, Scope, Send

from frameo.api.config import APIConfig
from frameo.api.exceptions import build_error_response
from frameo.users.exceptions import AuthenticationError, UserStorageError


# ============================================================
# 01. SECURITY CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

DEFAULT_MAX_BODY_BYTES = 128 * 1024
DEFAULT_MAX_TRACKED_CLIENTS = 2048

SECONDS_PER_MINUTE = 60
SECONDS_PER_DAY = 86400

SENSITIVE_GROUPS = frozenset({
    "tmdb",
    "gemini",
})

USER_GROUPS = frozenset({
    "user_auth",
    "users",
})

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": (
        "camera=(), microphone=(), geolocation=()"
    ),
}


# ============================================================
# 02. RATE LIMIT POLICIES
# ============================================================

@dataclass(frozen=True, slots=True)
class RateLimitPolicy:
    """Define request capacity within a time window."""

    max_requests: int
    window_seconds: int

    def __post_init__(self):
        if (
            type(self.max_requests) is not int
            or self.max_requests <= 0
        ):
            raise ValueError(
                "Maximum requests must be a positive integer."
            )

        if (
            type(self.window_seconds) is not int
            or self.window_seconds <= 0
        ):
            raise ValueError(
                "Window duration must be a positive integer."
            )


DEFAULT_RATE_LIMITS = {
    "general": RateLimitPolicy(
        120, SECONDS_PER_MINUTE
    ),
    "recommendations": RateLimitPolicy(
        30, SECONDS_PER_MINUTE
    ),
    "tmdb": RateLimitPolicy(
        10, SECONDS_PER_MINUTE
    ),
    "gemini": RateLimitPolicy(
        3, SECONDS_PER_MINUTE
    ),
    "user_auth": RateLimitPolicy(
        10, SECONDS_PER_MINUTE
    ),
    "users": RateLimitPolicy(
        60, SECONDS_PER_MINUTE
    ),
}

DEFAULT_GLOBAL_LIMITS = {
    "gemini": RateLimitPolicy(
        20, SECONDS_PER_DAY
    ),
    "user_auth": RateLimitPolicy(
        30, SECONDS_PER_MINUTE
    ),
}

DEFAULT_CONCURRENCY_LIMITS = {
    "recommendations": 2,
    "tmdb": 2,
    "gemini": 1,
    "user_auth": 1,
    "users": 4,
}


# ============================================================
# 03. SECURITY DECISION
# ============================================================

@dataclass(frozen=True, slots=True)
class SecurityDecision:
    """Represent a request admission decision."""

    allowed: bool
    reason: str | None = None
    retry_after: int | None = None


# ============================================================
# 04. SECURITY RESOURCE MANAGER
# ============================================================

class SecurityManager:
    """Manage process-local request and concurrency limits."""

    def __init__(
        self,
        rate_limits: dict[str, RateLimitPolicy] | None = None,
        global_limits: dict[str, RateLimitPolicy] | None = None,
        concurrency_limits: dict[str, int] | None = None,
        max_tracked_clients: int = DEFAULT_MAX_TRACKED_CLIENTS,
        clock=monotonic,
    ):
        if (
            type(max_tracked_clients) is not int
            or max_tracked_clients <= 0
        ):
            raise ValueError(
                "Maximum tracked clients must be positive."
            )

        self.rate_limits = dict(
            DEFAULT_RATE_LIMITS
            if rate_limits is None
            else rate_limits
        )

        self.global_limits = dict(
            DEFAULT_GLOBAL_LIMITS
            if global_limits is None
            else global_limits
        )

        self.concurrency_limits = dict(
            DEFAULT_CONCURRENCY_LIMITS
            if concurrency_limits is None
            else concurrency_limits
        )

        for policy in (
            *self.rate_limits.values(),
            *self.global_limits.values(),
        ):
            if not isinstance(policy, RateLimitPolicy):
                raise ValueError("Invalid rate limit policy.")

        for limit in self.concurrency_limits.values():
            if type(limit) is not int or limit <= 0:
                raise ValueError("Invalid concurrency limit.")

        self.max_tracked_clients = max_tracked_clients
        self._clock = clock
        self._lock = RLock()

        self._client_requests = {}
        self._global_requests = {}
        self._active_requests = {}

        self._accepted_requests = 0
        self._rejected_requests = 0

    @staticmethod
    def _prune(
        timestamps: deque,
        now: float,
        window_seconds: int,
    ) -> None:
        """Remove timestamps outside the active window."""

        boundary = now - window_seconds

        while timestamps and timestamps[0] <= boundary:
            timestamps.popleft()

    @staticmethod
    def _retry_after(
        timestamps: deque,
        now: float,
        window_seconds: int,
    ) -> int:
        """Calculate the remaining rate limit delay."""

        if not timestamps:
            return 1

        return max(
            1,
            ceil(
                timestamps[0] + window_seconds - now
            ),
        )

    def _cleanup_clients(self, now: float) -> None:
        """Remove inactive client tracking entries."""

        for key, timestamps in list(
            self._client_requests.items()
        ):
            _, group = key

            policy = self.rate_limits.get(group)

            if policy is None:
                del self._client_requests[key]
                continue

            self._prune(
                timestamps,
                now,
                policy.window_seconds,
            )

            if not timestamps:
                del self._client_requests[key]

    def _reject(
        self,
        reason: str,
        retry_after: int,
    ) -> SecurityDecision:
        """Record a rejected request."""

        self._rejected_requests += 1

        return SecurityDecision(
            allowed=False,
            reason=reason,
            retry_after=retry_after,
        )

    def acquire(
        self,
        client_id: str,
        group: str,
    ) -> SecurityDecision:
        """Atomically check and reserve request capacity."""

        with self._lock:
            now = self._clock()

            rate_policy = self.rate_limits.get(group)
            global_policy = self.global_limits.get(group)

            concurrency_limit = (
                self.concurrency_limits.get(group)
            )

            client_key = (client_id, group)

            client_timestamps = None
            global_timestamps = None

            # Check client-specific rate limits.
            if rate_policy is not None:

                client_timestamps = (
                    self._client_requests.get(client_key)
                )

                if client_timestamps is None:

                    if (
                        len(self._client_requests)
                        >= self.max_tracked_clients
                    ):
                        self._cleanup_clients(now)

                    if (
                        len(self._client_requests)
                        >= self.max_tracked_clients
                    ):
                        return self._reject(
                            "client_capacity_exceeded",
                            SECONDS_PER_MINUTE,
                        )

                    client_timestamps = deque()

                self._prune(
                    client_timestamps,
                    now,
                    rate_policy.window_seconds,
                )

                if (
                    len(client_timestamps)
                    >= rate_policy.max_requests
                ):
                    return self._reject(
                        "rate_limit_exceeded",
                        self._retry_after(
                            client_timestamps,
                            now,
                            rate_policy.window_seconds,
                        ),
                    )

            # Check shared operation budgets.
            if global_policy is not None:

                global_timestamps = (
                    self._global_requests.setdefault(
                        group,
                        deque(),
                    )
                )

                self._prune(
                    global_timestamps,
                    now,
                    global_policy.window_seconds,
                )

                if (
                    len(global_timestamps)
                    >= global_policy.max_requests
                ):
                    return self._reject(
                        "operation_budget_exceeded",
                        self._retry_after(
                            global_timestamps,
                            now,
                            global_policy.window_seconds,
                        ),
                    )

            # Check concurrent operation capacity.
            active = self._active_requests.get(
                group,
                0,
            )

            if (
                concurrency_limit is not None
                and active >= concurrency_limit
            ):
                return self._reject(
                    "concurrency_limit_exceeded",
                    1,
                )

            # Reserve capacity only after every check succeeds.
            if client_timestamps is not None:

                client_timestamps.append(now)

                self._client_requests[client_key] = (
                    client_timestamps
                )

            if global_timestamps is not None:
                global_timestamps.append(now)

            self._active_requests[group] = active + 1

            self._accepted_requests += 1

            return SecurityDecision(allowed=True)

    def release(self, group: str) -> None:
        """Release concurrent request capacity."""

        with self._lock:
            active = self._active_requests.get(
                group,
                0,
            )

            if active <= 1:
                self._active_requests.pop(group, None)

            else:
                self._active_requests[group] = active - 1

    def get_stats(self) -> dict:
        """Return aggregate security statistics."""

        with self._lock:
            now = self._clock()

            self._cleanup_clients(now)

            for group, timestamps in (
                self._global_requests.items()
            ):
                policy = self.global_limits[group]

                self._prune(
                    timestamps,
                    now,
                    policy.window_seconds,
                )

            return {
                "accepted_requests": self._accepted_requests,
                "rejected_requests": self._rejected_requests,
                "tracked_clients": len(
                    self._client_requests
                ),
                "active_requests": dict(
                    self._active_requests
                ),
                "global_requests": {
                    group: len(timestamps)
                    for group, timestamps
                    in self._global_requests.items()
                },
            }


# ============================================================
# 05. REQUEST CLASSIFICATION
# ============================================================

def is_user_request(
    path: str,
    api_prefix: str,
) -> bool:
    """Identify user account and personalization routes."""

    user_prefix = f"{api_prefix}/users"

    return (
        path == user_prefix
        or path.startswith(f"{user_prefix}/")
    )


def classify_request(
    path: str,
    method: str,
    api_prefix: str,
) -> str | None:
    """Classify requests by resource consumption."""

    method = method.upper()
    path = path.rstrip("/")

    if method == "OPTIONS":
        return None

    if path in {
        f"{api_prefix}/health",
        f"{api_prefix}/health/live",
        f"{api_prefix}/health/ready",
    }:
        return None

    if is_user_request(path, api_prefix):

        if (method, path) in {
            (
                "POST",
                f"{api_prefix}/users/register",
            ),
            (
                "POST",
                f"{api_prefix}/users/login",
            ),
            (
                "PUT",
                f"{api_prefix}/users/me/password",
            ),
            (
                "DELETE",
                f"{api_prefix}/users/me",
            ),
        }:
            return "user_auth"

        if path == (
            f"{api_prefix}/users/me/recommendations"
        ):
            return "recommendations"

        return "users"

    if path.startswith(
        f"{api_prefix}/recommendations/"
    ):
        return "recommendations"

    if path.startswith(
        f"{api_prefix}/tmdb/movies/"
    ):
        return "tmdb"

    if (
        method == "POST"
        and path.startswith(f"{api_prefix}/gemini/")
    ):
        return "gemini"

    return "general"


# ============================================================
# 06. API ACCESS PROTECTION
# ============================================================

def has_valid_access_token(
    headers: Headers,
    access_token: str | None,
) -> bool:
    """Validate a bearer token using constant-time comparison."""

    if not access_token:
        return False

    authorization = headers.get(
        "authorization",
        "",
    )

    scheme, separator, token = authorization.partition(
        " "
    )

    if (
        not separator
        or scheme.lower() != "bearer"
        or not token
    ):
        return False

    return secrets.compare_digest(
        token.encode("utf-8"),
        access_token.encode("utf-8"),
    )


# ============================================================
# 07. ASGI SECURITY MIDDLEWARE
# ============================================================

class SecurityMiddleware:
    """Protect HTTP requests before endpoint execution."""

    def __init__(
        self,
        app: ASGIApp,
        config: APIConfig,
        manager: SecurityManager,
        access_token: str | None = None,
        max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
    ):
        if (
            type(max_body_bytes) is not int
            or max_body_bytes <= 0
        ):
            raise ValueError(
                "Maximum request body size must be positive."
            )

        self.app = app
        self.config = config
        self.manager = manager
        self.access_token = access_token
        self.max_body_bytes = max_body_bytes

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)

        path = scope.get("path", "")
        method = scope.get("method", "").upper()

        group = classify_request(
            path=path,
            method=method,
            api_prefix=self.config.api_prefix,
        )

        user_request = is_user_request(
            path=path,
            api_prefix=self.config.api_prefix,
        )

        private_response = (
            user_request
            or group in SENSITIVE_GROUPS
            or group in USER_GROUPS
        )

        async def secure_send(message):

            if message["type"] == "http.response.start":

                response_headers = MutableHeaders(
                    scope=message
                )

                for name, value in SECURITY_HEADERS.items():
                    response_headers[name] = value

                if private_response:
                    response_headers["Cache-Control"] = (
                        "no-store"
                    )

            await send(message)

        async def reject(
            status_code,
            code,
            message,
            response_headers=None,
        ):
            response = build_error_response(
                status_code=status_code,
                code=code,
                message=message,
                headers=response_headers,
            )

            await response(
                scope,
                receive,
                secure_send,
            )

        # ----------------------------------------------------
        # 07.01. DECLARED REQUEST BODY SIZE
        # ----------------------------------------------------

        content_length = headers.get(
            "content-length"
        )

        if content_length is not None:

            if (
                not content_length.isascii()
                or not content_length.isdecimal()
                or len(content_length) > 20
            ):
                await reject(
                    400,
                    "bad_request",
                    "Invalid Content-Length header.",
                )
                return

            if int(content_length) > self.max_body_bytes:

                await reject(
                    413,
                    "payload_too_large",
                    "Request body exceeds the permitted size.",
                )
                return

        # ----------------------------------------------------
        # 07.02. EXTERNAL INTEGRATION ACCESS
        # ----------------------------------------------------

        # Integration access tokens are independent of user
        # session tokens. User sessions are validated by the
        # user service and the corresponding REST endpoints.

        browser_session_token = None

        if group in SENSITIVE_GROUPS:

            enabled = (
                self.config.gemini_enabled
                if group == "gemini"
                else self.config.tmdb_enabled
            )

            if not enabled:

                await reject(
                    503,
                    "service_unavailable",
                    "The requested integration is unavailable.",
                )
                return

            access_required = (
                self.config.is_production
                or self.access_token is not None
            )

            if access_required and not self.access_token:

                await reject(
                    503,
                    "service_unavailable",
                    "External integration access is not configured.",
                )
                return

            if access_required and not has_valid_access_token(
                headers,
                self.access_token,
            ):
                # Only the production web entry point opts into browser access.
                # Standalone API applications retain shared-token protection.
                application = scope.get("app")
                browser_access = (
                    self.config.is_production
                    and getattr(
                        getattr(application, "state", None),
                        "browser_integration_access",
                        False,
                    ) is True
                )

                # Public read-only catalog artwork is quota protected.
                movie_prefix = f"{self.config.api_prefix}/tmdb/movies/"
                movie_id = path.removeprefix(movie_prefix).rstrip("/")
                public_artwork = (
                    browser_access
                    and group == "tmdb"
                    and method == "GET"
                    and path.startswith(movie_prefix)
                    and movie_id.isascii()
                    and movie_id.isdecimal()
                    and len(movie_id) <= 19
                )

                if not public_artwork:
                    scheme, separator, token = headers.get(
                        "authorization", ""
                    ).partition(" ")
                    if (
                        browser_access
                        and group == "gemini"
                        and separator
                        and scheme.lower() == "bearer"
                        and token
                        and token.isascii()
                        and len(token) <= 512
                    ):
                        browser_session_token = token
                    else:
                        await reject(
                            401,
                            "unauthorized",
                            "Authentication required.",
                            {"WWW-Authenticate": "Bearer"},
                        )
                        return

        # ----------------------------------------------------
        # 07.03. RATE AND CONCURRENCY PROTECTION
        # ----------------------------------------------------

        client = scope.get("client")

        client_id = (
            str(client[0])
            if client
            else "unknown"
        )

        acquired = False

        if group is not None:

            decision = self.manager.acquire(
                client_id=client_id,
                group=group,
            )

            if not decision.allowed:

                await reject(
                    429,
                    decision.reason or "rate_limit_exceeded",
                    "Request capacity has been exceeded.",
                    {
                        "Retry-After": str(
                            decision.retry_after or 1
                        ),
                    },
                )
                return

            acquired = True

        try:
            # Validate browser sessions inside existing request limits.
            # No shared integration token is sent to the browser.
            if browser_session_token is not None:
                resources = getattr(
                    scope["app"].state, "resources", None
                )
                if resources is None:
                    await reject(
                        503, "service_unavailable",
                        "Authentication service is unavailable.",
                    )
                    return

                def authenticate_browser_session():
                    return resources.get_user_service().authenticate(
                        browser_session_token
                    )

                try:
                    await run_in_threadpool(authenticate_browser_session)
                except AuthenticationError:
                    await reject(
                        401, "unauthorized",
                        "Authentication required.",
                        {"WWW-Authenticate": "Bearer"},
                    )
                    return
                except UserStorageError:
                    await reject(
                        503, "service_unavailable",
                        "Authentication service is unavailable.",
                    )
                    return

            # ------------------------------------------------
            # 07.04. ACTUAL REQUEST BODY SIZE
            # ------------------------------------------------

            chunks = []
            total_size = 0

            try:
                async with asyncio.timeout(10.0):
                    while True:
                        message = await receive()

                        if message["type"] == "http.disconnect":
                            return

                        if message["type"] != "http.request":
                            continue

                        chunk = message.get("body", b"")
                        total_size += len(chunk)

                        if total_size > self.max_body_bytes:
                            await reject(
                                413,
                                "payload_too_large",
                                "Request body exceeds the permitted size.",
                            )
                            return

                        if chunk:
                            chunks.append(chunk)

                        if not message.get("more_body", False):
                            break

            except TimeoutError:
                await reject(
                    408,
                    "request_timeout",
                    "Request body was not received in time.",
                )
                return

            body = b"".join(chunks)
            body_delivered = False

            async def replay_receive():

                nonlocal body_delivered

                if not body_delivered:

                    body_delivered = True

                    return {
                        "type": "http.request",
                        "body": body,
                        "more_body": False,
                    }

                return await receive()

            # ------------------------------------------------
            # 07.05. DOWNSTREAM APPLICATION
            # ------------------------------------------------

            await self.app(
                scope,
                replay_receive,
                secure_send,
            )

        finally:

            if acquired:
                self.manager.release(group)


# ============================================================
# 08. SECURITY MIDDLEWARE REGISTRATION
# ============================================================

def register_security_middleware(
    application: FastAPI,
    config: APIConfig,
    access_token: str | None = None,
    manager: SecurityManager | None = None,
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
) -> SecurityManager:
    """Register request protection with the FastAPI application."""

    if access_token is not None:

        if (
            not isinstance(access_token, str)
            or len(access_token) < 32
            or not access_token.isascii()
            or any(
                character.isspace()
                for character in access_token
            )
        ):
            raise ValueError(
                "API access token must contain at least "
                "32 ASCII characters without whitespace."
            )

    security_manager = (
        manager
        if manager is not None
        else SecurityManager()
    )

    application.state.security_manager = (
        security_manager
    )

    application.add_middleware(
        SecurityMiddleware,
        config=config,
        manager=security_manager,
        access_token=access_token,
        max_body_bytes=max_body_bytes,
    )

    return security_manager
