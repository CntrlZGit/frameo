
# FRAMEO — Backend API Architecture

> Intelligent Movie Discovery Platform
>
> Your next favorite movie.
>
> Developed by CntrlZ

---

## 1. Overview

Frameo provides a REST API built with FastAPI that exposes the movie catalog, machine learning recommendation algorithms, external movie metadata, and generative AI capabilities through a unified backend.

The backend acts as the communication layer between the underlying data infrastructure and the future frontend application.

Its primary objectives are:

- Provide consistent REST API contracts.
- Expose movie discovery and recommendation capabilities.
- Validate incoming requests and outgoing responses.
- Manage shared application resources efficiently.
- Protect external integrations from excessive usage.
- Provide standardized error responses.
- Support local development and production deployment.
- Maintain compatibility with existing Frameo components.

The backend was implemented during Phase 30 of the Frameo development roadmap.

---

## 2. Technology Stack

| Technology | Responsibility |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API framework |
| Uvicorn | ASGI application server |
| Starlette | HTTP middleware and application infrastructure |
| Pydantic | Request and response validation |
| SQLite | Catalog, cache, and quota persistence |
| NumPy | Recommendation model computation |
| Pandas | Dataset processing |
| HTTPX | TMDB HTTP communication |
| Google Gen AI SDK | Gemini integration |
| python-dotenv | Environment configuration |
| pytest | Automated testing |

The backend reuses the data processing, storage, recommendation, and integration components developed during previous phases.

---

## 3. Backend Architecture

The API follows a modular architecture with separate responsibilities for configuration, resource management, validation, routing, security, and domain services.

```mermaid
flowchart TD
    A[Frontend Application] --> B[FastAPI Backend]
    B --> C[CORS Middleware]
    C --> D[Security Middleware]
    D --> E[REST API Routers]
    E --> F[Pydantic Schemas]
    E --> G[Application Resources]
    G --> H[Movie Repository]
    G --> I[Recommendation Engine]
    G --> J[TMDB Service]
    G --> K[Gemini Service]
    H --> L[(SQLite Catalog)]
    I --> L
    J --> M[(TMDB Cache)]
    K --> N[(Gemini Cache)]
    J --> O[Provider Quota Manager]
    K --> O
    O --> P[(Persistent Quota Database)]
    J --> Q[TMDB API]
    K --> R[Gemini API]
```

CORS middleware is optional and depends on the configured allowed origins.

Security middleware is registered independently of CORS and remains active in both development and production.

---

## 4. Directory Structure

```text
src/frameo/
├── api/
│   ├── __init__.py
│   ├── app.py
│   ├── config.py
│   ├── dependencies.py
│   ├── exceptions.py
│   ├── openapi.py
│   ├── security.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── health.py
│   │   ├── movies.py
│   │   ├── recommendations.py
│   │   ├── tmdb.py
│   │   └── gemini.py
│   └── schemas/
│       ├── __init__.py
│       ├── common.py
│       ├── movies.py
│       ├── recommendations.py
│       ├── tmdb.py
│       └── gemini.py
├── integrations/
│   ├── quota.py
│   ├── tmdb/
│   └── gemini/
├── recommendations/
└── storage/
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| app.py | Application factory and lifecycle |
| config.py | Validated application configuration |
| dependencies.py | Shared resource management |
| exceptions.py | Centralized error handling |
| openapi.py | Custom OpenAPI generation |
| security.py | Authentication and request protection |
| routers/ | REST API endpoint implementations |
| schemas/ | Public request and response contracts |
| integrations/quota.py | Persistent provider request quotas |

---

## 5. Application Factory

The application is created through the `create_app()` factory.

```python
from frameo.api.app import create_app
from frameo.api.config import APIConfig

config = APIConfig(
    environment="development",
    tmdb_enabled=False,
    gemini_enabled=False,
)

app = create_app(config)
```

The factory supports explicit configuration objects and environment-based configuration.

Its responsibilities include:

- Creating the FastAPI application.
- Configuring application metadata.
- Registering the lifespan handler.
- Initializing application state.
- Registering security middleware.
- Registering optional CORS middleware.
- Registering exception handlers.
- Including API routers.
- Configuring custom OpenAPI generation.

The default application instance is exposed as:

```python
app = create_app()
```

---

## 6. Application Lifecycle

Frameo uses an asynchronous lifespan context manager to manage shared application resources.

### Startup

During startup, the application:

1. Loads its validated configuration.
2. Checks that the catalog database exists.
3. Creates the application resource manager.
4. Marks the application as started.

Recommendation models are not initialized during startup.

### Shutdown

During shutdown, the application:

1. Closes the application resource manager.
2. Releases its shared resource references.
3. Clears the application resource state.
4. Marks the application as stopped.

The application refuses to start when the configured catalog database file does not exist.

Database schema availability is additionally checked by the health and readiness endpoints.

---

## 7. Dependency Injection and Resource Management

The `ApplicationResources` class manages resources associated with an individual application instance.

Shared resources include:

- Movie repository.
- Popularity recommender.
- Content-based recommender.
- Collaborative recommender.
- Hybrid recommender.
- Persistent provider quota manager.

Resources are initialized lazily and reused by subsequent requests.

Thread synchronization protects shared resource initialization.

TMDB and Gemini services are created as required by individual requests, while the persistent quota manager is shared within the application.

Gemini service dependencies include request-level cleanup.

### Lazy Recommendation Initialization

Recommendation endpoints retrieve the application resource manager before requesting a recommendation model.

The model is obtained only after request parameters and relevant catalog references have been validated.

```mermaid
flowchart TD
    A[Incoming Request] --> B[Security Middleware]
    B --> C[Request Validation]
    C --> D{Valid Request}
    D -->|No| E[Controlled Error Response]
    D -->|Yes| F[Catalog Validation]
    F --> G{Valid Catalog References}
    G -->|No| E
    G -->|Yes| H[Initialize or Reuse Model]
    H --> I[Generate Recommendations]
    I --> J[Validate Response]
    J --> K[Return JSON]
```

This design prevents invalid requests from unnecessarily initializing computationally expensive recommendation models.

---

## 8. API Configuration

The backend uses a validated configuration object represented by `APIConfig`.

Supported environments:

- development
- testing
- production

Environment variables are loaded using `python-dotenv`.

Existing process environment variables take precedence over values loaded from a dotenv file.

### Configuration Variables

| Variable | Development Default |
|---|---|
| FRAMEO_APP_NAME | Frameo |
| FRAMEO_APP_DESCRIPTION | Intelligent movie discovery platform powered by data and AI. |
| FRAMEO_APP_VERSION | 0.1.0 |
| FRAMEO_ENVIRONMENT | development |
| FRAMEO_API_PREFIX | /api/v1 |
| FRAMEO_HOST | 127.0.0.1 |
| FRAMEO_PORT | 8000 |
| FRAMEO_DEBUG | false |
| FRAMEO_DATABASE_PATH | data/processed/frameo.db |
| FRAMEO_TMDB_CACHE_PATH | data/processed/tmdb_cache.db |
| FRAMEO_GEMINI_CACHE_PATH | data/processed/gemini_cache.db |
| FRAMEO_DEFAULT_PAGE_SIZE | 20 |
| FRAMEO_MAX_PAGE_SIZE | 100 |
| FRAMEO_CORS_ORIGINS | Local development origins |
| FRAMEO_CORS_ALLOW_CREDENTIALS | false |
| FRAMEO_DOCS_ENABLED | true |
| FRAMEO_TMDB_ENABLED | true |
| FRAMEO_GEMINI_ENABLED | true |
| FRAMEO_API_ACCESS_TOKEN | Not configured |

External integrations also use:

- TMDB_READ_ACCESS_TOKEN
- GEMINI_API_KEY

Real credentials must never be committed to version control.

The `.env.example` file provides a configuration template containing placeholder credentials.

### Production Defaults

When configuration is loaded from the environment in production, and the corresponding variables are not explicitly overridden:

- Debug mode is disabled.
- Interactive API documentation is disabled.
- CORS origins are empty.
- TMDB integration is disabled.
- Gemini integration is disabled.

Debug mode is explicitly rejected in production.

Direct construction of `APIConfig` does not automatically replace every development default with its production equivalent.

Production configuration must therefore be reviewed explicitly.

---

## 9. Running the Backend

Activate the project virtual environment.

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the project and its development dependencies if necessary.

```powershell
python -m pip install -e ".[dev]"
```

Ensure the processed catalog database exists.

Start the application.

```powershell
python -m uvicorn frameo.api.app:app --host 127.0.0.1 --port 8000
```

The local application is available at:

```text
http://127.0.0.1:8000
```

Development mode with automatic reload:

```powershell
python -m uvicorn frameo.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Automatic reload is intended for local development only.

The server host and port supplied to Uvicorn must match the intended deployment configuration.

---

## 10. API Documentation

When documentation is enabled, FastAPI provides:

| Documentation | URL |
|---|---|
| Swagger UI | /docs |
| ReDoc | /redoc |
| OpenAPI Specification | /openapi.json |

The custom OpenAPI implementation standardizes documented error response schemas and validates references to shared components.

The generated specification is cached for subsequent requests.

The OpenAPI document does not yet describe every possible response produced by security middleware.

---

## 11. REST API Endpoint Reference

Default API prefix:

```text
/api/v1
```

The application exposes 24 functional endpoints, including the unversioned root endpoint.

### Application

| Method | Endpoint | Description |
|---|---|---|
| GET | / | Application metadata |

### Health

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/health | Application and service health |
| GET | /api/v1/health/live | Application liveness |
| GET | /api/v1/health/ready | Application readiness |

### Movies

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/movies | Search and filter movies |
| GET | /api/v1/movies/popular | Popular movies |
| GET | /api/v1/movies/top-rated | Top-rated movies |
| GET | /api/v1/movies/genres | Available movie genres |
| GET | /api/v1/movies/stats | Catalog statistics |
| GET | /api/v1/movies/{movie_id} | Movie details |
| GET | /api/v1/movies/{movie_id}/ratings | Movie rating distribution |

### Recommendations

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/recommendations/popularity | Bayesian popularity recommendations |
| GET | /api/v1/recommendations/content/{movie_id} | Content-based recommendations |
| GET | /api/v1/recommendations/similarity/{movie_id_a}/{movie_id_b} | Movie similarity |
| POST | /api/v1/recommendations/collaborative | Collaborative recommendations |
| POST | /api/v1/recommendations/hybrid | Hybrid recommendations |
| GET | /api/v1/recommendations/cold-start | Cold-start recommendations |

### TMDB

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/tmdb/attribution | Provider attribution |
| GET | /api/v1/tmdb/movies/{movie_id} | External movie metadata |

### Gemini

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/gemini/disclosure | AI content disclosure |
| POST | /api/v1/gemini/synopsis/{movie_id} | Generate a movie synopsis |
| POST | /api/v1/gemini/search | Natural language movie search |
| POST | /api/v1/gemini/explanation/{movie_id} | Generate recommendation explanation |
| POST | /api/v1/gemini/assistant | Conversational movie assistant |

---

## 12. Movie Catalog API

The movie catalog API provides access to the processed MovieLens dataset through the SQLite repository.

Supported search parameters include:

| Parameter | Description |
|---|---|
| title | Movie title search |
| genre | Genre filter |
| year_from | Minimum release year |
| year_to | Maximum release year |
| min_rating | Minimum average rating |
| min_votes | Minimum rating count |
| sort_by | Sorting strategy |
| limit | Maximum returned items |
| offset | Pagination offset |

Supported sorting strategies:

- title
- newest
- oldest
- rating
- popularity

Example:

```http
GET /api/v1/movies?genre=Sci-Fi&min_rating=4.0&limit=10
```

Movie details include local catalog metadata, genres, rating statistics, external identifiers, and available tags.

Rating distributions contain ten rating intervals corresponding to the MovieLens rating scale from 0.5 to 5.0.

Historical MovieLens users are dataset entities, not registered Frameo application accounts.

---

## 13. Recommendation API

The backend exposes four recommendation strategies.

### Popularity

Uses Bayesian weighted ratings to account for rating averages and historical rating counts.

### Content-Based

Uses cosine similarity between movie genre and tag feature vectors.

### Collaborative

Uses historical user rating patterns to generate personalized recommendations from an explicit rating profile.

### Hybrid

Combines collaborative, content-based, and popularity signals.

Default optimized hybrid weights:

| Component | Weight |
|---|---:|
| Collaborative | 0.20 |
| Content-Based | 0.20 |
| Popularity | 0.60 |

The hybrid model dynamically accounts for available recommendation signals.

### Cold Start

Provides recommendations when a personal rating profile is unavailable.

### Personal Rating Profile

Collaborative and hybrid endpoints accept a temporary rating profile.

Example:

```json
{
  "profile": {
    "ratings": [
      {
        "movie_id": 2571,
        "rating": 5.0
      },
      {
        "movie_id": 260,
        "rating": 4.5
      },
      {
        "movie_id": 1,
        "rating": 2.0
      }
    ]
  },
  "limit": 10,
  "min_votes": 0,
  "min_support": 2
}
```

The backend validates movie identifiers and rejects duplicate or unknown catalog movies.

Valid personal rating profiles are converted into the internal mapping expected by the recommendation algorithms.

At this development stage, profiles are supplied with each request and are not persisted as registered user accounts.

---

## 14. Request and Response Validation

Pydantic schemas define the public API contracts.

Request schemas reject unexpected fields and validate relevant numerical, textual, and structural constraints.

Response schemas validate outgoing data before serialization.

The API separates public data contracts from internal domain representations.

### Numeric Boundaries

| Parameter | Minimum | Maximum |
|---|---:|---:|
| Positive integer | 1 | 9223372036854775807 |
| Non-negative integer | 0 | 9223372036854775807 |
| Page size | 1 | 100 |
| Pagination offset | 0 | 100000 |
| Movie rating | 0.5 | 5.0 |
| Release year | 1800 | 2100 |
| Normalized score | 0.0 | 1.0 |
| Profile ratings | 1 | 500 |

Movie ratings supplied in personal profiles must use valid half-star increments.

Integer boundaries protect database operations from values outside SQLite's signed 64-bit integer range.

Pagination offsets are restricted independently to prevent excessive database offsets and unsafe pagination arithmetic.

---

## 15. Pagination

Paginated endpoints return a collection of items and pagination metadata.

Illustrative response:

```json
{
  "items": [
    {
      "movie_id": 1,
      "title": "Toy Story (1995)"
    }
  ],
  "pagination": {
    "limit": 20,
    "offset": 0,
    "returned_count": 1,
    "has_more": false
  }
}
```

The item above is abbreviated for illustration.

Actual movie and recommendation responses contain the fields defined by their corresponding schemas.

Pagination metadata includes:

- Requested page size.
- Requested offset.
- Number of returned items.
- Availability of additional results.

The backend may perform an additional limited lookup to determine whether another page exists.

For recommendation endpoints, this lookup may require an additional recommendation computation.

---

## 16. TMDB Integration

The TMDB API exposes optional external movie metadata enrichment.

Available metadata may include:

- Movie overview.
- Posters and backdrops.
- Runtime.
- Cast and crew.
- Directors.
- Trailers.
- Production companies.
- External movie identifiers.

Example:

```http
GET /api/v1/tmdb/movies/1?language=en-US
```

The API supports an optional stale-cache fallback when external metadata cannot be retrieved temporarily.

Forced external metadata refresh is not exposed through this endpoint.

Local catalog information remains available through the catalog API independently of TMDB.

The enrichment endpoint can return catalog information without external metadata when the provider is unavailable.

Internal provider error details are replaced with controlled public messages.

Required attribution:

> This product uses the TMDB API but is not endorsed or certified by TMDB.

Provider usage conditions, attribution requirements, and deployment permissions must be reviewed before public distribution.

TMDB metadata is not used as input to the Gemini generation pipeline in the current architecture.

---

## 17. Gemini Integration

The Gemini API provides generative AI capabilities using local movie catalog information.

Supported operations:

- Movie synopsis generation.
- Natural language preference extraction.
- Catalog search.
- Recommendation explanation.
- Conversational movie assistance.

Default generation model:

```text
gemini-3.5-flash-lite
```

The default generation language is Spanish.

### Synopsis Generation

```http
POST /api/v1/gemini/synopsis/1
```

```json
{
  "language": "es-ES",
  "spoiler_free": true
}
```

Cached generations are preferred whenever available.

Forced synopsis regeneration is rejected by the public API.

### Natural Language Search

```http
POST /api/v1/gemini/search
```

```json
{
  "query": "Peliculas de ciencia ficcion con buenas valoraciones",
  "language": "es-ES",
  "limit": 10
}
```

The service converts the query into structured movie preferences and searches the local catalog.

### Recommendation Explanation

```http
POST /api/v1/gemini/explanation/1
```

```json
{
  "language": "es-ES",
  "preferences": {
    "genres": ["Animation", "Adventure"]
  }
}
```

The endpoint constructs its recommendation context from trusted local catalog information rather than accepting arbitrary recommendation scores from clients.

### Conversational Assistant

```http
POST /api/v1/gemini/assistant
```

```json
{
  "query": "Recomiendame una pelicula de ciencia ficcion",
  "language": "es-ES",
  "spoiler_free": true
}
```

The assistant supports supplied conversation history, preferences, and validated catalog movie identifiers.

Conversation history is not automatically persisted by the backend.

AI-generated content is identified as generated content and is not guaranteed to be factually correct.

---

## 18. Security Middleware

Frameo includes a custom ASGI security middleware.

Its responsibilities include:

- HTTP request rate limiting.
- Global integration request budgets.
- Concurrent request protection.
- Protected integration authentication.
- Declared request body size validation.
- Actual request body size validation.
- Request body reception timeout.
- Security response headers.
- Controlled rejection responses.

Security middleware is registered independently of CORS.

### Request Rate Limits

Default per-client rolling request limits:

| Request Group | Requests | Window |
|---|---:|---|
| General | 120 | 60 seconds |
| Recommendations | 30 | 60 seconds |
| TMDB | 10 | 60 seconds |
| Gemini | 3 | 60 seconds |

These groups are independently limited.

Health endpoints and OPTIONS requests are excluded from request rate accounting.

### Global Integration Budgets

| Integration | Admitted Requests | Rolling Window |
|---|---:|---|
| TMDB | 200 | 24 hours |
| Gemini | 20 | 24 hours |

These limits count admitted HTTP requests, not individual upstream provider attempts.

### Concurrent Request Limits

| Request Group | Maximum Concurrent Requests |
|---|---:|
| Recommendations | 2 |
| TMDB | 2 |
| Gemini | 1 |

Acquired concurrency permits are released when request processing terminates.

### HTTP Body Protection

| Protection | Default |
|---|---|
| Maximum body size | 128 KiB |
| Body reception timeout | 10 seconds |

The reception timeout applies to the complete request body rather than to individual fragments.

Empty body fragments are not accumulated.

Oversized requests are rejected with HTTP 413.

Body reception timeouts return HTTP 408.

### Security Headers

The middleware applies:

- X-Content-Type-Options
- X-Frame-Options
- Referrer-Policy
- Permissions-Policy

Sensitive integration responses receive a `Cache-Control: no-store` directive.

The middleware is intended as an application-level protection layer and does not replace deployment infrastructure security.

---

## 19. Integration Authentication

External integration endpoints are protected using a shared Bearer access token.

Authentication is required when:

- The application is running in production.
- An explicit API access token is configured.

Example authorization header:

```http
Authorization: Bearer YOUR_PRIVATE_ACCESS_TOKEN
```

Access tokens must contain at least 32 ASCII characters without whitespace.

Production requests are rejected when an integration is disabled or its access token is not configured.

Invalid or missing credentials return HTTP 401 when authentication is required and a token is configured.

Public catalog endpoints remain accessible independently of integration authentication.

The shared access token is not a complete user authentication system.

It must not be embedded in public browser JavaScript or distributed to untrusted clients.

A future user authentication and authorization layer is required before exposing protected features to individual public users.

---

## 20. Persistent Provider Quotas

The `ProviderQuotaManager` protects external integrations at the provider request level.

Unlike the HTTP middleware counters, provider quota reservations are persisted in SQLite.

Default provider quotas:

| Provider | Requests per Minute | Requests per Rolling 24 Hours |
|---|---:|---:|
| Gemini | 10 | 200 |
| TMDB | 20 | 1000 |

The quota database is automatically located alongside the configured catalog database.

Default location:

```text
data/processed/provider_quota.db
```

Each upstream request attempt requires an available quota reservation when the client is configured with the quota manager.

This includes retry attempts.

The manager uses SQLite transactions to coordinate concurrent reservations.

Denied reservations do not consume additional quota.

Successful reservations are conservatively retained even when an upstream operation subsequently fails.

Expired request records are removed during quota maintenance and reservation operations.

### Layered Usage Protection

```mermaid
flowchart TD
    A[Incoming Integration Request] --> B[HTTP Rate Limiting]
    B --> C[Global HTTP Budget]
    C --> D[Concurrency Protection]
    D --> E[Integration Service]
    E --> F{Cache Hit}
    F -->|Yes| G[Return Cached Response]
    F -->|No| H[Persistent Quota Reservation]
    H --> I{Quota Available}
    I -->|No| J[Controlled Provider Error]
    I -->|Yes| K[Upstream Request Attempt]
```

Persistent quotas survive application restarts when the underlying SQLite database is preserved.

Quota protection is designed to reduce usage risk and does not guarantee that external providers remain free of charge.

Provider quotas, token consumption, account billing settings, and service terms must be reviewed independently.

---

## 21. Centralized Error Handling

Frameo exposes standardized JSON error responses.

Example:

```json
{
  "error": {
    "code": "movie_not_found",
    "message": "Movie not found.",
    "details": []
  }
}
```

Validation errors may include structured field locations.

Example:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": [
      {
        "location": ["body", "profile"],
        "message": "A required field is missing.",
        "type": "missing"
      }
    ]
  }
}
```

Common HTTP status codes:

| Status | Meaning |
|---|---|
| 200 | Successful request |
| 400 | Invalid request |
| 401 | Authentication required |
| 404 | Resource not found |
| 405 | Method not allowed |
| 408 | Request body reception timeout |
| 413 | Request body exceeds permitted size |
| 422 | Request validation failed |
| 429 | Request capacity or provider quota exceeded |
| 500 | Unexpected internal error |
| 502 | Invalid upstream provider response |
| 503 | Service unavailable |
| 504 | Upstream provider timeout |

Error responses avoid exposing raw provider exceptions, internal stack traces, and uncontrolled database error details to clients.

Server-side diagnostic logs may contain additional exception information and must be appropriately protected.

### Retry-After

Rate-limit responses may include a `Retry-After` header.

Gemini quota and rate-limit errors preserve valid retry delays when available.

Retry delays are rounded upward to whole seconds.

This header indicates when another attempt may be appropriate and does not guarantee provider availability.

---

## 22. Health and Readiness Monitoring

Frameo exposes three monitoring endpoints.

### Liveness

```http
GET /api/v1/health/live
```

Indicates that the application can respond to HTTP requests.

### Readiness

```http
GET /api/v1/health/ready
```

Checks application resource availability and critical catalog database access.

### Overall Health

```http
GET /api/v1/health
```

Reports application and service health information.

Catalog checks use read-only database access.

External providers are not contacted solely to determine health status.

Optional integrations may be reported as disabled or not checked.

Health responses are not intended to be cached.

---

## 23. Automated Testing

The backend uses pytest for automated validation.

Seven test modules were added during Phase 30.

| Test File | Passed Tests |
|---|---:|
| test_api_config.py | 15 |
| test_api_schemas.py | 20 |
| test_api_movies.py | 21 |
| test_api_recommendations.py | 19 |
| test_api_integrations.py | 16 |
| test_api_security.py | 21 |
| test_provider_quota.py | 14 |
| Total | 126 |

Shared fixtures are defined in:

```text
tests/conftest.py
```

The fixtures provide:

- Temporary SQLite catalog.
- Isolated application configuration.
- Independent FastAPI application.
- Managed HTTP test client.
- API route prefix.
- Synthetic personal rating profile.

The temporary test catalog includes:

| Entity | Count |
|---|---:|
| Movies | 6 |
| Historical users | 4 |
| Ratings | 24 |
| Genres | 7 |
| Tags | 11 |
| External links | 6 |

External integration API tests use simulated services.

Quota tests use temporary SQLite databases, controlled clocks, and concurrent reservation scenarios.

The automated backend suites do not require live provider requests.

### Running Backend Tests

```powershell
python -m pytest tests/test_api_config.py tests/test_api_schemas.py tests/test_api_movies.py tests/test_api_recommendations.py tests/test_api_integrations.py tests/test_api_security.py tests/test_provider_quota.py -W error
```

### Full Regression Suite

```powershell
python -m pytest -W error
```

Verified regression result:

```text
5289 passed
```

### Cumulative Test Distribution

| Component | Passed Tests |
|---|---:|
| Data Pipeline | 126 |
| SQLite Storage | 201 |
| Recommendation Engine | 557 |
| Model Evaluation | 468 |
| TMDB Integration | 1105 |
| Gemini Integration | 2706 |
| FastAPI Backend | 126 |
| Total | 5289 |

The complete regression suite passed after the backend implementation.

Test counts represent executed test cases and do not represent a measured percentage of code coverage.

---

## 24. Important Corrections During Development

### Numeric Boundary Protection

Potential integer overflow scenarios were addressed by introducing shared numerical constraints for identifiers, counts, and pagination parameters.

Invalid values are rejected before reaching unsupported SQLite integer operations.

### Premature Recommendation Initialization

Invalid HTTP requests previously initialized recommendation models through endpoint dependencies.

The recommendation router was updated to retrieve models only after relevant request and catalog validation.

Subsequent tests confirmed that the evaluated invalid requests no longer initialize recommendation models.

### Security Middleware Registration

An incorrect indentation placed security middleware registration inside the optional CORS configuration block.

This caused security middleware to be absent when no CORS origins were configured.

The registration was moved outside the CORS condition.

Regression tests confirmed that security middleware is registered both with and without configured CORS origins.

### HTTP Body Reception Protection

A bounded reception timeout and empty-fragment filtering were introduced to reduce resource consumption during incomplete or excessive request body reception.

### Gemini Quota Responses

Quota exhaustion responses were updated to preserve valid retry delays through the `Retry-After` header.

---

## 25. Known Limitations

The current implementation is a functional backend foundation rather than a fully audited production system.

Known limitations include:

- Registered user accounts and persistent personal profiles have not been implemented.
- Shared integration authentication does not provide individual user authorization.
- The shared access token must not be exposed in public frontend code.
- HTTP rate and concurrency counters are maintained in process memory.
- Multiple server workers would maintain independent HTTP middleware counters.
- Persistent quota databases must survive deployment restarts.
- Provider quotas do not measure complete upstream token consumption or billing.
- Recommendation models consume memory when initialized.
- Recommendation pagination can require additional computations.
- Unexpected HTTP 500 responses may bypass some security and CORS response headers.
- OpenAPI does not document every middleware-generated response.
- Provider quota initialization and storage failure scenarios require additional integration-level coverage.
- Successful TMDB enrichment is not exhaustively covered by the new API test module.
- AI-generated content may contain factual inaccuracies.
- The historical MovieLens catalog does not represent a continuously updated movie database.
- External provider availability, quotas, and usage conditions can change.

These limitations must be considered during frontend development and production deployment.

---

## 26. Production Deployment Considerations

Before deploying Frameo publicly:

1. Configure the production environment explicitly.
2. Disable debug mode.
3. Configure trusted CORS origins.
4. Protect external integration credentials.
5. Configure a secure authentication mechanism.
6. Preserve SQLite catalog and quota storage.
7. Review available memory and CPU resources.
8. Configure HTTPS through the deployment infrastructure.
9. Review request timeouts and reverse proxy limits.
10. Verify external provider permissions and usage conditions.
11. Verify account billing and free-tier restrictions.
12. Execute the full automated regression suite.
13. Review dependency security and deployment configuration.

The current implementation does not require a paid infrastructure service during local development.

The project maintains a zero-cost development objective, subject to provider availability and service conditions.

---

## 27. Phase 30 Completion Summary

| Deliverable | Status |
|---|---|
| FastAPI application | Implemented |
| API configuration | Implemented |
| Application lifecycle | Implemented |
| Dependency injection | Implemented |
| Public API schemas | Implemented |
| REST endpoints | 24 implemented |
| API routers | 5 implemented |
| Centralized exception handling | Implemented |
| OpenAPI customization | Implemented |
| Security middleware | Implemented |
| Production integration authentication | Validated |
| Persistent provider quotas | Implemented |
| Numeric boundary protection | Validated |
| Lazy recommendation initialization | Validated |
| Environment configuration template | Completed |
| Shared testing fixtures | Completed |
| Backend automated tests | 126 passed |
| Full regression suite | 5289 passed |

The backend provides the foundation required for the next development phases.

Future work includes persistent user profiles, personalization, frontend development, system integration, deployment, and final portfolio documentation.

---

## 28. Related Documentation

- [Model Evaluation](model_evaluation.md)
- [TMDB Integration](tmdb_integration.md)
- [Gemini Integration](gemini_integration.md)

---

## Author

**Developed by CntrlZ**

FRAMEO — Intelligent Movie Discovery Platform

Your next favorite movie.
