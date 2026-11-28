
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""FastAPI application factory and lifecycle management."""

import os

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from frameo.api.config import APIConfig, load_api_config
from frameo.api.dependencies import ApplicationResources
from frameo.api.exceptions import register_exception_handlers
from frameo.api.openapi import register_custom_openapi
from frameo.api.security import register_security_middleware

from frameo.api.routers.health import router as health_router
from frameo.api.routers.movies import router as movies_router
from frameo.api.routers.recommendations import router as recommendations_router
from frameo.api.routers.tmdb import router as tmdb_router
from frameo.api.routers.gemini import router as gemini_router
from frameo.api.routers.users import router as users_router


# ============================================================
# 01. APPLICATION LIFECYCLE
# ============================================================

@asynccontextmanager
async def lifespan(application: FastAPI):
    """Initialize and release shared application resources."""

    config = application.state.config

    application.state.started = False
    application.state.resources = None

    if not config.database_path.is_file():
        raise FileNotFoundError(
            f"Catalog database not found: {config.database_path}"
        )

    resources = ApplicationResources(config)

    application.state.resources = resources
    application.state.started = True

    try:
        yield

    finally:
        resources.close()

        application.state.resources = None
        application.state.started = False


# ============================================================
# 02. APPLICATION FACTORY
# ============================================================

def create_app(
    config: APIConfig | None = None,
) -> FastAPI:
    """Create and configure a Frameo FastAPI application."""

    if config is None:
        config = load_api_config()

    if not isinstance(config, APIConfig):
        raise ValueError(
            "Config must be an APIConfig instance."
        )

    # ========================================================
    # 03. FASTAPI CONFIGURATION
    # ========================================================

    application = FastAPI(
        title=config.app_name,
        description=config.app_description,
        version=config.app_version,
        debug=config.debug,
        docs_url=config.docs_url,
        redoc_url=config.redoc_url,
        openapi_url=config.openapi_url,
        lifespan=lifespan,
    )

    # ========================================================
    # 04. APPLICATION STATE
    # ========================================================

    application.state.config = config
    application.state.started = False
    application.state.resources = None

    # ========================================================
    # 05. SECURITY AND CORS MIDDLEWARE
    # ========================================================

    register_security_middleware(
        application=application,
        config=config,
        access_token=os.getenv("FRAMEO_API_ACCESS_TOKEN"),
    )

    if config.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(
                config.cors_origins
            ),
            allow_credentials=(
                config.cors_allow_credentials
            ),
            allow_methods=[
                "GET",
                "POST",
                "PUT",
                "PATCH",
                "DELETE",
                "OPTIONS",
            ],
            allow_headers=[
                "Accept",
                "Authorization",
                "Content-Type",
            ],
            expose_headers=[
                "Retry-After",
                "WWW-Authenticate",
            ],
            max_age=600,
        )

    # ========================================================
    # 06. ROOT ENDPOINT
    # ========================================================

    @application.get(
        "/",
        tags=["Application"],
        summary="Get application information",
        description=(
            "Return public information about the Frameo API."
        ),
    )
    def root(
        request: Request,
    ) -> dict[str, str | None]:
        """Return public application metadata."""

        current_config = request.app.state.config

        return {
            **current_config.get_public_metadata(),
            "message": "Your next favorite movie.",
            "documentation": current_config.docs_url,
        }

    # ========================================================
    # 07. EXCEPTION HANDLERS, ROUTERS AND OPENAPI
    # ========================================================

    register_exception_handlers(application)

    application.include_router(
        health_router,
        prefix=config.api_prefix,
    )

    application.include_router(
        movies_router,
        prefix=config.api_prefix,
    )

    application.include_router(
        recommendations_router,
        prefix=config.api_prefix,
    )

    application.include_router(
        tmdb_router,
        prefix=config.api_prefix,
    )

    application.include_router(
        gemini_router,
        prefix=config.api_prefix,
    )

    application.include_router(
        users_router,
        prefix=config.api_prefix,
    )

    register_custom_openapi(application)

    return application


# ============================================================
# 08. DEFAULT APPLICATION INSTANCE
# ============================================================

app = create_app()
