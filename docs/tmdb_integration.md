
<!--
============================================================
FRAMEO — Intelligent Movie Discovery Platform
Developed by CntrlZ
============================================================
-->

# TMDB Integration

## 1. Overview

Frameo integrates The Movie Database (TMDB) API to enrich
its MovieLens catalog with additional cinematic metadata.

The integration provides on-demand metadata retrieval,
response normalization, movie identity validation,
persistent caching, and graceful error handling.

MovieLens remains the primary data source for the
recommendation engine. TMDB provides external metadata
for the movie discovery experience.

## 2. Objectives

- Enrich the existing MovieLens catalog.
- Retrieve detailed cinematic metadata.
- Preserve original MovieLens information.
- Minimize redundant external API requests.
- Validate external movie identifiers.
- Support multilingual metadata.
- Handle external service failures gracefully.
- Provide a reusable integration layer for the REST API.

## 3. Module Architecture

The integration is organized into seven independent modules.

```text
src/frameo/integrations/
├── __init__.py
└── tmdb/
    ├── __init__.py
    ├── config.py
    ├── exceptions.py
    ├── client.py
    ├── schemas.py
    ├── normalization.py
    ├── cache.py
    └── service.py
```

| Module | Responsibility |
| --- | --- |
| config.py | Authentication and API configuration |
| exceptions.py | Custom integration exceptions |
| client.py | HTTP communication and retry management |
| schemas.py | Standardized metadata models |
| normalization.py | Response validation and transformation |
| cache.py | Persistent SQLite metadata cache |
| service.py | MovieLens and TMDB orchestration |

## 4. Authentication and Configuration

Frameo authenticates using a TMDB read access token.

Credentials are loaded from environment variables using
python-dotenv.

### Environment Configuration

Create a local `.env` file using `.env.example` as a
reference:

```dotenv
TMDB_READ_ACCESS_TOKEN=your_tmdb_read_access_token_here
```

The `.env` file is excluded from version control.

Authentication credentials are not hardcoded into the
application source code.

### Default Configuration

| Parameter | Default |
| --- | --- |
| API base URL | https://api.themoviedb.org/3 |
| Image base URL | https://image.tmdb.org/t/p |
| Language | en-US |
| HTTP timeout | 15 seconds |
| Maximum retries | 3 |
| Initial retry delay | 1 second |
| Maximum retry wait | 60 seconds |

Configuration is represented by an immutable dataclass.

The access token is excluded from its string representation.

## 5. HTTP Client

The `TMDBClient` class provides a reusable synchronous
HTTP client built with HTTPX.

### Supported Operations

| Method | Operation |
| --- | --- |
| get_movie_details | Retrieve detailed movie metadata |
| get_movie_credits | Retrieve cast and crew |
| get_movie_videos | Retrieve trailers and videos |
| get_movie_metadata | Retrieve combined movie metadata |
| get_api_configuration | Retrieve TMDB system configuration |

The combined metadata operation uses the
`append_to_response` parameter to retrieve movie details,
credits, and videos within a single initial HTTP request.

### Retry Strategy

The client supports controlled retries for:

- Network connection failures.
- Request timeouts.
- HTTP 429 responses.
- HTTP 500 responses.
- HTTP 502 responses.
- HTTP 503 responses.
- HTTP 504 responses.

Retry delays use exponential backoff.

The `Retry-After` header is supported in both numeric
and HTTP-date formats.

Requests are not retried when the required waiting period
exceeds the configured maximum retry wait.

Authentication failures and missing resources do not
trigger retries.

### Resource Management

The client supports the context manager protocol:

```python
from frameo.integrations.tmdb.client import TMDBClient

with TMDBClient() as client:
    data = client.get_movie_metadata(550)
```

HTTP connections are closed automatically when leaving
the context manager.

## 6. Exception Architecture

The integration defines a structured exception hierarchy.

```text
TMDBError
├── TMDBConfigurationError
├── TMDBConnectionError
│   └── TMDBTimeoutError
├── TMDBAPIError
│   ├── TMDBAuthenticationError
│   ├── TMDBNotFoundError
│   ├── TMDBRateLimitError
│   └── TMDBServerError
├── TMDBResponseError
└── MovieEnrichmentError
    └── MovieIdentityError
```

The cache module additionally defines `TMDBCacheError`
for SQLite and serialization failures.

API exceptions preserve relevant HTTP status codes.

Rate-limit exceptions may include a parsed retry interval.

Public error messages avoid exposing authentication
credentials and raw HTTP error details.

## 7. Standardized Metadata Models

The schema layer uses immutable, slotted Python dataclasses.

### Available Models

- TMDBGenre
- TMDBCastMember
- TMDBCrewMember
- TMDBVideo
- TMDBProductionCompany
- TMDBMovieMetadata

The main movie metadata model contains:

- TMDB and IMDb identifiers.
- Localized and original titles.
- Overview and tagline.
- Release date and runtime.
- Original language and production status.
- Poster and backdrop paths.
- TMDB rating and vote count.
- Popularity.
- Budget and revenue.
- Genres.
- Cast and crew.
- Videos.
- Production companies.

### Derived Properties

The metadata model provides derived properties for:

- Release year.
- Genre names.
- Movie directors.
- Unique director names.
- Poster availability.
- Backdrop availability.
- Available trailers.
- Preferred YouTube trailer.
- Trailer URL.

Official YouTube trailers are preferred when available.

Metadata objects support dictionary serialization through
the `to_dict()` method.

## 8. Metadata Normalization

The normalization layer transforms external JSON
responses into standardized Frameo metadata objects.

```text
Raw TMDB JSON
      |
      v
Input Validation
      |
      v
Field Normalization
      |
      v
Collection Deduplication
      |
      v
TMDBMovieMetadata
```

### Validation Rules

The normalization layer performs:

- String cleaning.
- Integer and floating-point validation.
- Strict boolean interpretation.
- Calendar date validation.
- Timezone-aware datetime validation.
- IMDb identifier validation.
- Relative image path validation.
- Required field validation.
- Collection deduplication.
- Expected TMDB identifier verification.

Invalid essential fields raise `TMDBResponseError`.

Invalid optional fields are replaced with appropriate
default values.

Incomplete collection entries are discarded.

Cast members are sorted by billing order.

Distinct acting roles and production crew responsibilities
are preserved.

Zero-valued financial fields are interpreted as unavailable
information.

The original response is not modified during normalization.

## 9. Persistent SQLite Cache

Frameo uses a separate SQLite database for external
movie metadata.

```text
data/processed/tmdb_cache.db
```

The cache is independent from the primary MovieLens
database and is excluded from version control.

### Database Schema

Table: `tmdb_movie_cache`

| Column | SQLite Type | Description |
| --- | --- | --- |
| tmdb_id | INTEGER | TMDB movie identifier |
| language | TEXT | Requested metadata language |
| payload | TEXT | Validated raw JSON response |
| cached_at | REAL | Storage timestamp |
| expires_at | REAL | Expiration timestamp |

The composite primary key consists of `tmdb_id`
and `language`.

An index on `expires_at` supports expiration queries.

### Cache Configuration

| Parameter | Default |
| --- | --- |
| TTL | 604800 seconds |
| TTL in days | 7 |
| SQLite timeout | 10 seconds |
| Journal mode | WAL |
| Default language | en-US |

The TTL can be configured globally or individually
for each stored response.

### Cache Operations

| Method | Description |
| --- | --- |
| set | Validate and store metadata |
| get | Retrieve normalized metadata |
| get_raw | Retrieve stored JSON |
| exists | Check metadata availability |
| delete | Remove a movie-language entry |
| delete_expired | Remove expired entries |
| clear | Remove all cache entries |
| get_stats | Retrieve cache statistics |

Expired entries are excluded from normal retrieval.

An optional flag allows access to expired entries.

The cache supports parameterized SQL queries,
transaction management, connection cleanup, and
explicit error handling.

## 10. Movie Enrichment Service

The `MovieEnrichmentService` class coordinates the
MovieLens repository, TMDB client, normalization layer,
and SQLite cache.

### Enrichment Workflow

```text
MovieLens Movie ID
        |
        v
Movie Repository
        |
        v
Resolve TMDB Identifier
        |
        v
Check SQLite Cache
        |
   +----+----+
   |         |
Cache Hit  Cache Miss
   |         |
   |      TMDB API
   |         |
   |      Normalize
   |         |
   +----+----+
        |
        v
Validate Movie Identity
        |
        v
Store Fresh Validated Metadata
        |
        v
Return Enriched Movie
```

### Example

```python
from frameo.integrations.tmdb.service import (
    MovieEnrichmentService,
)

service = MovieEnrichmentService()

movie = service.enrich_movie(
    movie_id=1,
    language="en-US",
)
```

The service creates an HTTP client only when an
external request is required.

Movies are enriched on demand rather than through
bulk metadata retrieval.

### Service Parameters

| Parameter | Default | Description |
| --- | --- | --- |
| movie_id | Required | MovieLens identifier |
| language | en-US | Requested metadata language |
| force_refresh | False | Bypass active cache |
| allow_stale | False | Allow cached fallback on temporary errors |

## 11. Movie Identity Validation

External metadata is checked against the original
MovieLens record before being returned or cached.

Three identity validation levels are supported.

| Level | Evidence |
| --- | --- |
| imdb_id | Matching TMDB and IMDb identifiers |
| tmdb_id_and_release_year | Matching TMDB ID and compatible release year |
| tmdb_id | Existing catalog mapping only |

Matching IMDb identifiers provide stronger evidence
than release-year comparisons.

When IMDb identifiers are unavailable, the service
uses a configurable release-year tolerance.

The default tolerance is one year.

Conflicting IMDb identifiers are rejected.

Release-year compatibility alone does not guarantee
that two records represent the same movie.

## 12. Enrichment Response Structure

The original MovieLens response is preserved.

Additional fields describe the external metadata
and enrichment process.

| Field | Description |
| --- | --- |
| tmdb_metadata | Standardized metadata dictionary |
| tmdb_metadata_available | Metadata availability |
| tmdb_metadata_source | Metadata source |
| tmdb_enrichment_status | Enrichment result status |
| tmdb_identity_validation | Identity verification level |
| tmdb_cache_saved | Successful cache write indicator |
| tmdb_error | Integration error message |
| tmdb_directors | Unique director names |
| tmdb_trailer_url | Preferred trailer URL |

### Metadata Sources

- tmdb
- cache
- stale_cache

### Enrichment Statuses

| Status | Description |
| --- | --- |
| available | Metadata successfully retrieved |
| missing_tmdb_id | Missing or invalid external identifier |
| tmdb_not_found | External movie does not exist |
| identity_mismatch | External metadata conflicts with catalog identity |
| temporarily_unavailable | Temporary external service failure |
| invalid_response | Invalid external metadata |
| tmdb_error | Other integration error |
| stale | Previously cached metadata recovered |

Unknown MovieLens identifiers return `None`.

## 13. Graceful Degradation

Frameo preserves the original MovieLens catalog data
when external enrichment fails.

Temporary failures may optionally trigger recovery
from previously stored cache entries.

The fallback mechanism:

- Preserves original MovieLens information.
- Revalidates the identity of cached metadata.
- Reports the metadata source as `stale_cache`.
- Preserves the temporary error message.
- Does not renew the original cache expiration timestamp.

Stale fallback is disabled by default.

Cache read and write failures are logged without
preventing normal metadata retrieval where possible.

## 14. Rating Scale Separation

MovieLens and TMDB ratings remain independent.

| Source | Rating Scale |
| --- | --- |
| MovieLens | 0.5 to 5.0 |
| TMDB | 0.0 to 10.0 |

TMDB ratings are not substituted for MovieLens ratings.

The recommendation engine continues to use the
existing MovieLens-based models.

## 15. Automated Testing

All integration modules have dedicated test suites.

| Test Module | Passed |
| --- | ---: |
| test_tmdb_config.py | 85 |
| test_tmdb_exceptions.py | 89 |
| test_tmdb_client.py | 158 |
| test_tmdb_schemas.py | 180 |
| test_tmdb_normalization.py | 303 |
| test_tmdb_cache.py | 191 |
| test_tmdb_service.py | 99 |
| **Total TMDB Tests** | **1105** |

Tests cover:

- Configuration and credential handling.
- Exception hierarchy.
- HTTP endpoints and retries.
- Response validation.
- Metadata schemas.
- Normalization and deduplication.
- SQLite persistence.
- Cache expiration.
- Concurrent cache writes.
- Movie identity validation.
- External error handling.
- Stale metadata recovery.

HTTP requests are simulated using HTTPX MockTransport.

Cache tests use temporary SQLite databases.

Automated tests do not require real authentication
credentials or external API access.

### Full Regression Testing

The complete Frameo test suite was executed using:

```powershell
python -m pytest -q --tb=short -W error
```

Verified result:

```text
2457 passed
```

No failures or warnings were reported.

## 16. Real API Validation

The integration was manually validated against
real TMDB responses.

### Fight Club (1999)

| Field | Observed Value |
| --- | --- |
| TMDB ID | 550 |
| IMDb ID | tt0137523 |
| Runtime | 139 minutes |
| Director | David Fincher |
| TMDB rating | 8.437 |
| TMDB votes | 33451 |
| Cast members | 75 |
| Crew members | 188 |
| Videos | 3 |
| Production companies | 5 |

The normalization layer successfully converted the
response into a standardized metadata object.

### Toy Story (1995)

| Field | Observed Value |
| --- | --- |
| MovieLens ID | 1 |
| TMDB ID | 862 |
| IMDb ID | tt0114709 |
| Runtime | 81 minutes |
| Director | John Lasseter |
| MovieLens rating | 3.92 |
| MovieLens votes | 215 |
| TMDB rating | 7.99 |
| TMDB votes | 20884 |
| Cast members | 37 |
| Identity validation | imdb_id |
| Initial metadata source | tmdb |
| Subsequent metadata source | cache |

The second enrichment operation successfully retrieved
matching metadata from the temporary SQLite cache.

Temporary cache resources were removed after validation.

These values represent observed validation snapshots,
not permanently fixed external metadata.

## 17. Security Considerations

The integration implements:

- Environment-based credential management.
- Token exclusion from configuration representations.
- Explicit HTTP timeout configuration.
- Controlled retry behavior.
- Disabled automatic HTTP redirects.
- Parameterized SQLite queries.
- External identifier validation.
- Relative image path validation.
- Restricted YouTube URL construction.
- Sanitized integration error messages.
- Automatic HTTP and SQLite connection cleanup.

The integration does not expose credentials through
its standard enrichment response structure.

## 18. Known Limitations

- Metadata availability depends on TMDB.
- Some MovieLens records lack valid TMDB identifiers.
- Movie identity validation is not infallible.
- Image URLs and videos may become unavailable.
- Cache cleanup is not automatically scheduled.
- Cache storage has no configured maximum size.
- Stale metadata has no maximum fallback age.
- Concurrent requests may trigger duplicate API calls.
- The HTTP client uses synchronous requests.
- Production-level concurrency and load testing
  have not yet been performed.
- External provider usage remains subject to
  applicable API terms.

## 19. Future Improvements

Potential improvements include:

- Automated cache maintenance.
- Configurable stale metadata age limits.
- Request deduplication.
- Cache size management.
- Asynchronous HTTP communication.
- Integration monitoring and performance metrics.
- REST API endpoint integration.
- Frontend metadata presentation.
- Image URL generation.
- User-facing multilingual movie discovery.

## 20. Dependencies

The integration uses:

| Dependency | Purpose |
| --- | --- |
| httpx | HTTP communication |
| python-dotenv | Environment configuration |
| sqlite3 | Persistent metadata caching |
| dataclasses | Standardized data models |
| json | Metadata serialization |
| pytest | Automated testing |

SQLite, dataclasses, and JSON are provided by the
Python standard library.

## 21. External Data Attribution

Movie metadata is provided by The Movie Database.

Official website:

https://www.themoviedb.org/

Developer documentation:

https://developer.themoviedb.org/

Required attribution notice:

> This product uses the TMDB API but is not endorsed
> or certified by TMDB.

The approved TMDB logo and attribution notice should
be incorporated into the future web interface.

## 22. Implementation Status

The TMDB integration has been implemented and
technically validated through automated tests and
real API requests.

| Component | Status |
| --- | --- |
| Configuration | Implemented |
| Authentication | Implemented |
| Custom exceptions | Implemented |
| HTTP client | Implemented |
| Metadata schemas | Implemented |
| Metadata normalization | Implemented |
| SQLite cache | Implemented |
| Movie enrichment service | Implemented |
| Automated testing | Passed |
| Real API validation | Passed |
| Full regression testing | Passed |
| Production deployment | Pending |

---

**FRAMEO — Intelligent Movie Discovery Platform**

*Your next favorite movie.*

**Developed by CntrlZ**
