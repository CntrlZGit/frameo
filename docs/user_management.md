
# FRAMEO — User Management and Personalization

> Your next favorite movie.

**Developed by CntrlZ**

---

## 1. Overview

The Frameo user management module provides persistent user
accounts, secure authentication, personal movie collections,
and personalized movie recommendations.

The system extends the existing recommendation platform
without modifying the original MovieLens dataset.

### Core features

- User registration and authentication.
- Persistent user profiles.
- Secure password hashing.
- Expiring and revocable sessions.
- Personal movie preferences.
- Personal movie ratings.
- Favorite movies.
- Personal watchlists.
- Personalized recommendations.
- REST API integration.
- Request rate and concurrency protection.

---

## 2. Module Architecture

The user management system is organized into independent
components with clearly defined responsibilities.

| Component | Responsibility |
|---|---|
| database.py | Database initialization and schema management |
| security.py | Password hashing and session token security |
| exceptions.py | Domain-specific exceptions |
| schemas.py | Domain models and validation |
| repository.py | Persistent user data operations |
| service.py | Authentication and business logic |
| personalization.py | Personalized recommendation generation |
| __init__.py | Python package initialization |

### Architecture diagram

```mermaid
flowchart TD
    A[Frontend Client] --> B[FastAPI Security Middleware]
    B --> C[User REST Router]
    C --> D[User Service]
    C --> E[Personalization Service]
    D --> F[User Repository]
    D --> G[Authentication Security]
    F --> H[(User Database)]
    D --> I[Movie Repository]
    E --> D
    E --> J[Shared Recommendation Models]
    I --> K[(MovieLens Catalog)]
    J --> K
```

---

## 3. Database Architecture

Frameo maintains separate SQLite databases for historical
movie information and application user data.

| Database | Purpose |
|---|---|
| frameo.db | Historical MovieLens catalog |
| frameo_users.db | Application users and personal data |
| tmdb_cache.db | External movie metadata cache |
| gemini_cache.db | AI-generated content cache |
| provider_quota.db | Persistent provider request quotas |

Application user identifiers are independent of historical
MovieLens user identifiers.

The user database is initialized lazily when the user
management service is first requested.

### Database protections

- Foreign key enforcement.
- Unique usernames.
- Case-insensitive username uniqueness.
- Write-ahead logging.
- Schema version validation.
- Database path collision protection.
- Parameterized SQL queries.
- Automatic deletion of dependent account records.

---

## 4. User Database Schema

The user database contains six tables.

| Table | Responsibility |
|---|---|
| users | Account credentials and profile information |
| sessions | Hashed authentication tokens and expiration |
| preferences | Personal movie discovery preferences |
| ratings | Personal movie ratings |
| favorites | Favorite movie identifiers |
| watchlist | Movies saved for future viewing |

### Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    USERS ||--|| PREFERENCES : configures
    USERS ||--o{ RATINGS : submits
    USERS ||--o{ FAVORITES : saves
    USERS ||--o{ WATCHLIST : maintains

    USERS {
        integer user_id PK
        text username UK
        text password_hash
        text display_name
        integer is_active
        text created_at
        text updated_at
    }

    SESSIONS {
        text token_hash PK
        integer user_id FK
        integer created_at
        integer expires_at
    }

    PREFERENCES {
        integer user_id PK
        text favorite_genres
        text excluded_genres
        integer year_from
        integer year_to
        real min_rating
        text updated_at
    }

    RATINGS {
        integer user_id PK
        integer movie_id PK
        real rating
        text created_at
        text updated_at
    }

    FAVORITES {
        integer user_id PK
        integer movie_id PK
        text created_at
    }

    WATCHLIST {
        integer user_id PK
        integer movie_id PK
        text created_at
    }
```

Movie identifiers are validated against the separate movie
catalog at the service layer.

Cross-database foreign key constraints are not used.

---

## 5. Account Registration

Users register using three fields:

- Username.
- Password.
- Display name.

### Username requirements

- Between 3 and 32 characters.
- ASCII letters, numbers, and underscores.
- Normalized to lowercase.
- Unique across application accounts.

### Display name requirements

- Between 1 and 80 characters.
- Printable characters.
- Surrounding whitespace is normalized.

### Password requirements

- Between 12 and 128 characters.
- Cannot consist entirely of whitespace.
- Must support UTF-8 encoding.
- Original whitespace is preserved.
- Never stored as plaintext.

Email verification and external identity providers are
not required by the current implementation.

---

## 6. Password Security

Frameo uses the Python standard library scrypt implementation.

| Parameter | Value |
|---|---|
| Algorithm | scrypt |
| CPU and memory cost | 131072 |
| Block size | 8 |
| Parallelization | 1 |
| Random salt | 16 bytes |
| Derived key | 32 bytes |
| Maximum configured memory | 256 MiB |

Password hashes use a versioned storage format.

```text
scrypt$1$<salt>$<derived_key>
```

Each password receives an independently generated random salt.

Password verification uses constant-time comparison of
derived keys.

Authentication attempts for unknown valid usernames perform
dummy password verification to reduce timing differences.

Password hashing operations are protected by a process-local
concurrency gate.

API password fields use SecretStr and explicit preprocessing
to preserve the original password without whitespace
normalization.

---

## 7. Session Authentication

Authentication uses opaque bearer tokens rather than JWTs.

| Property | Value |
|---|---|
| Token randomness | 32 bytes |
| Encoded token length | 43 characters |
| Stored token digest | SHA-256 |
| Session duration | 7 days |
| Authentication scheme | Bearer |

Plaintext session tokens are returned when a session is issued.

Only the SHA-256 token digest is stored in the user database.

### Authentication flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant S as User Service
    participant D as User Database

    C->>A: POST /users/login
    A->>S: Validate credentials
    S->>D: Retrieve account and password hash
    D-->>S: Stored credentials
    S->>S: Verify password
    S->>S: Generate random session token
    S->>D: Store token digest and expiration
    S-->>A: Authenticated session
    A-->>C: Bearer token

    C->>A: Authorization Bearer token
    A->>S: Authenticate session
    S->>D: Find token digest
    D-->>S: Session information
    S->>S: Validate expiration and account
    S-->>A: Authenticated user
    A-->>C: Protected response
```

### Session revocation

Sessions can be revoked through:

- Individual logout.
- Global logout.
- Password modification.
- Account deletion.
- Session expiration.

Expired sessions are rejected and can be removed from
persistent storage.

Changing an account password revokes existing sessions.

---

## 8. Personal Movie Preferences

Users can configure persistent movie discovery preferences.

| Preference | Description |
|---|---|
| favorite_genres | Preferred movie genres |
| excluded_genres | Genres excluded from recommendations |
| year_from | Minimum release year |
| year_to | Maximum release year |
| min_rating | Minimum catalog average rating |

Genre names are validated against the movie catalog.

Genre matching is case-insensitive and stored using
canonical catalog names.

Favorite genres use inclusive OR matching.

Excluded genres act as strict exclusion filters.

Release year boundaries are inclusive.

Preferences can be reset by submitting an empty preference
object.

---

## 9. Personal Movie Ratings

Registered users can submit personal movie ratings.

Ratings are independent of historical MovieLens ratings.

### Rating rules

- Minimum rating: 0.5.
- Maximum rating: 5.0.
- Increment: 0.5.
- One rating per user and movie.
- Existing ratings can be updated or removed.
- Maximum of 500 personal ratings per account.

Personal ratings contribute to hybrid recommendation
generation.

The original catalog rating distribution is not modified
by personal user ratings.

---

## 10. Favorites and Watchlist

Users maintain two independent movie collections.

### Favorites

Movies saved as personal favorites.

### Watchlist

Movies saved for future viewing.

Both collections support:

- Adding movies.
- Listing saved movies.
- Removing movies.
- Duplicate prevention.
- Account-level isolation.
- A maximum of 500 entries per collection.

Adding an existing movie is idempotent.

Favorites and watchlist entries do not currently influence
recommendation scores.

---

## 11. Personalized Recommendations

The personalization service connects persistent user
profiles with the existing recommendation engine.

| User profile | Recommendation strategy |
|---|---|
| No ratings or preferences | Cold start |
| Preferences without ratings | Preference-based |
| Personal ratings | Hybrid |
| Ratings and preferences | Hybrid with preference filtering |

Cold-start and preference-based strategies use the
popularity recommendation model.

Users with valid personal ratings use the hybrid
recommendation model.

### Recommendation processing

1. Authenticate the user session.
2. Retrieve stored preferences.
3. Retrieve personal movie ratings.
4. Exclude invalid catalog references.
5. Select the recommendation strategy.
6. Generate ranked movie candidates.
7. Exclude previously rated movies.
8. Apply personal preference filters.
9. Apply pagination.
10. Return personalized results.

Historical MovieLens user identifiers are not used as
application account identifiers.

---

## 12. Shared Recommendation Resources

FastAPI manages shared application resources through
ApplicationResources.

The SharedPersonalizationService adapter provides access
to existing recommendation model instances.

This architecture avoids unnecessary duplication of
popularity and hybrid models within one application instance.

Models are initialized lazily when required.

The hybrid model is not initialized for cold-start users.

Application resources are released during shutdown.

---

## 13. REST API

All user endpoints are available under:

```text
/api/v1/users
```

The module introduces 21 HTTP operations across 14 paths.

### Authentication endpoints

| Method | Endpoint | Authentication |
|---|---|---|
| POST | /register | No |
| POST | /login | No |
| POST | /logout | Bearer |
| POST | /logout-all | Bearer |

### Account management endpoints

| Method | Endpoint |
|---|---|
| GET | /me |
| PATCH | /me |
| PUT | /me/password |
| DELETE | /me |

### Preference endpoints

| Method | Endpoint |
|---|---|
| GET | /me/preferences |
| PUT | /me/preferences |

### Rating endpoints

| Method | Endpoint |
|---|---|
| GET | /me/ratings |
| GET | /me/ratings/{movie_id} |
| PUT | /me/ratings/{movie_id} |
| DELETE | /me/ratings/{movie_id} |

### Favorite endpoints

| Method | Endpoint |
|---|---|
| GET | /me/favorites |
| PUT | /me/favorites/{movie_id} |
| DELETE | /me/favorites/{movie_id} |

### Watchlist endpoints

| Method | Endpoint |
|---|---|
| GET | /me/watchlist |
| PUT | /me/watchlist/{movie_id} |
| DELETE | /me/watchlist/{movie_id} |

### Recommendation endpoint

| Method | Endpoint |
|---|---|
| GET | /me/recommendations |

All account, preference, collection, and recommendation
endpoints require a bearer token.

---

## 14. API Usage Examples

The following examples use synthetic account credentials.

### Register an account

```http
POST /api/v1/users/register
Content-Type: application/json

{
    "username": "movie_fan",
    "password": "Frameo-Example-Password!",
    "display_name": "Movie Fan"
}
```

### Login

```http
POST /api/v1/users/login
Content-Type: application/json

{
    "username": "movie_fan",
    "password": "Frameo-Example-Password!"
}
```

### Retrieve the authenticated profile

```http
GET /api/v1/users/me
Authorization: Bearer <session_token>
```

### Update preferences

```http
PUT /api/v1/users/me/preferences
Authorization: Bearer <session_token>
Content-Type: application/json

{
    "favorite_genres": ["Sci-Fi", "Action"],
    "excluded_genres": ["Horror"],
    "year_from": 1990,
    "min_rating": 3.5
}
```

### Submit a personal rating

```http
PUT /api/v1/users/me/ratings/2571
Authorization: Bearer <session_token>
Content-Type: application/json

{
    "rating": 5.0
}
```

### Add a favorite movie

```http
PUT /api/v1/users/me/favorites/2571
Authorization: Bearer <session_token>
```

### Request personalized recommendations

```http
GET /api/v1/users/me/recommendations?limit=10&offset=0
Authorization: Bearer <session_token>
```

---

## 15. Error Handling

User domain exceptions are mapped to standardized
HTTP responses using the existing ErrorEnvelope schema.

| Error code | HTTP status |
|---|---|
| user_validation_error | 422 |
| invalid_credentials | 401 |
| invalid_session | 401 |
| expired_session | 401 |
| authentication_failed | 401 |
| user_inactive | 403 |
| user_not_found | 404 |
| movie_not_found | 404 |
| user_rating_not_found | 404 |
| username_already_exists | 409 |
| user_storage_unavailable | 503 |

### Example error response

```json
{
    "error": {
        "code": "invalid_session",
        "message": "The authentication session is invalid.",
        "details": []
    }
}
```

Public user errors use predefined messages rather than
raw domain exception contents.

Authentication errors include the WWW-Authenticate header.

---

## 16. Request Protection

The API security middleware classifies requests according
to their resource consumption.

| Group | Requests per IP per minute | Concurrent requests |
|---|---:|---:|
| General | 120 | Unlimited by group |
| Recommendations | 30 | 2 |
| TMDB | 10 | 2 |
| Gemini | 3 | 1 |
| User authentication | 10 | 1 |
| User management | 60 | 4 |

User authentication also has a shared process-wide budget
of 30 admitted requests per minute.

Registration, login, password changes, and account deletion
share the authentication protection group.

Personalized recommendations share the recommendation
protection group with the existing recommendation endpoints.

Rate-limited responses include HTTP 429 and Retry-After.

These limits are process-local and reset when the
application process restarts.

Persistent external provider quotas remain independent.

---

## 17. Privacy and Account Isolation

Personal endpoints identify accounts through authenticated
sessions rather than client-provided user identifiers.

The API does not expose password hashes through public
account schemas.

Personal responses passing through the security middleware
include:

```http
Cache-Control: no-store
```

User session tokens are independent of the private external
integration access token.

Account deletion removes associated application sessions,
preferences, ratings, favorites, and watchlist records.

Account deletion does not modify historical MovieLens data.

SQLite backups and previously allocated storage pages are
outside the scope of logical account deletion.

---

## 18. Frontend Integration

The API supports the following CORS methods:

- GET
- POST
- PUT
- PATCH
- DELETE
- OPTIONS

Allowed request headers include:

- Accept
- Authorization
- Content-Type

The following response headers are exposed through CORS:

- Retry-After
- WWW-Authenticate

Frontend applications must never embed the private external
integration access token in publicly accessible JavaScript.

Production frontend integration should use HTTPS and
appropriate session token storage protections.

---

## 19. Environment Configuration

The user database location can be configured through:

```dotenv
FRAMEO_USERS_DATABASE_PATH=data/processed/frameo_users.db
```

The default path is available without additional
environment configuration.

The user database path must differ from the catalog,
cache, and provider quota database paths.

The database is generated locally and is not intended
to be committed to version control.

---

## 20. Automated Testing

Phase 31 introduces four automated test modules.

| Test module | Passed tests |
|---|---:|
| test_users_security.py | 33 |
| test_users_repository.py | 24 |
| test_users_service.py | 23 |
| test_api_users.py | 31 |
| Total | 111 |

### Testing coverage areas

- Database initialization.
- Schema compatibility.
- Foreign key enforcement.
- Password hashing.
- Password whitespace preservation.
- Session token generation.
- Session expiration.
- Account registration.
- Duplicate username rejection.
- Account authentication.
- Session revocation.
- Account isolation.
- Profile management.
- Personal preferences.
- Rating persistence.
- Favorites and watchlist operations.
- Personalized recommendations.
- Recommendation pagination.
- REST API validation.
- Authentication rate limiting.
- CORS configuration.
- Account deletion.

Tests use isolated temporary databases and synthetic
account credentials.

No external API calls are required by the user test suite.

### Execute the user test suite

```bash
python -m pytest tests/test_users_security.py \
    tests/test_users_repository.py \
    tests/test_users_service.py \
    tests/test_api_users.py -q -W error
```

### Execute the complete regression suite

```bash
python -m pytest -q -W error
```

---

## 21. Regression Results

The complete automated regression suite passed after
the user management integration.

| Metric | Result |
|---|---:|
| Previous automated tests | 5289 |
| New automated tests | 111 |
| Total automated tests | 5400 |
| Failed tests | 0 |
| Test pass rate | 100% |
| Confirmed manual checks | 83 |
| User API operations | 21 |
| Total OpenAPI paths | 38 |
| Total OpenAPI schemas | 69 |
| Additional dependencies | 0 |

A passing regression suite confirms the tested behavior.

It does not establish complete security coverage or
production readiness.

---

## 22. Known Limitations

The current implementation has the following limitations:

- Username-based accounts without email verification.
- No automated password recovery.
- No multi-factor authentication.
- No OAuth or external identity providers.
- Process-local authentication and request limits.
- No distributed session coordination.
- No explicit per-account active session limit.
- No absolute storage quota for registered accounts.
- No independent security audit.
- No production load testing.
- No personalized recommendation quality benchmark.
- Favorites and watchlists do not influence model scores.
- Restrictive preferences may produce empty results.
- Repeated candidate pagination may increase inference cost.
- Catalog and personal data integrity is coordinated
  at the application layer.
- Persistent database backups require deployment planning.

The current locking strategy is designed for a
single-process application deployment.

Requests already in progress may finish after session
revocation.

Deployment on infrastructure without persistent storage
may result in loss of user account data.

---

## 23. Future Improvements

Potential future improvements include:

- Account recovery.
- Email verification.
- Multi-factor authentication.
- Distributed request protection.
- Account-specific authentication throttling.
- Session management dashboards.
- Session count restrictions.
- Database backup and recovery procedures.
- Personalized recommendation evaluation.
- Favorite and watchlist recommendation signals.
- Candidate ranking performance optimization.
- Additional security and concurrency testing.
- Account privacy and data export tools.

These improvements are not implemented in Phase 31.

---

## 24. Conclusion

The user management module extends Frameo from a movie
discovery backend into a platform with persistent personal
accounts and individualized recommendation experiences.

The implementation integrates SQLite persistence,
scrypt password hashing, opaque session authentication,
personal movie collections, and existing recommendation
models without introducing additional Python dependencies.

The complete project regression suite passed with
5400 automated tests.

The next development phase focuses on the frontend
experience and its integration with the existing backend.

---

**FRAMEO — Intelligent Movie Discovery Platform**

**Your next favorite movie.**

**Developed by CntrlZ**
