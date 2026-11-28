
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Dependency injection and resource management for the Frameo API."""

from collections.abc import Iterator
from threading import RLock
from typing import Annotated, Any, Callable, TypeVar

from fastapi import Depends, HTTPException, Request, status

from frameo.api.config import APIConfig
from frameo.storage.repository import MovieRepository

from frameo.recommendations.popularity import PopularityRecommender
from frameo.recommendations.content_based import ContentBasedRecommender
from frameo.recommendations.collaborative import CollaborativeRecommender
from frameo.recommendations.hybrid import HybridRecommender

from frameo.integrations.quota import ProviderQuotaManager
from frameo.integrations.tmdb.client import TMDBClient
from frameo.integrations.tmdb.service import MovieEnrichmentService
from frameo.integrations.gemini.client import GeminiClient
from frameo.integrations.gemini.service import GeminiService

from frameo.users.service import UserService
from frameo.users.personalization import PersonalizationService


# ============================================================
# 01. RESOURCE TYPE DEFINITIONS
# ============================================================

ResourceType = TypeVar("ResourceType")


# ============================================================
# 02. SHARED PERSONALIZATION ADAPTER
# ============================================================

class SharedPersonalizationService(PersonalizationService):
    """Reuse application-level recommendation models."""

    def __init__(
        self,
        user_service: UserService,
        resources: "ApplicationResources",
    ) -> None:
        super().__init__(user_service=user_service)
        self._application_resources = resources

    def get_hybrid_recommender(self) -> HybridRecommender:
        """Return the shared hybrid recommendation model."""

        return self._application_resources.get_hybrid_recommender()

    def get_popularity_recommender(self) -> PopularityRecommender:
        """Return the shared popularity recommendation model."""

        return self._application_resources.get_popularity_recommender()


# ============================================================
# 03. APPLICATION RESOURCE MANAGER
# ============================================================

class ApplicationResources:
    """Manage shared resources within one application instance."""

    def __init__(self, config: APIConfig) -> None:
        if not isinstance(config, APIConfig):
            raise ValueError(
                "Config must be an APIConfig instance."
            )

        self.config = config
        self._resources: dict[str, Any] = {}
        self._lock = RLock()
        self._closed = False

    @property
    def is_closed(self) -> bool:
        """Indicate whether the resource manager is closed."""

        with self._lock:
            return self._closed

    def _ensure_open(self) -> None:
        """Reject resource access after application shutdown."""

        if self._closed:
            raise RuntimeError(
                "Application resources are closed."
            )

    # 04. LAZY SHARED RESOURCE INITIALIZATION

    def _get_or_create(
        self,
        name: str,
        factory: Callable[[], ResourceType],
    ) -> ResourceType:
        """Create a shared resource only when first requested."""

        with self._lock:
            self._ensure_open()

            if name not in self._resources:
                self._resources[name] = factory()

            return self._resources[name]

    # 05. MOVIE REPOSITORY

    def get_repository(self) -> MovieRepository:
        """Return the shared MovieLens repository."""

        return self._get_or_create(
            "repository",
            lambda: MovieRepository(
                database_path=self.config.database_path,
            ),
        )

    # 06. RECOMMENDATION ENGINE RESOURCES

    def get_popularity_recommender(self) -> PopularityRecommender:
        """Return the shared popularity recommender."""

        return self._get_or_create(
            "popularity_recommender",
            lambda: PopularityRecommender(
                database_path=self.config.database_path,
            ),
        )

    def get_content_recommender(self) -> ContentBasedRecommender:
        """Return the shared content-based recommender."""

        return self._get_or_create(
            "content_recommender",
            lambda: ContentBasedRecommender(
                database_path=self.config.database_path,
            ),
        )

    def get_collaborative_recommender(
        self,
    ) -> CollaborativeRecommender:
        """Return the shared collaborative recommender."""

        return self._get_or_create(
            "collaborative_recommender",
            lambda: CollaborativeRecommender(
                database_path=self.config.database_path,
            ),
        )

    def get_hybrid_recommender(self) -> HybridRecommender:
        """Return the shared hybrid recommender."""

        return self._get_or_create(
            "hybrid_recommender",
            lambda: HybridRecommender(
                database_path=self.config.database_path,
            ),
        )

    # 07. USER MANAGEMENT RESOURCES

    def get_user_service(self) -> UserService:
        """Return the shared user management service."""

        return self._get_or_create(
            "user_service",
            lambda: UserService(
                database_path=self.config.users_database_path,
                catalog_database_path=self.config.database_path,
                movie_repository=self.get_repository(),
            ),
        )

    def get_personalization_service(
        self,
    ) -> PersonalizationService:
        """Return the shared user personalization service."""

        return self._get_or_create(
            "personalization_service",
            lambda: SharedPersonalizationService(
                user_service=self.get_user_service(),
                resources=self,
            ),
        )

    # 08. PERSISTENT PROVIDER QUOTAS

    def get_quota_manager(self) -> ProviderQuotaManager:
        """Return the shared persistent provider quota manager."""

        with self._lock:
            self._ensure_open()

            if "quota_manager" not in self._resources:
                quota_path = (
                    self.config.database_path.parent
                    / "provider_quota.db"
                ).resolve()

                if quota_path in {
                    self.config.database_path,
                    self.config.gemini_cache_path,
                    self.config.tmdb_cache_path,
                    self.config.users_database_path,
                }:
                    raise ValueError(
                        "Quota database must use a separate path."
                    )

                self._resources["quota_manager"] = (
                    ProviderQuotaManager(
                        database_path=quota_path,
                    )
                )

            return self._resources["quota_manager"]

    # 09. EXTERNAL INTEGRATION SERVICES

    def create_tmdb_service(self) -> MovieEnrichmentService:
        """Create an isolated, quota-protected TMDB service."""

        with self._lock:
            self._ensure_open()

            if not self.config.tmdb_enabled:
                raise RuntimeError(
                    "TMDB integration is disabled."
                )

            return MovieEnrichmentService(
                database_path=self.config.database_path,
                cache_path=self.config.tmdb_cache_path,
                repository=self.get_repository(),
                client_factory=lambda: TMDBClient(
                    quota_manager=self.get_quota_manager(),
                ),
            )

    def create_gemini_service(self) -> GeminiService:
        """Create an isolated, quota-protected Gemini service."""

        with self._lock:
            self._ensure_open()

            if not self.config.gemini_enabled:
                raise RuntimeError(
                    "Gemini integration is disabled."
                )

            return GeminiService(
                database_path=self.config.database_path,
                cache_path=self.config.gemini_cache_path,
                repository=self.get_repository(),
                client_factory=lambda config: GeminiClient(
                    config=config,
                    quota_manager=self.get_quota_manager(),
                ),
            )

    # 10. RESOURCE STATISTICS

    def get_resource_stats(self) -> dict[str, Any]:
        """Return non-sensitive resource initialization statistics."""

        with self._lock:
            initialized_resources = sorted(
                self._resources.keys()
            )

            return {
                "closed": self._closed,
                "initialized_resources": initialized_resources,
                "initialized_resource_count": len(
                    initialized_resources
                ),
                "repository_initialized": (
                    "repository" in self._resources
                ),
                "popularity_recommender_initialized": (
                    "popularity_recommender" in self._resources
                ),
                "content_recommender_initialized": (
                    "content_recommender" in self._resources
                ),
                "collaborative_recommender_initialized": (
                    "collaborative_recommender" in self._resources
                ),
                "hybrid_recommender_initialized": (
                    "hybrid_recommender" in self._resources
                ),
                "user_service_initialized": (
                    "user_service" in self._resources
                ),
                "personalization_service_initialized": (
                    "personalization_service" in self._resources
                ),
            }

    # 11. RESOURCE CLEANUP

    def close(self) -> None:
        """Release references to shared application resources."""

        with self._lock:
            if self._closed:
                return

            self._closed = True
            self._resources.clear()

    def __enter__(self) -> "ApplicationResources":
        """Enter the resource manager context."""

        with self._lock:
            self._ensure_open()

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> None:
        """Release application resources on context exit."""

        self.close()


# ============================================================
# 12. FASTAPI CONFIGURATION DEPENDENCY
# ============================================================

def get_api_config(request: Request) -> APIConfig:
    """Retrieve the configuration associated with the application."""

    config = getattr(
        request.app.state,
        "config",
        None,
    )

    if not isinstance(config, APIConfig):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application configuration is unavailable.",
        )

    return config


# ============================================================
# 13. FASTAPI RESOURCE MANAGER DEPENDENCY
# ============================================================

def get_application_resources(
    request: Request,
) -> ApplicationResources:
    """Retrieve the active application resource manager."""

    resources = getattr(
        request.app.state,
        "resources",
        None,
    )

    started = getattr(
        request.app.state,
        "started",
        False,
    )

    if (
        not started
        or not isinstance(resources, ApplicationResources)
        or resources.is_closed
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application resources are unavailable.",
        )

    return resources


# ============================================================
# 14. MOVIE REPOSITORY DEPENDENCY
# ============================================================

def get_movie_repository(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> MovieRepository:
    """Provide the shared movie repository."""

    return resources.get_repository()


# ============================================================
# 15. RECOMMENDATION ENGINE DEPENDENCIES
# ============================================================

def get_popularity_recommender(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> PopularityRecommender:
    """Provide the shared popularity recommender."""

    return resources.get_popularity_recommender()


def get_content_recommender(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> ContentBasedRecommender:
    """Provide the shared content-based recommender."""

    return resources.get_content_recommender()


def get_collaborative_recommender(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> CollaborativeRecommender:
    """Provide the shared collaborative recommender."""

    return resources.get_collaborative_recommender()


def get_hybrid_recommender(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> HybridRecommender:
    """Provide the shared hybrid recommender."""

    return resources.get_hybrid_recommender()


# ============================================================
# 16. USER MANAGEMENT DEPENDENCIES
# ============================================================

def get_user_service(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> UserService:
    """Provide the shared user management service."""

    return resources.get_user_service()


def get_personalization_service(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> PersonalizationService:
    """Provide the shared user personalization service."""

    return resources.get_personalization_service()


# ============================================================
# 17. TMDB SERVICE DEPENDENCY
# ============================================================

def get_tmdb_service(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> MovieEnrichmentService:
    """Provide an isolated TMDB service for the current request."""

    if not resources.config.tmdb_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TMDB integration is currently unavailable.",
        )

    return resources.create_tmdb_service()


# ============================================================
# 18. GEMINI SERVICE DEPENDENCY
# ============================================================

def get_gemini_service(
    resources: Annotated[
        ApplicationResources,
        Depends(get_application_resources),
    ],
) -> Iterator[GeminiService]:
    """Provide an isolated Gemini service for the current request."""

    if not resources.config.gemini_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini integration is currently unavailable.",
        )

    service = resources.create_gemini_service()

    try:
        yield service

    finally:
        service.close()


# ============================================================
# 19. REUSABLE FASTAPI DEPENDENCY ANNOTATIONS
# ============================================================

APIConfigDependency = Annotated[
    APIConfig,
    Depends(get_api_config),
]

ApplicationResourcesDependency = Annotated[
    ApplicationResources,
    Depends(get_application_resources),
]

MovieRepositoryDependency = Annotated[
    MovieRepository,
    Depends(get_movie_repository),
]

PopularityRecommenderDependency = Annotated[
    PopularityRecommender,
    Depends(get_popularity_recommender),
]

ContentRecommenderDependency = Annotated[
    ContentBasedRecommender,
    Depends(get_content_recommender),
]

CollaborativeRecommenderDependency = Annotated[
    CollaborativeRecommender,
    Depends(get_collaborative_recommender),
]

HybridRecommenderDependency = Annotated[
    HybridRecommender,
    Depends(get_hybrid_recommender),
]

TMDBServiceDependency = Annotated[
    MovieEnrichmentService,
    Depends(get_tmdb_service),
]

GeminiServiceDependency = Annotated[
    GeminiService,
    Depends(get_gemini_service),
]

UserServiceDependency = Annotated[
    UserService,
    Depends(get_user_service),
]

PersonalizationServiceDependency = Annotated[
    PersonalizationService,
    Depends(get_personalization_service),
]
