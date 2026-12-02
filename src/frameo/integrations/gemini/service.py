# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""High-level orchestration service for Gemini-powered movie discovery."""

from dataclasses import replace
from pathlib import Path
from typing import Any, Callable

from frameo.storage.repository import (
    MovieRepository,
)

from frameo.integrations.gemini.config import (
    GeminiConfig,
    load_gemini_config,
)

from frameo.integrations.gemini.client import (
    GeminiClient,
)

from frameo.integrations.gemini.exceptions import (
    GeminiError,
    GeminiConfigurationError,
    GeminiStructuredResponseError,
)

from frameo.integrations.gemini.cache import (
    GeminiCache,
    GeminiCacheError,
    GeminiCacheIntegrityError,
    DEFAULT_CACHE_PATH,
    generate_cache_key,
)

from frameo.integrations.gemini.prompts import (
    PromptRequest,
    MAX_CONTEXT_MOVIES,
    validate_language,
    build_synopsis_prompt,
    build_preference_prompt,
    build_recommendation_explanation_prompt,
    build_intent_prompt,
    build_assistant_prompt,
)

from frameo.integrations.gemini.schemas import (
    GeminiTokenUsage,
    GeminiGenerationMetadata,
    MoviePreferences,
    GeneratedMovieSynopsis,
    RecommendationExplanation,
    MovieAssistantResponse,
    SUPPORTED_ASSISTANT_INTENTS,
    validate_text,
    validate_integer,
    validate_boolean,
    validate_choice,
    validate_mapping,
    normalize_movie_ids,
    utc_now,
)


# ============================================================
# 01. SERVICE CONSTANTS
# ============================================================

DEFAULT_DATABASE_PATH = Path(
    "data/processed/frameo.db"
)

DEFAULT_SEARCH_PAGE_SIZE = 100

DEFAULT_ASSISTANT_MIN_VOTES = 10

CATALOG_ASSISTANT_INTENTS = (
    "movie_search",
    "recommendation",
    "movie_information",
    "recommendation_explanation",
)

PREFERENCE_ASSISTANT_INTENTS = (
    "movie_search",
    "recommendation",
    "movie_information",
)

RECOMMENDATION_CONTEXT_FIELDS = (
    "recommendation_type",
    "recommendation_reason",
    "hybrid_score",
    "collaborative_score",
    "content_score",
    "popularity_score",
    "similarity_score",
    "predicted_rating",
    "weighted_rating",
    "neighbor_support",
    "shared_genres",
)


# ============================================================
# 02. SERVICE EXCEPTIONS
# ============================================================

class GeminiServiceError(GeminiError):
    """Base exception for Gemini service operations."""


class GeminiMovieNotFoundError(GeminiServiceError):
    """Indicate that a requested movie is not in the catalog."""


class GeminiServiceClosedError(GeminiServiceError):
    """Indicate that an operation requires an open service."""


# ============================================================
# 03. SERVICE INITIALIZATION
# ============================================================

class GeminiService:
    """Coordinate Gemini generation and MovieLens catalog access."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
        cache_path: str | Path = DEFAULT_CACHE_PATH,
        config: GeminiConfig | None = None,
        repository: MovieRepository | None = None,
        cache: GeminiCache | None = None,
        client_factory: Callable[
            [GeminiConfig],
            GeminiClient,
        ] | None = None,
        cache_enabled: bool = True,
    ) -> None:

        validate_boolean(
            cache_enabled,
            "Cache enabled",
        )

        if config is not None and not isinstance(
            config,
            GeminiConfig,
        ):

            raise ValueError(
                "Config must be a GeminiConfig instance."
            )

        if client_factory is not None and not callable(
            client_factory
        ):

            raise ValueError(
                "Client factory must be callable."
            )

        self.database_path = Path(
            database_path
        )

        self.cache_path = Path(
            cache_path
        )

        self.repository = (
            repository
            if repository is not None
            else MovieRepository(self.database_path)
        )

        self.cache_enabled = cache_enabled

        self._config = config

        self._cache = cache

        self._client = None

        self._client_factory = (
            client_factory
            if client_factory is not None
            else GeminiClient
        )

        self._closed = False

        self._cache_hits = 0

        self._cache_misses = 0

        self._cache_writes = 0

        self._cache_errors = 0

    # ========================================================
    # 04. SERVICE LIFECYCLE
    # ========================================================

    @property
    def is_closed(self) -> bool:
        """Indicate whether the service has been closed."""

        return self._closed

    def _ensure_open(self) -> None:
        """Reject operations on a closed service."""

        if self._closed:

            raise GeminiServiceClosedError(
                "Gemini service is closed."
            )

    def close(self) -> None:
        """Close the underlying Gemini client."""

        if self._closed:

            return

        try:

            if self._client is not None:

                self._client.close()

        finally:

            self._closed = True

    def __enter__(self) -> "GeminiService":

        self._ensure_open()

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> None:

        self.close()

    # ========================================================
    # 05. LAZY CONFIGURATION AND CLIENT
    # ========================================================

    def _get_config(self) -> GeminiConfig:
        """Load Gemini configuration only when required."""

        self._ensure_open()

        if self._config is None:

            try:

                self._config = load_gemini_config()

            except (
                ValueError,
                TypeError,
                OSError,
            ):

                raise GeminiConfigurationError(
                    "Unable to load Gemini configuration."
                ) from None

        return self._config

    def _get_client(self) -> GeminiClient:
        """Create the Gemini client only when required."""

        self._ensure_open()

        if self._client is None:

            self._client = self._client_factory(
                self._get_config()
            )

        return self._client

    def _get_cache(self) -> GeminiCache | None:
        """Initialize the persistent cache when enabled."""

        self._ensure_open()

        if not self.cache_enabled:

            return None

        if self._cache is None:

            try:

                self._cache = GeminiCache(
                    database_path=self.cache_path
                )

            except GeminiCacheError:

                self._cache_errors += 1

                return None

        return self._cache

    # ========================================================
    # 06. LANGUAGE AND PROMPT CONFIGURATION
    # ========================================================

    def _resolve_language(
        self,
        language: str | None,
    ) -> str:
        """Resolve the requested response language."""

        if language is None:

            language = self._get_config().language

        return validate_language(language)

    def _prepare_request(
        self,
        request: PromptRequest,
    ) -> PromptRequest:
        """Apply the configured maximum output token budget."""

        config = self._get_config()

        max_output_tokens = min(
            request.max_output_tokens,
            config.max_output_tokens,
        )

        if max_output_tokens != request.max_output_tokens:

            return replace(
                request,
                max_output_tokens=max_output_tokens,
            )

        return request

    # ========================================================
    # 07. GENERATION METADATA
    # ========================================================

    def _build_generation_metadata(
        self,
        request: PromptRequest,
    ) -> GeminiGenerationMetadata:
        """Create metadata for a completed Gemini generation."""

        client = self._get_client()

        raw_usage = client.get_last_usage()

        usage = None

        if raw_usage is not None:

            usage = GeminiTokenUsage.from_dict(
                raw_usage
            )

        return GeminiGenerationMetadata(
            model=self._get_config().model,
            generated_at=utc_now(),
            language=request.language,
            source="gemini",
            usage=usage,
        )

    # ========================================================
    # 08. GENERATION EXECUTION
    # ========================================================

    def _generate_text(
        self,
        request: PromptRequest,
    ) -> tuple[str, GeminiGenerationMetadata]:
        """Execute a text generation request."""

        if request.is_structured:

            raise ValueError(
                "Structured prompts require JSON generation."
            )

        request = self._prepare_request(request)

        client = self._get_client()

        result = client.generate_text(
            **request.to_client_kwargs()
        )

        metadata = self._build_generation_metadata(
            request
        )

        return result, metadata

    def _generate_json(
        self,
        request: PromptRequest,
    ) -> tuple[
        dict[str, Any],
        GeminiGenerationMetadata,
    ]:
        """Execute a structured JSON generation request."""

        if not request.is_structured:

            raise ValueError(
                "JSON generation requires a structured prompt."
            )

        request = self._prepare_request(request)

        client = self._get_client()

        result = client.generate_json(
            **request.to_client_kwargs()
        )

        if not isinstance(result, dict):

            raise GeminiStructuredResponseError(
                "Gemini must return a JSON object."
            )

        metadata = self._build_generation_metadata(
            request
        )

        return result, metadata

    # ========================================================
    # 09. TRUSTED MOVIELENS CATALOG ACCESS
    # ========================================================

    def _get_movie(
        self,
        movie_id: int,
    ) -> dict[str, Any]:
        """Retrieve a movie from the local MovieLens catalog."""

        self._ensure_open()

        validated_movie_id = validate_integer(
            movie_id,
            "Movie identifier",
            minimum=1,
        )

        movie = self.repository.get_movie_by_id(
            validated_movie_id
        )

        if movie is None:

            raise GeminiMovieNotFoundError(
                "Requested movie was not found in the catalog."
            )

        return movie

    def _get_catalog_context(
        self,
        movie: dict[str, Any],
    ) -> dict[str, Any]:
        """Restrict movie context to supported MovieLens fields."""

        return {
            "movie_id": movie["movie_id"],
            "title": movie["title"],
            "release_year": movie.get("release_year"),
            "genres": movie.get("genres", []),
            "average_rating": movie.get("average_rating"),
            "rating_count": movie.get("rating_count", 0),
        }

    def _get_recommendation_context(
        self,
        recommendation: dict[str, Any],
    ) -> dict[str, Any]:
        """Combine trusted catalog metadata with recommendation scores."""

        if not isinstance(
            recommendation,
            dict,
        ):

            raise ValueError(
                "Recommendation must be a dictionary."
            )

        movie_id = validate_integer(
            recommendation.get("movie_id"),
            "Movie identifier",
            minimum=1,
        )

        movie = self._get_movie(
            movie_id
        )

        context = self._get_catalog_context(
            movie
        )

        for field_name in RECOMMENDATION_CONTEXT_FIELDS:

            if field_name in recommendation:

                context[field_name] = recommendation[
                    field_name
                ]

        return context

    # ========================================================
    # 10. CACHE LOOKUP
    # ========================================================

    def _read_cached_synopsis(
        self,
        request: PromptRequest,
        movie_id: int,
    ) -> GeneratedMovieSynopsis | None:
        """Retrieve a valid cached synopsis if available."""

        cache = self._get_cache()

        if cache is None:

            return None

        model = self._get_config().model

        try:

            result = cache.get(
                request=request,
                model=model,
                movie_id=movie_id,
            )

        except GeminiCacheIntegrityError:

            self._cache_errors += 1

            self._cache_misses += 1

            try:

                cache_key = generate_cache_key(
                    request=request,
                    model=model,
                    movie_id=movie_id,
                )

                cache.delete(cache_key)

            except GeminiCacheError:

                self._cache_errors += 1

            return None

        except GeminiCacheError:

            self._cache_errors += 1

            self._cache_misses += 1

            return None

        if result is None:

            self._cache_misses += 1

        else:

            self._cache_hits += 1

        return result

    def _store_cached_synopsis(
        self,
        request: PromptRequest,
        synopsis: GeneratedMovieSynopsis,
    ) -> None:
        """Persist a validated synopsis when caching is available."""

        cache = self._get_cache()

        if cache is None:

            return

        try:

            cache.set(
                request,
                synopsis,
            )

            self._cache_writes += 1

        except GeminiCacheError:

            self._cache_errors += 1

    # ========================================================
    # 11. AI-GENERATED MOVIE SYNOPSIS
    # ========================================================

    def generate_synopsis(
        self,
        movie_id: int,
        language: str | None = None,
        spoiler_free: bool = True,
        force_refresh: bool = False,
    ) -> GeneratedMovieSynopsis:
        """Generate or retrieve an AI-generated movie synopsis."""

        self._ensure_open()

        validate_boolean(
            spoiler_free,
            "Spoiler-free preference",
        )

        validate_boolean(
            force_refresh,
            "Force refresh",
        )

        movie = self._get_movie(
            movie_id
        )

        language = self._resolve_language(
            language
        )

        request = build_synopsis_prompt(
            self._get_catalog_context(movie),
            language=language,
            spoiler_free=spoiler_free,
        )

        request = self._prepare_request(
            request
        )

        if not force_refresh:

            cached_synopsis = self._read_cached_synopsis(
                request,
                movie_id,
            )

            if cached_synopsis is not None:

                return cached_synopsis

        text, metadata = self._generate_text(
            request
        )

        try:

            synopsis = GeneratedMovieSynopsis(
                movie_id=movie["movie_id"],
                title=movie["title"],
                release_year=movie.get("release_year"),
                synopsis=text,
                metadata=metadata,
                spoiler_free=spoiler_free,
            )

        except (
            ValueError,
            TypeError,
        ):

            raise GeminiStructuredResponseError(
                "Generated synopsis failed validation."
            ) from None

        self._store_cached_synopsis(
            request,
            synopsis,
        )

        return synopsis

    # ========================================================
    # 12. NATURAL LANGUAGE PREFERENCE EXTRACTION
    # ========================================================

    def extract_preferences(
        self,
        query: str,
        language: str | None = None,
        current_year: int | None = None,
        history: list[dict[str, str]] | None = None,
        *,
        default_min_votes: int = 0,
    ) -> MoviePreferences:
        """Extract validated movie filters from natural language."""

        self._ensure_open()

        validate_integer(
            default_min_votes,
            "Default minimum votes",
            minimum=0,
        )

        language = self._resolve_language(
            language
        )

        request = build_preference_prompt(
            query=query,
            language=language,
            current_year=current_year,
            **(
                {"history": history}
                if history is not None
                else {}
            ),
        )

        result, _ = self._generate_json(
            request
        )

        try:

            required_fields = set(
                request.response_schema["required"]
            )

            validate_mapping(
                result,
                allowed_fields=required_fields,
                required_fields=required_fields,
            )

            # Resolve only an unspecified minimum. Explicit zero and
            # other requested thresholds must remain unchanged.
            if result["min_votes"] is None:
                result = {
                    **result,
                    "min_votes": default_min_votes,
                }

            return MoviePreferences.from_dict(
                result
            )

        except (
            ValueError,
            TypeError,
        ):

            raise GeminiStructuredResponseError(
                "Generated movie preferences failed validation."
            ) from None

    # ========================================================
    # 13. LOCAL MOVIE FILTERING
    # ========================================================

    def _matches_preferences(
        self,
        movie: dict[str, Any],
        preferences: MoviePreferences,
    ) -> bool:
        """Apply additional genre and keyword filters."""

        movie_genres = {
            genre.casefold()
            for genre in movie.get("genres", [])
        }

        required_genres = {
            genre.casefold()
            for genre in preferences.genres
        }

        excluded_genres = {
            genre.casefold()
            for genre in preferences.excluded_genres
        }

        if not required_genres.issubset(
            movie_genres
        ):

            return False

        if movie_genres.intersection(
            excluded_genres
        ):

            return False

        if preferences.keywords:

            searchable_values = [
                movie["title"],
                movie.get("original_title") or "",
                *movie.get("genres", []),
            ]

            searchable_text = " ".join(
                searchable_values
            ).casefold()

            missing_keywords = [
                keyword
                for keyword in preferences.keywords
                if keyword not in searchable_text
            ]

            if missing_keywords:

                detailed_movie = self._get_movie(
                    movie["movie_id"]
                )

                tags = detailed_movie.get(
                    "tags",
                    [],
                )

                tag_text = " ".join(
                    item["tag"]
                    for item in tags
                    if isinstance(item, dict)
                    and isinstance(item.get("tag"), str)
                ).casefold()

                searchable_text = (
                    searchable_text
                    + " "
                    + tag_text
                )

                if not all(
                    keyword in searchable_text
                    for keyword in preferences.keywords
                ):

                    return False

        return True

    def search_movies_from_preferences(
        self,
        preferences: MoviePreferences,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search the local catalog using validated movie preferences."""

        self._ensure_open()

        if not isinstance(
            preferences,
            MoviePreferences,
        ):

            raise ValueError(
                "Preferences must be a MoviePreferences instance."
            )

        resolved_limit = (
            preferences.limit
            if limit is None
            else validate_integer(
                limit,
                "Search limit",
                minimum=1,
                maximum=100,
            )
        )

        primary_genre = (
            preferences.genres[0]
            if preferences.genres
            else None
        )

        results = []

        offset = 0

        while len(results) < resolved_limit:

            movies = self.repository.search_movies(
                title=preferences.title,
                genre=primary_genre,
                year_from=preferences.year_from,
                year_to=preferences.year_to,
                min_rating=preferences.min_rating,
                min_votes=preferences.min_votes,
                sort_by=preferences.sort_by,
                limit=DEFAULT_SEARCH_PAGE_SIZE,
                offset=offset,
            )

            if not movies:

                break

            for movie in movies:

                if not self._matches_preferences(
                    movie,
                    preferences,
                ):

                    continue

                results.append(movie)

                if len(results) >= resolved_limit:

                    break

            if len(movies) < DEFAULT_SEARCH_PAGE_SIZE:

                break

            offset += len(movies)

        return results

    def search_movies_from_query(
        self,
        query: str,
        language: str | None = None,
        current_year: int | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Convert natural language into a local catalog search."""

        self._ensure_open()

        if limit is not None:

            validate_integer(
                limit,
                "Search limit",
                minimum=1,
                maximum=100,
            )

        preferences = self.extract_preferences(
            query=query,
            language=language,
            current_year=current_year,
        )

        movies = self.search_movies_from_preferences(
            preferences,
            limit=limit,
        )

        return {
            "query": query.strip(),
            "preferences": preferences.to_dict(),
            "movies": movies,
            "result_count": len(movies),
        }

    # ========================================================
    # 14. RECOMMENDATION EXPLANATIONS
    # ========================================================

    def explain_recommendation(
        self,
        recommendation: dict[str, Any],
        preferences: MoviePreferences | None = None,
        language: str | None = None,
    ) -> RecommendationExplanation:
        """Generate an explanation using recommendation evidence."""

        self._ensure_open()

        language = self._resolve_language(
            language
        )

        context = self._get_recommendation_context(
            recommendation
        )

        request = build_recommendation_explanation_prompt(
            recommendation=context,
            preferences=preferences,
            language=language,
        )

        text, metadata = self._generate_text(
            request
        )

        movie_genres = set(
            context.get("genres", [])
        )

        matching_genres = (
            tuple(
                genre
                for genre in preferences.genres
                if genre in movie_genres
            )
            if preferences is not None
            else ()
        )

        try:

            return RecommendationExplanation(
                movie_id=context["movie_id"],
                title=context["title"],
                explanation=text,
                metadata=metadata,
                recommendation_type=context.get(
                    "recommendation_type",
                    "unavailable",
                ),
                matching_genres=matching_genres,
            )

        except (
            ValueError,
            TypeError,
        ):

            raise GeminiStructuredResponseError(
                "Generated recommendation explanation failed validation."
            ) from None

    # ========================================================
    # 15. INTENT RESPONSE VALIDATION
    # ========================================================

    def _validate_intent_response(
        self,
        result: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate the intent and clarification response."""

        fields = {
            "intent",
            "requires_clarification",
            "clarification_question",
        }

        try:

            result = validate_mapping(
                result,
                allowed_fields=fields,
                required_fields=fields,
            )

            intent = validate_choice(
                result["intent"],
                "Assistant intent",
                SUPPORTED_ASSISTANT_INTENTS,
            )

            requires_clarification = validate_boolean(
                result["requires_clarification"],
                "Requires clarification",
            )

            clarification_question = result[
                "clarification_question"
            ]

            if requires_clarification:

                clarification_question = validate_text(
                    clarification_question,
                    "Clarification question",
                    max_length=2000,
                )

            elif clarification_question is not None:

                raise ValueError(
                    "Unexpected clarification question."
                )

            return {
                "intent": intent,
                "requires_clarification": (
                    requires_clarification
                ),
                "clarification_question": (
                    clarification_question
                ),
            }

        except (
            ValueError,
            TypeError,
        ):

            raise GeminiStructuredResponseError(
                "Generated assistant intent failed validation."
            ) from None

    def _classify_intent(
        self,
        query: str,
        language: str,
        history: list[dict[str, str]] | None = None,
    ) -> tuple[
        dict[str, Any],
        GeminiGenerationMetadata,
    ]:
        """Classify a query and preserve its generation metadata."""

        request = build_intent_prompt(
            query=query,
            language=language,
            history=history,
        )

        result, metadata = self._generate_json(
            request
        )

        validated_result = self._validate_intent_response(
            result
        )

        return validated_result, metadata

    def classify_intent(
        self,
        query: str,
        language: str | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Classify the intention of a movie assistant query."""

        self._ensure_open()

        language = self._resolve_language(
            language
        )

        result, metadata = self._classify_intent(
            query=query,
            language=language,
            history=history,
        )

        return {
            **result,
            "metadata": metadata.to_dict(),
        }

    # ========================================================
    # 16. ASSISTANT CATALOG PREPARATION
    # ========================================================

    def _prepare_similarity_catalog(
        self,
        query: str,
        preferences: MoviePreferences,
    ) -> list[dict[str, Any]] | None:
        """Retrieve content-based candidates for similarity requests."""

        import re
        from frameo.recommendations.content_based import (
            ContentBasedRecommender,
        )

        match = re.search(
            r"(?:similar(?:es)?\s+(?:to|a)|"
            r"parecid[ao]s?\s+a|"
            r"movies\s+like|"
            r"pel[ií]culas\s+como)\s+(.+)",
            query,
            flags=re.IGNORECASE,
        )

        if match is None:
            return None

        reference_title = re.split(
            r"[,.;!?]|\s+(?:with|without|"
            r"focusing|centr.ndote|con|sin)\s+",
            match.group(1),
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip(" \"'")

        if not reference_title:
            return None

        # Handle leading articles in MovieLens titles.
        search_title = re.sub(
            r"^(?:the|a|an)\s+",
            "",
            reference_title,
            flags=re.IGNORECASE,
        ).strip()

        reference_movies = self.repository.search_movies(
            title=search_title,
            limit=100,
            offset=0,
        )

        def normalize_title(value: str) -> str:
            value = re.sub(
                r"\s*\(\d{4}\)\s*$",
                "",
                value,
            ).strip().casefold()

            for article in ("the", "a", "an"):
                suffix = ", " + article

                if value.endswith(suffix):
                    value = (
                        article
                        + " "
                        + value[:-len(suffix)]
                    )
                    break

            return " ".join(value.split())

        normalized_reference = normalize_title(
            reference_title
        )

        exact_matches = [
            movie
            for movie in reference_movies
            if normalize_title(movie["title"])
            == normalized_reference
        ]

        if len(exact_matches) != 1:
            return None

        reference_movie = exact_matches[0]

        recommender = ContentBasedRecommender(
            database_path=self.database_path,
        )

        candidates = recommender.recommend(
            movie_id=reference_movie["movie_id"],
            limit=100,
            min_similarity=0.1,
            min_votes=preferences.min_votes,
        )

        # Themes are soft matching signals for similarity
        # searches, not mandatory literal keyword matches.

        filters = replace(
            preferences,
            title=None,
            keywords=(),
        )

        results = []

        for movie in candidates:

            if movie["movie_id"] == reference_movie["movie_id"]:
                continue

            if not self._matches_preferences(movie, filters):
                continue

            year = movie.get("release_year")
            rating = movie.get("average_rating")
            votes = movie.get("rating_count", 0)

            if filters.year_from is not None:
                if year is None or year < filters.year_from:
                    continue

            if filters.year_to is not None:
                if year is None or year > filters.year_to:
                    continue

            if filters.min_rating is not None:
                if rating is None or rating < filters.min_rating:
                    continue

            if votes < filters.min_votes:
                continue

            results.append(
                self._get_catalog_context(movie)
            )

            if len(results) >= MAX_CONTEXT_MOVIES:
                break

        return results

    def _prepare_assistant_catalog(
        self,
        movie_ids: list[int] | tuple[int, ...] | None,
        preferences: MoviePreferences | None,
    ) -> list[dict[str, Any]]:
        """Prepare trusted and filtered assistant catalog context."""

        if movie_ids is None:

            if preferences is None:

                return []

            movies = self.search_movies_from_preferences(
                preferences,
                limit=MAX_CONTEXT_MOVIES,
            )

        else:

            validated_ids = normalize_movie_ids(
                movie_ids
            )

            if len(validated_ids) > MAX_CONTEXT_MOVIES:

                raise ValueError(
                    "Too many movies for assistant context."
                )

            movies = [
                self._get_movie(movie_id)
                for movie_id in validated_ids
            ]

            if preferences is not None:

                filtered_movies = []

                for movie in movies:

                    if not self._matches_preferences(
                        movie,
                        preferences,
                    ):

                        continue

                    year = movie.get("release_year")

                    rating = movie.get("average_rating")

                    votes = movie.get(
                        "rating_count",
                        0,
                    )

                    if preferences.title is not None:

                        if (
                            preferences.title.casefold()
                            not in movie["title"].casefold()
                        ):

                            continue

                    if preferences.year_from is not None:

                        if (
                            year is None
                            or year < preferences.year_from
                        ):

                            continue

                    if preferences.year_to is not None:

                        if (
                            year is None
                            or year > preferences.year_to
                        ):

                            continue

                    if preferences.min_rating is not None:

                        if (
                            rating is None
                            or rating < preferences.min_rating
                        ):

                            continue

                    if votes < preferences.min_votes:

                        continue

                    filtered_movies.append(movie)

                movies = filtered_movies[
                    :preferences.limit
                ]

        return [
            self._get_catalog_context(movie)
            for movie in movies
        ]

    # ========================================================
    # 17. ASSISTANT RESPONSE VALIDATION
    # ========================================================

    def _validate_assistant_response(
        self,
        result: dict[str, Any],
        query: str,
        intent: str,
        metadata: GeminiGenerationMetadata,
        preferences: MoviePreferences | None,
        catalog: list[dict[str, Any]],
    ) -> MovieAssistantResponse:
        """Validate assistant output and prevent invented movie IDs."""

        required_fields = {
            "answer",
            "intent",
            "recommended_movie_ids",
            "requires_clarification",
            "clarification_question",
        }

        try:

            result = validate_mapping(
                result,
                allowed_fields=required_fields,
                required_fields=required_fields,
            )

            if result["intent"] != intent:

                raise ValueError(
                    "Assistant intent does not match classification."
                )

            if not isinstance(
                result["recommended_movie_ids"],
                list,
            ):

                raise ValueError(
                    "Recommended movie identifiers must be a list."
                )

            recommended_movie_ids = normalize_movie_ids(
                result["recommended_movie_ids"]
            )

            if len(recommended_movie_ids) > MAX_CONTEXT_MOVIES:

                raise ValueError(
                    "Too many recommended movies."
                )

            allowed_movie_ids = {
                movie["movie_id"]
                for movie in catalog
            }

            if not set(
                recommended_movie_ids
            ).issubset(allowed_movie_ids):

                raise ValueError(
                    "Assistant returned movies outside its catalog context."
                )

            if (
                preferences is not None
                and len(recommended_movie_ids) > preferences.limit
            ):

                raise ValueError(
                    "Assistant exceeded the requested recommendation limit."
                )

            response = MovieAssistantResponse(
                query=query,
                answer=result["answer"],
                intent=intent,
                metadata=metadata,
                preferences=preferences,
                recommended_movie_ids=recommended_movie_ids,
                requires_clarification=result[
                    "requires_clarification"
                ],
                clarification_question=result[
                    "clarification_question"
                ],
            )

            if (
                response.requires_clarification
                and response.recommended_movie_ids
            ):

                raise ValueError(
                    "Clarification cannot include recommendations."
                )

            return response

        except (
            ValueError,
            TypeError,
        ):

            raise GeminiStructuredResponseError(
                "Generated assistant response failed validation."
            ) from None

    # ========================================================
    # 18. CONVERSATIONAL MOVIE ASSISTANT
    # ========================================================

    def ask_assistant(
        self,
        query: str,
        language: str | None = None,
        history: list[dict[str, str]] | None = None,
        preferences: MoviePreferences | None = None,
        movie_ids: list[int] | tuple[int, ...] | None = None,
        spoiler_free: bool = True,
        current_year: int | None = None,
    ) -> MovieAssistantResponse:
        """Answer movie queries using validated local catalog context."""

        self._ensure_open()

        query = validate_text(
            query,
            "Assistant query",
            max_length=2000,
        )

        validate_boolean(
            spoiler_free,
            "Spoiler-free preference",
        )

        if preferences is not None and not isinstance(
            preferences,
            MoviePreferences,
        ):

            raise ValueError(
                "Preferences must be a MoviePreferences instance."
            )

        if movie_ids is not None:

            movie_ids = normalize_movie_ids(
                movie_ids
            )

            if len(movie_ids) > MAX_CONTEXT_MOVIES:

                raise ValueError(
                    "Too many movies for assistant context."
                )

        language = self._resolve_language(
            language
        )

        classification, intent_metadata = self._classify_intent(
            query=query,
            language=language,
            history=history,
        )

        intent = classification["intent"]

        if classification["requires_clarification"]:

            question = classification[
                "clarification_question"
            ]

            return MovieAssistantResponse(
                query=query,
                answer=question,
                intent=intent,
                metadata=intent_metadata,
                preferences=preferences,
                recommended_movie_ids=(),
                requires_clarification=True,
                clarification_question=question,
            )

        resolved_preferences = preferences

        if (
            resolved_preferences is None
            and movie_ids is None
            and intent in PREFERENCE_ASSISTANT_INTENTS
        ):

            resolved_preferences = self.extract_preferences(
                query=query,
                language=language,
                current_year=current_year,
                **(
                    {"default_min_votes": DEFAULT_ASSISTANT_MIN_VOTES}
                    if intent == "recommendation"
                    else {}
                ),
                **(
                    {"history": history}
                    if history is not None
                    else {}
                ),
            )

        if intent in CATALOG_ASSISTANT_INTENTS:

            catalog = None

            if (
                intent == "recommendation"
                and movie_ids is None
                and resolved_preferences is not None
            ):
                catalog = self._prepare_similarity_catalog(
                    query=query,
                    preferences=resolved_preferences,
                )

            if catalog is None:
                catalog = self._prepare_assistant_catalog(
                    movie_ids=movie_ids,
                    preferences=resolved_preferences,
                )

        else:

            catalog = []

        request = build_assistant_prompt(
            query=query,
            movies=catalog,
            preferences=resolved_preferences,
            history=history,
            language=language,
            spoiler_free=spoiler_free,
        )

        result, metadata = self._generate_json(
            request
        )

        return self._validate_assistant_response(
            result=result,
            query=query,
            intent=intent,
            metadata=metadata,
            preferences=resolved_preferences,
            catalog=catalog,
        )

    # ========================================================
    # 19. API USAGE STATISTICS
    # ========================================================

    def get_usage_stats(self) -> dict[str, Any]:
        """Return API usage and local cache activity statistics."""

        if self._client is None:

            api_stats = {
                "request_count": 0,
                "successful_requests": 0,
                "failed_requests": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
            }

        else:

            api_stats = self._client.get_usage_stats()

        total_cache_lookups = (
            self._cache_hits
            + self._cache_misses
        )

        cache_hit_rate = (
            self._cache_hits / total_cache_lookups
            if total_cache_lookups > 0
            else 0.0
        )

        return {
            **api_stats,
            "cache_enabled": self.cache_enabled,
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "cache_writes": self._cache_writes,
            "cache_errors": self._cache_errors,
            "cache_hit_rate": round(
                cache_hit_rate,
                6,
            ),
            "client_initialized": self._client is not None,
            "service_closed": self._closed,
        }

    # ========================================================
    # 20. CACHE STATISTICS AND MAINTENANCE
    # ========================================================

    def get_cache_stats(
        self,
    ) -> dict[str, Any] | None:
        """Return persistent cache statistics when available."""

        self._ensure_open()

        cache = self._get_cache()

        if cache is None:

            return None

        return cache.get_stats()

    def clean_expired_cache(self) -> int:
        """Remove expired entries from the dedicated Gemini cache."""

        self._ensure_open()

        cache = self._get_cache()

        if cache is None:

            return 0

        return cache.delete_expired()
