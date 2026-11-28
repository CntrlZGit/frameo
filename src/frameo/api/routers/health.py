
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Health, liveness, and readiness endpoints for the Frameo API."""

import logging
import sqlite3

from contextlib import closing

from fastapi import APIRouter, Request, Response, status

from frameo.api.config import APIConfig
from frameo.api.dependencies import (
    APIConfigDependency,
    ApplicationResources,
)
from frameo.api.schemas.common import (
    HealthResponse,
    ServiceStatusResponse,
)


# ============================================================
# 01. ROUTER CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/health",
    tags=["Health"],
)

REQUIRED_CATALOG_TABLES = frozenset({
    "movies",
    "users",
    "genres",
    "movie_genres",
    "ratings",
    "tags",
    "links",
})


# ============================================================
# 02. APPLICATION STATUS
# ============================================================

def check_application(
    request: Request,
) -> ServiceStatusResponse:
    """Check whether the application resource manager is active."""

    started = getattr(
        request.app.state,
        "started",
        False,
    )

    resources = getattr(
        request.app.state,
        "resources",
        None,
    )

    available = (
        started
        and isinstance(resources, ApplicationResources)
        and not resources.is_closed
    )

    if available:
        return ServiceStatusResponse(
            name="application",
            status="available",
            message="Application resources are active.",
        )

    return ServiceStatusResponse(
        name="application",
        status="unavailable",
        message="Application resources are unavailable.",
    )


# ============================================================
# 03. DATABASE STATUS
# ============================================================

def check_database(
    config: APIConfig,
) -> ServiceStatusResponse:
    """Verify read-only catalog connectivity and required tables."""

    if not config.database_path.is_file():
        return ServiceStatusResponse(
            name="database",
            status="unavailable",
            message="The movie catalog is unavailable.",
        )

    database_uri = (
        config.database_path.as_uri() + "?mode=ro"
    )

    try:
        with closing(
            sqlite3.connect(
                database_uri,
                uri=True,
                timeout=2.0,
            )
        ) as connection:

            connection.execute(
                "PRAGMA query_only = ON"
            )

            connection.execute(
                "SELECT 1"
            ).fetchone()

            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()

            existing_tables = {
                row[0]
                for row in rows
            }

            if not REQUIRED_CATALOG_TABLES.issubset(
                existing_tables
            ):
                return ServiceStatusResponse(
                    name="database",
                    status="unavailable",
                    message="The movie catalog schema is incomplete.",
                )

            connection.execute(
                """
                SELECT movie_id, title
                FROM movies
                LIMIT 1
                """
            ).fetchone()

    except (sqlite3.Error, OSError):
        logger.warning(
            "Catalog database readiness check failed."
        )

        return ServiceStatusResponse(
            name="database",
            status="unavailable",
            message="The movie catalog could not be accessed.",
        )

    return ServiceStatusResponse(
        name="database",
        status="available",
        message="The movie catalog is accessible.",
    )


# ============================================================
# 04. RECOMMENDATION ENGINE STATUS
# ============================================================

def check_recommendations(
    request: Request,
) -> ServiceStatusResponse:
    """Report recommender initialization without loading models."""

    resources = getattr(
        request.app.state,
        "resources",
        None,
    )

    if (
        not isinstance(resources, ApplicationResources)
        or resources.is_closed
    ):
        return ServiceStatusResponse(
            name="recommendations",
            status="unavailable",
            message="Recommendation resources are unavailable.",
        )

    resource_stats = resources.get_resource_stats()

    initialized = any(
        resource_stats.get(key, False)
        for key in (
            "popularity_recommender_initialized",
            "content_recommender_initialized",
            "collaborative_recommender_initialized",
            "hybrid_recommender_initialized",
        )
    )

    if initialized:
        return ServiceStatusResponse(
            name="recommendations",
            status="not_checked",
            message=(
                "Recommendation resources are initialized. "
                "Inference has not been checked."
            ),
        )

    return ServiceStatusResponse(
        name="recommendations",
        status="not_checked",
        message="Recommendation models initialize on demand.",
    )


# ============================================================
# 05. EXTERNAL INTEGRATION STATUS
# ============================================================

def check_external_service(
    name: str,
    enabled: bool,
) -> ServiceStatusResponse:
    """Report integration configuration without network requests."""

    if not enabled:
        return ServiceStatusResponse(
            name=name,
            status="disabled",
            message="Integration is disabled by configuration.",
        )

    return ServiceStatusResponse(
        name=name,
        status="not_checked",
        message="Integration is enabled but has not been contacted.",
    )


# ============================================================
# 06. HEALTH RESPONSE BUILDER
# ============================================================

def build_health_response(
    config: APIConfig,
    services: list[ServiceStatusResponse],
) -> HealthResponse:
    """Build a standardized application health response."""

    unavailable_services = {
        service.name
        for service in services
        if service.status == "unavailable"
    }

    if unavailable_services & {"application", "database"}:
        health_status = "unhealthy"

    elif unavailable_services:
        health_status = "degraded"

    else:
        health_status = "healthy"

    return HealthResponse(
        status=health_status,
        application=config.app_name,
        version=config.app_version,
        environment=config.environment,
        services=services,
    )


# ============================================================
# 07. GENERAL HEALTH ENDPOINT
# ============================================================

@router.get(
    "",
    response_model=HealthResponse,
    summary="Get application health",
    description=(
        "Return application health, catalog availability, "
        "and integration configuration status."
    ),
    responses={
        503: {
            "model": HealthResponse,
            "description": "Essential application resources are unavailable.",
        },
    },
)
def get_health(
    request: Request,
    response: Response,
    config: APIConfigDependency,
) -> HealthResponse:
    """Return the general operational status of Frameo."""

    services = [
        check_application(request),
        check_database(config),
        check_recommendations(request),
        check_external_service(
            name="tmdb",
            enabled=config.tmdb_enabled,
        ),
        check_external_service(
            name="gemini",
            enabled=config.gemini_enabled,
        ),
    ]

    health = build_health_response(
        config=config,
        services=services,
    )

    if health.status == "unhealthy":
        response.status_code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
        )

    response.headers["Cache-Control"] = "no-store"

    return health


# ============================================================
# 08. LIVENESS ENDPOINT
# ============================================================

@router.get(
    "/live",
    response_model=HealthResponse,
    summary="Check application liveness",
    description="Check whether the API process can respond.",
)
def get_liveness(
    response: Response,
    config: APIConfigDependency,
) -> HealthResponse:
    """Confirm that the application can respond to HTTP requests."""

    response.headers["Cache-Control"] = "no-store"

    return build_health_response(
        config=config,
        services=[
            ServiceStatusResponse(
                name="api",
                status="available",
                message="The API process is responding.",
            )
        ],
    )


# ============================================================
# 09. READINESS ENDPOINT
# ============================================================

@router.get(
    "/ready",
    response_model=HealthResponse,
    summary="Check application readiness",
    description=(
        "Check whether essential application resources "
        "and the movie catalog are available."
    ),
    responses={
        503: {
            "model": HealthResponse,
            "description": "The application is not ready.",
        },
    },
)
def get_readiness(
    request: Request,
    response: Response,
    config: APIConfigDependency,
) -> HealthResponse:
    """Check whether Frameo is ready to serve catalog requests."""

    health = build_health_response(
        config=config,
        services=[
            check_application(request),
            check_database(config),
        ],
    )

    if health.status == "unhealthy":
        response.status_code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
        )

    response.headers["Cache-Control"] = "no-store"

    return health
