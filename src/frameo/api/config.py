
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Centralized configuration for the Frameo REST API."""

import os
import re

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


# ============================================================
# 01. APPLICATION DEFAULTS
# ============================================================

DEFAULT_APP_NAME = "Frameo"

DEFAULT_APP_DESCRIPTION = (
    "Intelligent movie discovery platform powered by data and AI."
)

DEFAULT_APP_VERSION = "0.1.0"
DEFAULT_ENVIRONMENT = "development"
DEFAULT_API_PREFIX = "/api/v1"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

DEFAULT_DATABASE_PATH = Path(
    "data/processed/frameo.db"
)

DEFAULT_TMDB_CACHE_PATH = Path(
    "data/processed/tmdb_cache.db"
)

DEFAULT_GEMINI_CACHE_PATH = Path(
    "data/processed/gemini_cache.db"
)

DEFAULT_USERS_DATABASE_PATH = Path(
    "data/processed/frameo_users.db"
)

DEFAULT_PAGE_SIZE = 20
DEFAULT_MAX_PAGE_SIZE = 100

DEFAULT_CORS_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
)

SUPPORTED_ENVIRONMENTS = (
    "development",
    "testing",
    "production",
)


# ============================================================
# 02. CONFIGURATION VALIDATORS
# ============================================================

def validate_text(
    value: str,
    field_name: str,
    max_length: int = 500,
) -> str:
    """Validate and normalize a non-empty text value."""

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name} must be a string."
        )

    value = value.strip()

    if not value:
        raise ValueError(
            f"{field_name} must not be empty."
        )

    if len(value) > max_length:
        raise ValueError(
            f"{field_name} exceeds the maximum length."
        )

    return value


def validate_boolean(
    value: bool,
    field_name: str,
) -> bool:
    """Validate a strict boolean value."""

    if type(value) is not bool:
        raise ValueError(
            f"{field_name} must be a boolean."
        )

    return value


def validate_integer(
    value: int,
    field_name: str,
    minimum: int,
    maximum: int,
) -> int:
    """Validate an integer within an inclusive range."""

    if type(value) is not int:
        raise ValueError(
            f"{field_name} must be an integer."
        )

    if not minimum <= value <= maximum:
        raise ValueError(
            f"{field_name} must be between "
            f"{minimum} and {maximum}."
        )

    return value


def validate_database_path(
    value: str | Path,
    field_name: str,
) -> Path:
    """Validate a persistent SQLite database path."""

    if not isinstance(value, (str, Path)):
        raise ValueError(
            f"{field_name} must be a string or Path."
        )

    raw_path = str(value).strip()

    if not raw_path:
        raise ValueError(
            f"{field_name} must not be empty."
        )

    if raw_path == ":memory:":
        raise ValueError(
            f"{field_name} must use a persistent database."
        )

    if "\x00" in raw_path:
        raise ValueError(
            f"{field_name} contains invalid characters."
        )

    path = Path(raw_path).expanduser()

    if path.suffix.lower() not in (
        ".db",
        ".sqlite",
        ".sqlite3",
    ):
        raise ValueError(
            f"{field_name} must reference a SQLite database file."
        )

    if path.exists() and not path.is_file():
        raise ValueError(
            f"{field_name} must reference a file."
        )

    return path.resolve()


def validate_api_prefix(value: str) -> str:
    """Validate a versioned API URL prefix."""

    value = validate_text(
        value,
        "API prefix",
        max_length=100,
    )

    if not re.fullmatch(
        r"/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*",
        value,
    ):
        raise ValueError(
            "API prefix must contain valid URL path segments."
        )

    return value


def validate_cors_origins(
    origins: tuple[str, ...] | list[str],
) -> tuple[str, ...]:
    """Validate explicit HTTP and HTTPS CORS origins."""

    if not isinstance(origins, (tuple, list)):
        raise ValueError(
            "CORS origins must be a tuple or list."
        )

    if len(origins) > 50:
        raise ValueError(
            "Too many CORS origins."
        )

    normalized_origins = []

    for origin in origins:
        origin = validate_text(
            origin,
            "CORS origin",
            max_length=2048,
        )

        if "*" in origin:
            raise ValueError(
                "Wildcard CORS origins are not allowed."
            )

        if any(
            character.isspace()
            or ord(character) < 32
            for character in origin
        ):
            raise ValueError(
                "CORS origin contains invalid characters."
            )

        if "\\" in origin:
            raise ValueError(
                "CORS origin contains invalid characters."
            )

        try:
            parsed = urlsplit(origin)
            hostname = parsed.hostname
            port = parsed.port

        except ValueError:
            raise ValueError(
                "Invalid CORS origin."
            ) from None

        if parsed.scheme not in ("http", "https"):
            raise ValueError(
                "CORS origins must use HTTP or HTTPS."
            )

        if not hostname or not parsed.netloc:
            raise ValueError(
                "CORS origin must include a hostname."
            )

        if parsed.username is not None or parsed.password is not None:
            raise ValueError(
                "CORS origins must not contain credentials."
            )

        if (
            parsed.path not in ("", "/")
            or "?" in origin
            or "#" in origin
        ):
            raise ValueError(
                "CORS origins must not contain paths, "
                "query parameters, or fragments."
            )

        if port is not None and not 1 <= port <= 65535:
            raise ValueError(
                "Invalid CORS origin port."
            )

        normalized_host = hostname.lower()

        if ":" in normalized_host:
            normalized_host = f"[{normalized_host}]"

        default_port = (
            80 if parsed.scheme == "http" else 443
        )

        if port is not None and port != default_port:
            normalized_host += f":{port}"

        normalized_origin = (
            f"{parsed.scheme}://{normalized_host}"
        )

        if normalized_origin not in normalized_origins:
            normalized_origins.append(
                normalized_origin
            )

    return tuple(normalized_origins)


# ============================================================
# 03. ENVIRONMENT VARIABLE HELPERS
# ============================================================

def read_env_text(
    name: str,
    default: str,
) -> str:
    """Read a non-empty environment variable."""

    value = os.getenv(name)

    if value is None:
        return default

    return validate_text(
        value,
        name,
        max_length=8192,
    )


def read_env_boolean(
    name: str,
    default: bool,
) -> bool:
    """Read a boolean environment variable."""

    value = os.getenv(name)

    if value is None:
        return default

    normalized = value.strip().lower()

    if normalized in ("true", "1", "yes", "on"):
        return True

    if normalized in ("false", "0", "no", "off"):
        return False

    raise ValueError(
        f"{name} must contain a valid boolean value."
    )


def read_env_integer(
    name: str,
    default: int,
) -> int:
    """Read an integer environment variable."""

    value = os.getenv(name)

    if value is None:
        return default

    normalized = value.strip()

    if not re.fullmatch(
        r"[+-]?[0-9]+",
        normalized,
    ):
        raise ValueError(
            f"{name} must contain a valid integer."
        )

    try:
        return int(normalized)

    except ValueError:
        raise ValueError(
            f"{name} must contain a valid integer."
        ) from None


def read_env_cors_origins(
    default: tuple[str, ...],
) -> tuple[str, ...]:
    """Read comma-separated CORS origins."""

    value = os.getenv(
        "FRAMEO_CORS_ORIGINS"
    )

    if value is None:
        return default

    if not value.strip():
        return ()

    return validate_cors_origins(
        tuple(
            origin.strip()
            for origin in value.split(",")
        )
    )


# ============================================================
# 04. IMMUTABLE API CONFIGURATION
# ============================================================

@dataclass(frozen=True, slots=True)
class APIConfig:
    """Validated configuration for the Frameo REST API."""

    app_name: str = DEFAULT_APP_NAME
    app_description: str = DEFAULT_APP_DESCRIPTION
    app_version: str = DEFAULT_APP_VERSION

    environment: str = DEFAULT_ENVIRONMENT
    api_prefix: str = DEFAULT_API_PREFIX

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    debug: bool = False

    database_path: Path = DEFAULT_DATABASE_PATH
    tmdb_cache_path: Path = DEFAULT_TMDB_CACHE_PATH
    gemini_cache_path: Path = DEFAULT_GEMINI_CACHE_PATH

    default_page_size: int = DEFAULT_PAGE_SIZE
    max_page_size: int = DEFAULT_MAX_PAGE_SIZE

    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    cors_allow_credentials: bool = False

    docs_enabled: bool = True
    tmdb_enabled: bool = True
    gemini_enabled: bool = True

    users_database_path: Path = DEFAULT_USERS_DATABASE_PATH

    # ========================================================
    # 05. CONFIGURATION VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Normalize and validate all configuration fields."""

        object.__setattr__(
            self,
            "app_name",
            validate_text(
                self.app_name,
                "Application name",
                max_length=100,
            ),
        )

        object.__setattr__(
            self,
            "app_description",
            validate_text(
                self.app_description,
                "Application description",
                max_length=2000,
            ),
        )

        object.__setattr__(
            self,
            "app_version",
            validate_text(
                self.app_version,
                "Application version",
                max_length=50,
            ),
        )

        environment = validate_text(
            self.environment,
            "Environment",
            max_length=30,
        ).lower()

        if environment not in SUPPORTED_ENVIRONMENTS:
            raise ValueError(
                "Unsupported application environment."
            )

        object.__setattr__(
            self,
            "environment",
            environment,
        )

        object.__setattr__(
            self,
            "api_prefix",
            validate_api_prefix(
                self.api_prefix
            ),
        )

        host = validate_text(
            self.host,
            "Server host",
            max_length=255,
        )

        if (
            any(character.isspace() for character in host)
            or any(character in host for character in "/\\?#@")
        ):
            raise ValueError(
                "Server host contains invalid characters."
            )

        object.__setattr__(
            self,
            "host",
            host,
        )

        validate_integer(
            self.port,
            "Server port",
            minimum=1,
            maximum=65535,
        )

        validate_boolean(
            self.debug,
            "Debug mode",
        )

        if environment == "production" and self.debug:
            raise ValueError(
                "Debug mode must be disabled in production."
            )

        for field_name in (
            "database_path",
            "tmdb_cache_path",
            "gemini_cache_path",
            "users_database_path",
        ):
            object.__setattr__(
                self,
                field_name,
                validate_database_path(
                    getattr(self, field_name),
                    field_name,
                ),
            )

        database_paths = {
            self.database_path,
            self.tmdb_cache_path,
            self.gemini_cache_path,
            self.users_database_path,
            (
                self.database_path.parent / "provider_quota.db"
            ).resolve(),
        }

        if len(database_paths) != 5:
            raise ValueError(
                "Catalog, user, cache, and quota databases "
                "must use separate paths."
            )

        validate_integer(
            self.default_page_size,
            "Default page size",
            minimum=1,
            maximum=100,
        )

        validate_integer(
            self.max_page_size,
            "Maximum page size",
            minimum=1,
            maximum=100,
        )

        if self.default_page_size > self.max_page_size:
            raise ValueError(
                "Default page size cannot exceed maximum page size."
            )

        object.__setattr__(
            self,
            "cors_origins",
            validate_cors_origins(
                self.cors_origins
            ),
        )

        for field_name in (
            "cors_allow_credentials",
            "docs_enabled",
            "tmdb_enabled",
            "gemini_enabled",
        ):
            validate_boolean(
                getattr(self, field_name),
                field_name,
            )

    # ========================================================
    # 06. COMPUTED CONFIGURATION PROPERTIES
    # ========================================================

    @property
    def is_development(self) -> bool:
        """Indicate whether development mode is active."""

        return self.environment == "development"

    @property
    def is_testing(self) -> bool:
        """Indicate whether testing mode is active."""

        return self.environment == "testing"

    @property
    def is_production(self) -> bool:
        """Indicate whether production mode is active."""

        return self.environment == "production"

    @property
    def docs_url(self) -> str | None:
        """Return the Swagger UI URL when enabled."""

        return "/docs" if self.docs_enabled else None

    @property
    def redoc_url(self) -> str | None:
        """Return the ReDoc URL when enabled."""

        return "/redoc" if self.docs_enabled else None

    @property
    def openapi_url(self) -> str | None:
        """Return the OpenAPI schema URL when enabled."""

        return "/openapi.json" if self.docs_enabled else None

    # ========================================================
    # 07. SAFE PUBLIC APPLICATION METADATA
    # ========================================================

    def get_public_metadata(self) -> dict:
        """Return non-sensitive application metadata."""

        return {
            "name": self.app_name,
            "description": self.app_description,
            "version": self.app_version,
            "api_prefix": self.api_prefix,
        }


# ============================================================
# 08. CONFIGURATION LOADER
# ============================================================

def load_api_config(
    env_path: str | Path | None = None,
) -> APIConfig:
    """Load validated API settings from environment variables."""

    resolved_env_path = (
        Path.cwd() / ".env"
        if env_path is None
        else Path(env_path)
    )

    load_dotenv(
        dotenv_path=resolved_env_path,
        override=False,
    )

    environment = read_env_text(
        "FRAMEO_ENVIRONMENT",
        DEFAULT_ENVIRONMENT,
    ).lower()

    is_production = (
        environment == "production"
    )

    default_origins = (
        ()
        if is_production
        else DEFAULT_CORS_ORIGINS
    )

    return APIConfig(
        app_name=read_env_text(
            "FRAMEO_APP_NAME",
            DEFAULT_APP_NAME,
        ),
        app_description=read_env_text(
            "FRAMEO_APP_DESCRIPTION",
            DEFAULT_APP_DESCRIPTION,
        ),
        app_version=read_env_text(
            "FRAMEO_APP_VERSION",
            DEFAULT_APP_VERSION,
        ),
        environment=environment,
        api_prefix=read_env_text(
            "FRAMEO_API_PREFIX",
            DEFAULT_API_PREFIX,
        ),
        host=read_env_text(
            "FRAMEO_HOST",
            DEFAULT_HOST,
        ),
        port=read_env_integer(
            "FRAMEO_PORT",
            DEFAULT_PORT,
        ),
        debug=read_env_boolean(
            "FRAMEO_DEBUG",
            False,
        ),
        database_path=Path(
            read_env_text(
                "FRAMEO_DATABASE_PATH",
                str(DEFAULT_DATABASE_PATH),
            )
        ),
        tmdb_cache_path=Path(
            read_env_text(
                "FRAMEO_TMDB_CACHE_PATH",
                str(DEFAULT_TMDB_CACHE_PATH),
            )
        ),
        gemini_cache_path=Path(
            read_env_text(
                "FRAMEO_GEMINI_CACHE_PATH",
                str(DEFAULT_GEMINI_CACHE_PATH),
            )
        ),
        users_database_path=Path(
            read_env_text(
                "FRAMEO_USERS_DATABASE_PATH",
                str(DEFAULT_USERS_DATABASE_PATH),
            )
        ),
        default_page_size=read_env_integer(
            "FRAMEO_DEFAULT_PAGE_SIZE",
            DEFAULT_PAGE_SIZE,
        ),
        max_page_size=read_env_integer(
            "FRAMEO_MAX_PAGE_SIZE",
            DEFAULT_MAX_PAGE_SIZE,
        ),
        cors_origins=read_env_cors_origins(
            default_origins
        ),
        cors_allow_credentials=read_env_boolean(
            "FRAMEO_CORS_ALLOW_CREDENTIALS",
            False,
        ),
        docs_enabled=read_env_boolean(
            "FRAMEO_DOCS_ENABLED",
            not is_production,
        ),
        tmdb_enabled=read_env_boolean(
            "FRAMEO_TMDB_ENABLED",
            not is_production,
        ),
        gemini_enabled=read_env_boolean(
            "FRAMEO_GEMINI_ENABLED",
            not is_production,
        ),
    )
