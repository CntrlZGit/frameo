
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""On-demand movie metadata enrichment using TMDB."""

import logging

from pathlib import Path
from typing import Callable

from frameo.storage.repository import (
    MovieRepository,
)

from frameo.integrations.tmdb.client import (
    TMDBClient,
)

from frameo.integrations.tmdb.cache import (
    TMDBCache,
    TMDBCacheError,
)

from frameo.integrations.tmdb.exceptions import (
    TMDBError,
    TMDBNotFoundError,
    TMDBConnectionError,
    TMDBRateLimitError,
    TMDBServerError,
    TMDBResponseError,
)

from frameo.integrations.tmdb.normalization import (
    normalize_movie_metadata,
    normalize_imdb_id,
)

from frameo.integrations.tmdb.schemas import (
    TMDBMovieMetadata,
)


# ============================================================
# 01. SERVICE CONFIGURATION
# ============================================================

DEFAULT_DATABASE_PATH = Path(
    "data/processed/frameo.db"
)

DEFAULT_CACHE_PATH = Path(
    "data/processed/tmdb_cache.db"
)

DEFAULT_LANGUAGE = "en-US"

DEFAULT_YEAR_TOLERANCE = 1

LOGGER = logging.getLogger(__name__)


# ============================================================
# 02. SERVICE EXCEPTIONS
# ============================================================

class MovieEnrichmentError(TMDBError):
    """Represent a movie enrichment error."""


class MovieIdentityError(MovieEnrichmentError):
    """Raised when external movie metadata does not match."""


# ============================================================
# 03. MOVIE ENRICHMENT SERVICE
# ============================================================

class MovieEnrichmentService:
    """Enrich MovieLens movies with on-demand TMDB metadata."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
        cache_path: str | Path = DEFAULT_CACHE_PATH,
        repository: MovieRepository | None = None,
        cache: TMDBCache | None = None,
        client_factory: Callable[[], TMDBClient] | None = None,
        year_tolerance: int = DEFAULT_YEAR_TOLERANCE,
    ):
        """Initialize the movie metadata enrichment service."""

        if (
            type(year_tolerance) is not int
            or year_tolerance < 0
        ):
            raise ValueError(
                "Year tolerance must be a nonnegative integer."
            )

        if repository is not None:
            if not isinstance(repository, MovieRepository):
                raise ValueError(
                    "Repository must be a MovieRepository instance."
                )

        if cache is not None:
            if not isinstance(cache, TMDBCache):
                raise ValueError(
                    "Cache must be a TMDBCache instance."
                )

        if client_factory is not None:
            if not callable(client_factory):
                raise ValueError(
                    "Client factory must be callable."
                )

        self.repository = (
            repository
            if repository is not None
            else MovieRepository(database_path)
        )

        self.cache = (
            cache
            if cache is not None
            else TMDBCache(cache_path)
        )

        self.client_factory = (
            client_factory
            if client_factory is not None
            else TMDBClient
        )

        self.year_tolerance = year_tolerance

    # ========================================================
    # 04. INPUT VALIDATION
    # ========================================================

    @staticmethod
    def _validate_movie_id(
        movie_id: int,
    ) -> None:
        """Validate a positive SQLite-compatible movie ID."""

        if (
            type(movie_id) is not int
            or movie_id <= 0
            or movie_id > 2**63 - 1
        ):
            raise ValueError(
                "Movie ID must be a positive SQLite-compatible integer."
            )

    @staticmethod
    def _normalize_language(
        language: str,
    ) -> str:
        """Validate and normalize a requested language."""

        if (
            not isinstance(language, str)
            or not language.strip()
        ):
            raise ValueError(
                "Language must be a nonempty string."
            )

        return language.strip()

    @staticmethod
    def _validate_boolean(
        value: bool,
        parameter_name: str,
    ) -> None:
        """Validate a boolean service parameter."""

        if type(value) is not bool:
            raise ValueError(
                f"{parameter_name} must be a boolean."
            )

    # ========================================================
    # 05. MOVIELENS IDENTIFIER RESOLUTION
    # ========================================================

    @staticmethod
    def _get_tmdb_id(
        movie: dict,
    ) -> int | None:
        """Extract a valid TMDB identifier from a catalog movie."""

        tmdb_id = movie.get("tmdb_id")

        if (
            type(tmdb_id) is not int
            or tmdb_id <= 0
            or tmdb_id > 2**63 - 1
        ):
            return None

        return tmdb_id

    # ========================================================
    # 06. MOVIE IDENTITY VALIDATION
    # ========================================================

    def _validate_movie_identity(
        self,
        movie: dict,
        metadata: TMDBMovieMetadata,
    ) -> str:
        """Check whether TMDB metadata matches the catalog movie."""

        expected_tmdb_id = self._get_tmdb_id(movie)

        if (
            expected_tmdb_id is None
            or metadata.tmdb_id != expected_tmdb_id
        ):
            raise MovieIdentityError(
                "TMDB metadata does not match the catalog identifier."
            )

        catalog_imdb_id = normalize_imdb_id(
            movie.get("imdb_id")
        )

        metadata_imdb_id = normalize_imdb_id(
            metadata.imdb_id
        )

        # IMDb identifiers provide stronger identity evidence.
        if (
            catalog_imdb_id is not None
            and metadata_imdb_id is not None
        ):
            if catalog_imdb_id != metadata_imdb_id:
                raise MovieIdentityError(
                    "TMDB metadata does not match the catalog IMDb ID."
                )

            return "imdb_id"

        # Use release years when IMDb identifiers are unavailable.
        catalog_year = movie.get("release_year")
        metadata_year = metadata.release_year

        if (
            type(catalog_year) is int
            and catalog_year > 0
            and metadata_year is not None
        ):
            difference = abs(
                catalog_year - metadata_year
            )

            if difference > self.year_tolerance:
                raise MovieIdentityError(
                    "TMDB metadata does not match the catalog release year."
                )

            return "tmdb_id_and_release_year"

        # Retain the existing catalog mapping when stronger
        # identity evidence is unavailable.
        return "tmdb_id"

    # ========================================================
    # 07. CACHE RETRIEVAL
    # ========================================================

    def _read_cached_metadata(
        self,
        tmdb_id: int,
        language: str,
        allow_expired: bool = False,
    ) -> TMDBMovieMetadata | None:
        """Retrieve cached metadata with graceful failure handling."""

        try:
            return self.cache.get(
                tmdb_id=tmdb_id,
                language=language,
                allow_expired=allow_expired,
            )

        except TMDBCacheError:
            LOGGER.warning(
                "Unable to read TMDB cache entry for movie %s.",
                tmdb_id,
            )

            return None

    # ========================================================
    # 08. CACHE STORAGE
    # ========================================================

    def _store_cached_metadata(
        self,
        tmdb_id: int,
        data: dict,
        language: str,
    ) -> bool:
        """Store validated movie metadata in the cache."""

        try:
            self.cache.set(
                tmdb_id=tmdb_id,
                data=data,
                language=language,
            )

            return True

        except TMDBCacheError:
            LOGGER.warning(
                "Unable to store TMDB cache entry for movie %s.",
                tmdb_id,
            )

            return False

    # ========================================================
    # 09. EXTERNAL METADATA RETRIEVAL
    # ========================================================

    def _fetch_movie_metadata(
        self,
        tmdb_id: int,
        language: str,
    ) -> tuple[dict, TMDBMovieMetadata]:
        """Retrieve and normalize fresh TMDB metadata."""

        with self.client_factory() as client:

            data = client.get_movie_metadata(
                movie_id=tmdb_id,
                language=language,
            )

        metadata = normalize_movie_metadata(
            data,
            language=language,
            expected_tmdb_id=tmdb_id,
        )

        return data, metadata

    # ========================================================
    # 10. RESPONSE CONSTRUCTION
    # ========================================================

    @staticmethod
    def _build_result(
        movie: dict,
        metadata: TMDBMovieMetadata | None = None,
        source: str | None = None,
        status: str = "unavailable",
        identity_validation: str | None = None,
        cache_saved: bool = False,
        error: str | None = None,
    ) -> dict:
        """Build a consistent enriched movie response."""

        result = dict(movie)

        result["tmdb_metadata"] = (
            metadata.to_dict()
            if metadata is not None
            else None
        )

        result["tmdb_metadata_available"] = (
            metadata is not None
        )

        result["tmdb_metadata_source"] = source

        result["tmdb_enrichment_status"] = status

        result["tmdb_identity_validation"] = (
            identity_validation
        )

        result["tmdb_cache_saved"] = cache_saved

        result["tmdb_error"] = error

        result["tmdb_directors"] = (
            list(metadata.director_names)
            if metadata is not None
            else []
        )

        result["tmdb_trailer_url"] = (
            metadata.trailer_url
            if metadata is not None
            else None
        )

        return result

    # ========================================================
    # 11. STALE CACHE FALLBACK
    # ========================================================

    def _get_stale_result(
        self,
        movie: dict,
        tmdb_id: int,
        language: str,
        error: str,
    ) -> dict | None:
        """Use previously cached metadata after a temporary failure."""

        metadata = self._read_cached_metadata(
            tmdb_id=tmdb_id,
            language=language,
            allow_expired=True,
        )

        if metadata is None:
            return None

        try:
            identity_validation = (
                self._validate_movie_identity(
                    movie,
                    metadata,
                )
            )

        except MovieIdentityError:
            return None

        return self._build_result(
            movie=movie,
            metadata=metadata,
            source="stale_cache",
            status="stale",
            identity_validation=identity_validation,
            error=error,
        )

    # ========================================================
    # 12. MOVIE ENRICHMENT
    # ========================================================

    def enrich_movie(
        self,
        movie_id: int,
        language: str = DEFAULT_LANGUAGE,
        force_refresh: bool = False,
        allow_stale: bool = False,
    ) -> dict | None:
        """Enrich a catalog movie with external TMDB metadata."""

        self._validate_movie_id(movie_id)

        language = self._normalize_language(
            language
        )

        self._validate_boolean(
            force_refresh,
            "Force refresh",
        )

        self._validate_boolean(
            allow_stale,
            "Allow stale",
        )

        # Retrieve the original MovieLens catalog record.
        movie = self.repository.get_movie_by_id(
            movie_id
        )

        if movie is None:
            return None

        tmdb_id = self._get_tmdb_id(movie)

        if tmdb_id is None:
            return self._build_result(
                movie=movie,
                status="missing_tmdb_id",
                error="No valid TMDB identifier is available.",
            )

        # Prefer valid cached metadata unless explicitly refreshed.
        if not force_refresh:

            cached_metadata = self._read_cached_metadata(
                tmdb_id=tmdb_id,
                language=language,
            )

            if cached_metadata is not None:

                try:
                    identity_validation = (
                        self._validate_movie_identity(
                            movie,
                            cached_metadata,
                        )
                    )

                except MovieIdentityError:
                    LOGGER.warning(
                        "Cached metadata identity mismatch for movie %s.",
                        movie_id,
                    )

                else:
                    return self._build_result(
                        movie=movie,
                        metadata=cached_metadata,
                        source="cache",
                        status="available",
                        identity_validation=identity_validation,
                    )

        # Fetch fresh metadata when the cache cannot be used.
        try:
            raw_data, metadata = self._fetch_movie_metadata(
                tmdb_id=tmdb_id,
                language=language,
            )

            identity_validation = (
                self._validate_movie_identity(
                    movie,
                    metadata,
                )
            )

        except TMDBNotFoundError:
            return self._build_result(
                movie=movie,
                status="tmdb_not_found",
                error="The movie was not found in TMDB.",
            )

        except MovieIdentityError:
            return self._build_result(
                movie=movie,
                status="identity_mismatch",
                error="External metadata does not match the catalog movie.",
            )

        except (
            TMDBConnectionError,
            TMDBRateLimitError,
            TMDBServerError,
        ):
            error = "TMDB is temporarily unavailable."

            if allow_stale:
                stale_result = self._get_stale_result(
                    movie=movie,
                    tmdb_id=tmdb_id,
                    language=language,
                    error=error,
                )

                if stale_result is not None:
                    return stale_result

            return self._build_result(
                movie=movie,
                status="temporarily_unavailable",
                error=error,
            )

        except TMDBResponseError:
            return self._build_result(
                movie=movie,
                status="invalid_response",
                error="TMDB returned invalid movie metadata.",
            )

        except TMDBError:
            return self._build_result(
                movie=movie,
                status="tmdb_error",
                error="Unable to retrieve TMDB movie metadata.",
            )

        # Cache metadata only after successful identity checks.
        cache_saved = self._store_cached_metadata(
            tmdb_id=tmdb_id,
            data=raw_data,
            language=language,
        )

        return self._build_result(
            movie=movie,
            metadata=metadata,
            source="tmdb",
            status="available",
            identity_validation=identity_validation,
            cache_saved=cache_saved,
        )

    # ========================================================
    # 13. CACHE STATISTICS
    # ========================================================

    def get_cache_stats(self) -> dict:
        """Return current metadata cache statistics."""

        return self.cache.get_stats()
