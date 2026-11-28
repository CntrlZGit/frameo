
<!--
============================================================
FRAMEO — Intelligent Movie Discovery Platform
Developed by CntrlZ
============================================================
-->

# Generative AI Integration — Google Gemini

> FRAMEO — Your next favorite movie.

**Developed by CntrlZ**

---

## 1. Overview

Frameo integrates Google Gemini to enhance movie discovery through
natural language processing and generative artificial intelligence.

The integration combines a local MovieLens catalog, a hybrid
recommendation engine, structured AI responses, persistent caching,
and conversational capabilities.

Gemini complements the existing recommendation algorithms rather
than replacing them.

The recommendation engine remains responsible for algorithmic
recommendation generation, while Gemini provides natural language
understanding, movie descriptions, and recommendation explanations.

### Main capabilities

- AI-generated movie synopses.
- Natural language movie preference extraction.
- Structured movie catalog searches.
- Natural language recommendation explanations.
- User intent classification.
- Conversational movie assistance.
- Persistent synopsis caching.
- API usage monitoring.
- Controlled error handling and retry mechanisms.
- Structured response validation.
- Catalog-grounded recommendation identifiers.

---

## 2. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.14 |
| AI provider | Google Gemini |
| AI model | gemini-3.5-flash-lite |
| Google SDK | google-genai 3.6.1 |
| Local database | SQLite |
| Movie dataset | MovieLens Latest Small |
| Environment management | python-dotenv 1.2.4 |
| Testing framework | pytest |
| Data models | Python dataclasses |
| Structured responses | JSON |
| Cache hashing | SHA-256 |
| Default response language | Spanish (es-ES) |

The integration was developed and functionally validated using
the Google Gemini Free Tier.

Model availability, provider quotas, and pricing may change.

---

## 3. Module Structure

```text
src/frameo/integrations/gemini/
├── __init__.py
├── config.py
├── exceptions.py
├── client.py
├── schemas.py
├── prompts.py
├── cache.py
└── service.py
```

Automated tests:

```text
tests/
├── test_gemini_config.py
├── test_gemini_exceptions.py
├── test_gemini_client.py
├── test_gemini_schemas.py
├── test_gemini_prompts.py
├── test_gemini_cache.py
└── test_gemini_service.py
```

The package follows a modular architecture with explicit separation
of configuration, API communication, response validation, prompt
construction, persistence, and application-level orchestration.

---

## 4. System Architecture

```mermaid
flowchart TD
    A[Application Layer] --> B[GeminiService]

    B --> C[MovieRepository]
    C --> D[(MovieLens SQLite Database)]

    B --> E[Prompt Engine]
    B --> F[GeminiCache]
    F --> G[(Gemini Cache Database)]

    E --> H[GeminiClient]
    H --> I[Google Gemini API]

    I --> H
    H --> J[Response Validation]
    J --> B

    K[Hybrid Recommendation Engine] --> B

    B --> L[Validated Application Response]
```

### Architectural principles

- Separation of concerns.
- Dependency injection.
- Lazy resource initialization.
- Deterministic local catalog filtering.
- Explicit external API boundaries.
- Structured data validation.
- Controlled resource consumption.
- Data minimization.
- Testability and maintainability.

The service is designed to support a future FastAPI application layer.

---

## 5. Configuration

The configuration module provides validated, immutable settings
through the `GeminiConfig` dataclass.

Configuration values are loaded from the application environment.

### Environment variables

Create a local `.env` file in the project root.

```dotenv
GEMINI_API_KEY=your_gemini_api_key_here
```

Replace the placeholder with a valid Google Gemini API key.

API credentials must never be committed to version control.

The repository provides an `.env.example` file containing
placeholder configuration values.

### Default settings

| Setting | Default |
|---|---|
| Model | gemini-3.5-flash-lite |
| Temperature | 0.3 |
| Maximum output tokens | 1024 |
| Request timeout | 30 seconds |
| Maximum retries | 2 |
| Initial retry delay | 2 seconds |
| Language | es-ES |

Individual prompt types define their own generation temperatures
and output token budgets.

The service respects the configured maximum output token limit.

### Configuration usage

```python
from frameo.integrations.gemini.config import (
    GeminiConfig,
    load_gemini_config,
)

config = load_gemini_config()
```

The configuration loader reads the local environment without
overwriting existing environment variables.

The API key is excluded from the configuration object's
standard representation.

This prevents accidental exposure through ordinary object
representation but does not encrypt the credential.

---

## 6. Gemini API Client

The `GeminiClient` class provides a controlled interface to
the Google Gemini SDK.

### Responsibilities

- Initialize the Google Gemini SDK.
- Validate generation parameters.
- Generate natural language text.
- Generate structured JSON responses.
- Translate provider errors.
- Apply controlled retry mechanisms.
- Detect invalid or incomplete responses.
- Record API usage statistics.
- Manage underlying client resources.

### Text generation

```python
from frameo.integrations.gemini.client import GeminiClient

with GeminiClient() as client:

    response = client.generate_text(
        prompt="Explain how movie recommendation systems work.",
        temperature=0.3,
        max_output_tokens=256,
    )

    print(response)
```

### Structured generation

```python
with GeminiClient() as client:

    response = client.generate_json(
        prompt="Return a JSON object containing a movie genre.",
        temperature=0.0,
        max_output_tokens=256,
        response_schema={
            "type": "OBJECT",
            "properties": {
                "genre": {
                    "type": "STRING",
                },
            },
            "required": ["genre"],
        },
    )

    print(response)
```

The JSON parser rejects malformed JSON, duplicate object keys,
non-finite numeric values, and unsupported root values.

Application-level semantic validation is performed separately
through the schema and service layers.

---

## 7. Exception Architecture

The integration defines a dedicated exception hierarchy.

```text
GeminiError
├── GeminiConfigurationError
├── GeminiConnectionError
│   └── GeminiTimeoutError
├── GeminiAPIError
│   ├── GeminiAuthenticationError
│   ├── GeminiInvalidRequestError
│   ├── GeminiModelNotFoundError
│   ├── GeminiRateLimitError
│   │   └── GeminiQuotaExceededError
│   └── GeminiServerError
├── GeminiResponseError
│   ├── GeminiEmptyResponseError
│   ├── GeminiContentBlockedError
│   ├── GeminiTruncatedResponseError
│   └── GeminiStructuredResponseError
├── GeminiCacheError
│   ├── GeminiCacheIntegrityError
│   └── GeminiCacheVersionError
└── GeminiServiceError
    ├── GeminiMovieNotFoundError
    └── GeminiServiceClosedError
```

This architecture enables callers to distinguish configuration
problems, temporary API failures, quota restrictions, invalid
responses, cache errors, and application-level errors.

Expected provider failures are translated into controlled
application exceptions.

Unexpected exceptions may still propagate and require application-level
handling.

---

## 8. Retry and Rate Limit Management

The API client implements bounded retries for selected temporary
failures.

### Retryable conditions

- Temporary connection failures.
- Request timeouts.
- Temporary rate limit errors.
- Selected HTTP server errors.

### Non-retryable conditions

- Invalid authentication credentials.
- Invalid request parameters.
- Unavailable model identifiers.
- Identified daily quota exhaustion.
- Blocked responses.
- Truncated responses.
- Invalid structured responses.

The default configuration permits two retries after the
initial attempt.

Retry delays follow exponential backoff and may respect
supported provider retry-delay information.

The maximum retry delay is bounded to 60 seconds.

The integration does not currently implement a global rate
limiter shared across users, processes, or service instances.

Provider quota management remains an important requirement
for future deployment.

---

## 9. Response Data Models

The schema module defines immutable, validated data models
using frozen Python dataclasses.

| Model | Purpose |
|---|---|
| GeminiTokenUsage | Generation token statistics |
| GeminiGenerationMetadata | Generation provenance and metadata |
| MoviePreferences | Structured movie search preferences |
| GeneratedMovieSynopsis | AI-generated movie synopsis |
| RecommendationExplanation | Natural language recommendation explanation |
| MovieAssistantResponse | Conversational assistant response |

### Generation metadata

Generation metadata includes:

- AI model identifier.
- Generation timestamp.
- Response language.
- Generation source.
- Token usage, when available.

Supported generation sources:

```text
gemini
cache
```

Cached results preserve the original generation timestamp and
token metadata.

The original token metadata does not represent additional
API consumption when a cached response is returned.

### Validation

The data models enforce:

- Required fields.
- Supported values.
- Valid numeric ranges.
- Correct data types.
- Canonical MovieLens genres.
- Consistent date ranges.
- Valid movie identifiers.
- Maximum content lengths.
- Consistent clarification state.
- Timezone-aware generation timestamps.

The data models provide dictionary serialization and
deserialization methods.

Computed properties may require explicit serialization by the
future application layer.

---

## 10. Natural Language Movie Preferences

The `MoviePreferences` model represents a validated collection
of movie discovery filters.

### Supported fields

| Field | Description |
|---|---|
| genres | Required MovieLens genres |
| excluded_genres | Genres that must not be present |
| title | Optional movie title filter |
| year_from | Inclusive minimum release year |
| year_to | Inclusive maximum release year |
| min_rating | Minimum MovieLens average rating |
| min_votes | Minimum rating count |
| keywords | Additional search keywords |
| sort_by | Catalog sorting method |
| limit | Maximum number of results |
| spoiler_free | Spoiler avoidance preference |

### Example

Natural language request:

> Busco cinco peliculas de ciencia ficcion y aventuras,
> estrenadas desde el ano 2000 inclusive, con una valoracion
> minima de 4 sobre 5 y al menos 10 votos.

Structured response:

```json
{
  "genres": ["Sci-Fi", "Adventure"],
  "excluded_genres": [],
  "title": null,
  "year_from": 2000,
  "year_to": null,
  "min_rating": 4.0,
  "min_votes": 10,
  "keywords": [],
  "sort_by": "popularity",
  "limit": 5,
  "spoiler_free": true
}
```

The local MovieLens repository performs the actual database search.

Gemini does not generate SQL statements or execute database
operations directly.

---

## 11. Prompt Engineering

The prompt module provides task-specific prompt construction,
structured response schemas, and controlled context preparation.

Current prompt version:

```text
1.0.0
```

### Supported prompt types

| Prompt type | Format | Temperature | Output token budget |
|---|---|---:|---:|
| synopsis | Text | 0.3 | 512 |
| preferences | JSON | 0.0 | 512 |
| recommendation_explanation | Text | 0.3 | 512 |
| intent_classification | JSON | 0.0 | 256 |
| assistant | JSON | 0.4 | 1024 |

### Prompt construction principles

- Separate trusted system instructions from supplied data.
- Use task-specific generation instructions.
- Define structured JSON response schemas.
- Restrict movie context to supported fields.
- Provide canonical genre and sorting options.
- Avoid unsupported claims.
- Request spoiler-free responses when appropriate.
- Restrict assistant movie identifiers to supplied candidates.
- Treat user-provided text as untrusted input.

Prompt instructions reduce certain generation risks but do
not guarantee factual accuracy or complete resistance to
prompt injection.

### Context limits

| Parameter | Maximum |
|---|---:|
| Assistant movie context | 20 movies |
| Conversation history | 10 messages |
| History message length | 2000 characters |
| User query length | 2000 characters |
| Prompt length | 40000 characters |
| System instruction length | 12000 characters |
| Search results limit | 100 movies |

Character limits do not guarantee a particular input token count.

---

## 12. AI-Generated Movie Synopses

Frameo can generate natural language movie descriptions using
MovieLens catalog information.

The synopsis prompt uses:

- Movie title.
- Release year.
- MovieLens genres.
- Spoiler avoidance preference.

### Usage

```python
from frameo.integrations.gemini.service import GeminiService

with GeminiService() as service:

    synopsis = service.generate_synopsis(
        movie_id=1,
        language="es-ES",
        spoiler_free=True,
    )

    print(synopsis.synopsis)
```

### Validated real example

| Field | Value |
|---|---|
| Movie | Toy Story |
| MovieLens ID | 1 |
| Release year | 1995 |
| Language | es-ES |
| Model | gemini-3.5-flash-lite |
| Input tokens | 489 |
| Output tokens | 135 |
| Total tokens | 624 |

The generated synopsis described the central premise,
character conflict, adventure, and friendship themes without
revealing the final outcome.

The result was successfully stored in the SQLite cache and
retrieved without another Gemini API request.

AI-generated synopses are not independently verified.

A spoiler-free request expresses a generation preference
rather than a guaranteed absence of spoilers.

---

## 13. Persistent Cache Architecture

The Gemini integration implements a dedicated SQLite cache
for generated movie synopses.

Default database:

```text
data/processed/gemini_cache.db
```

### Cache policy

| Setting | Value |
|---|---|
| Supported cache type | Movie synopsis |
| Default TTL | 7 days |
| Maximum configurable TTL | 30 days |
| Cache key | SHA-256 |
| Payload integrity hash | SHA-256 |
| Maximum payload size | 65536 bytes |
| Schema version | 1 |
| Database journal mode | WAL requested |

### Cache key generation

Cache keys incorporate relevant generation context, including:

- Cache schema version.
- Movie identifier.
- AI model identifier.
- Prompt version.
- Prompt content.
- System instructions.
- Language.
- Generation settings.

This reduces accidental reuse of responses generated under
different configurations.

### Cache workflow

```mermaid
flowchart TD
    A[Synopsis Request] --> B[Generate Cache Key]
    B --> C{Valid Cache Entry?}

    C -->|Yes| D[Return Cached Synopsis]
    C -->|No| E[Generate Synopsis with Gemini]

    E --> F[Validate Response]
    F --> G[Store Synopsis in SQLite]
    G --> H[Return Fresh Synopsis]
```

### Cache maintenance

Supported operations include:

- Retrieve cached entries.
- Store validated synopses.
- Detect expired entries.
- Delete individual entries.
- Remove expired entries.
- Clear the dedicated cache.
- Retrieve cache statistics.
- Check database and payload integrity.

Expired entries are not returned through the normal cache
retrieval workflow.

Physical removal of expired entries requires maintenance.

### Privacy-oriented cache policy

The persistent Gemini cache does not store:

- Natural language preference queries.
- Conversational assistant responses.
- Conversation history.
- Personalized recommendation explanations.
- Raw API credentials.

Only the synopsis cache workflow is supported.

The integrity hash detects certain accidental payload
modifications but does not provide cryptographic authentication
against an attacker who can modify both the payload and its hash.

---

## 14. Gemini Service Layer

The `GeminiService` class coordinates the integration components
and provides a high-level application interface.

### Public operations

| Method | Responsibility |
|---|---|
| generate_synopsis | Generate or retrieve a movie synopsis |
| extract_preferences | Interpret natural language movie preferences |
| search_movies_from_preferences | Execute a validated local catalog search |
| search_movies_from_query | Convert a natural language request into a catalog search |
| explain_recommendation | Generate a recommendation explanation |
| classify_intent | Identify the purpose of a user query |
| ask_assistant | Execute a conversational assistant workflow |
| get_usage_stats | Retrieve API and cache activity statistics |
| get_cache_stats | Retrieve persistent cache statistics |
| clean_expired_cache | Remove expired synopsis entries |
| close | Release client resources |

### Dependency injection

The service supports injection of:

- Gemini configuration.
- Movie repository.
- Persistent cache.
- Gemini client factory.

This enables isolated automated tests without requiring
real API credentials or network communication.

### Lazy initialization

The Gemini API client is initialized only when a generation
operation requires it.

Local catalog searches do not require API initialization.

A valid cached synopsis can be returned without creating
a new Gemini client.

A valid Gemini configuration is currently required for
normal synopsis cache lookup.

---

## 15. Natural Language Catalog Search

The natural language search workflow combines AI-based
preference extraction with deterministic database filtering.

```mermaid
flowchart LR
    A[User Query] --> B[Gemini Preferences]
    B --> C[Schema Validation]
    C --> D[MovieRepository]
    D --> E[Additional Local Filters]
    E --> F[Movie Results]
```

### Usage

```python
with GeminiService(
    cache_enabled=False
) as service:

    result = service.search_movies_from_query(
        query=(
            "Busco cinco peliculas de ciencia ficcion "
            "y aventuras desde el ano 2000, "
            "con una valoracion minima de 4 sobre 5."
        ),
        language="es-ES",
    )

    for movie in result["movies"]:

        print(movie["title"])
```

### Local filtering rules

- All requested genres must be present.
- Excluded genres must not be present.
- Release year boundaries are inclusive.
- Minimum rating and vote requirements are applied.
- Results follow the requested repository sorting method.
- Additional keywords are matched against available titles,
  genres, and MovieLens tags.

The service can continue across repository pages when
additional filters remove initial candidates.

Keyword matching is lexical rather than semantic.

It does not provide vector-based semantic search or full
plot-based retrieval.

### Real validation results

The validated query requested five science fiction and
adventure movies released from 2000 onward, with a minimum
rating of 4.0 and at least ten votes.

| Movie | Year | Rating | Votes |
|---|---:|---:|---:|
| WALL·E | 2008 | 4.06 | 104 |
| Guardians of the Galaxy | 2014 | 4.05 | 59 |
| The Martian | 2015 | 4.00 | 48 |
| Thor: Ragnarok | 2017 | 4.03 | 20 |
| Avengers: Infinity War - Part I | 2018 | 4.00 | 13 |

All returned movies satisfied the requested filters.

Results were correctly ordered by historical MovieLens
rating count.

The complete search required one successful Gemini generation.

---

## 16. Hybrid Recommendation Integration

Frameo implements a hybrid recommendation engine combining:

- Collaborative filtering.
- Content-based filtering.
- Popularity-based recommendation.

### Optimized default weights

| Component | Weight |
|---|---:|
| Collaborative filtering | 0.20 |
| Content-based filtering | 0.20 |
| Popularity | 0.60 |

Gemini receives supported recommendation evidence and
generates a natural language explanation.

The hybrid algorithm remains responsible for calculating
recommendation scores.

### Architecture

```mermaid
flowchart TD
    A[User Rating Profile] --> B[Hybrid Recommender]
    B --> C[Ranked Movie Recommendations]
    C --> D[Recommendation Evidence]
    D --> E[GeminiService]
    E --> F[Natural Language Explanation]
```

### Usage

```python
from frameo.recommendations.hybrid import HybridRecommender

from frameo.integrations.gemini.service import GeminiService

from frameo.integrations.gemini.schemas import MoviePreferences

ratings = {
    2571: 5.0,
    79132: 5.0,
    260: 4.5,
    1196: 4.5,
    1: 2.0,
    356: 3.0,
}

recommender = HybridRecommender(
    database_path="data/processed/frameo.db"
)

recommendations = recommender.recommend_from_ratings(
    ratings=ratings,
    limit=5,
    min_votes=10,
    genre="Sci-Fi",
)

preferences = MoviePreferences(
    genres=("Sci-Fi",),
)

with GeminiService(
    cache_enabled=False
) as service:

    explanation = service.explain_recommendation(
        recommendation=recommendations[0],
        preferences=preferences,
        language="es-ES",
    )

    print(explanation.explanation)
```

### Validated real recommendation

| Field | Value |
|---|---|
| Movie | Star Wars: Episode VI - Return of the Jedi |
| MovieLens ID | 1210 |
| Release year | 1983 |
| Recommendation type | hybrid |
| Hybrid score | 0.7341 |
| Collaborative score | 0.8408 |
| Content score | 0.4909 |
| Popularity score | 0.7797 |
| Predicted rating | 4.2834 |
| Neighbor support | 22 |

### Weighted score contributions

| Component | Approximate contribution |
|---|---:|
| Collaborative | 0.16816 |
| Content-based | 0.09818 |
| Popularity | 0.46782 |

The contributions are calculated from rounded component
scores and the default hybrid weights.

The explanation generated by Gemini correctly identified
community popularity as the primary recommendation reason
and collaborative support as an additional factor.

It also identified the user's science fiction preference
as relevant to the recommendation.

The explanation required one successful Gemini generation.

This workflow provides natural language explanations of
recommendation evidence.

It does not constitute a formal guarantee of explanation
faithfulness or causal model interpretability.

---

## 17. Conversational Movie Assistant

The conversational assistant combines natural language
understanding, local catalog access, and structured responses.

### Supported intentions

```text
movie_search
recommendation
movie_information
recommendation_explanation
general_question
unsupported
```

### Assistant workflow

```mermaid
flowchart TD
    A[User Message] --> B[Intent Classification]
    B --> C{Clarification Required?}

    C -->|Yes| D[Return Clarification Question]

    C -->|No| E[Resolve Preferences]
    E --> F[Prepare Catalog Context]
    F --> G[Generate Assistant Response]
    G --> H[Validate Structured Response]
    H --> I[Validate Movie Identifiers]
    I --> J[Return Assistant Response]
```

Depending on the classified intention and supplied context,
some generation or catalog preparation steps may be skipped.

### Usage

```python
with GeminiService(
    cache_enabled=False
) as service:

    response = service.ask_assistant(
        query=(
            "Recomiendame tres peliculas de ciencia ficcion "
            "y aventuras desde el ano 2000, "
            "con una valoracion minima de 4 sobre 5, "
            "sin spoilers."
        ),
        language="es-ES",
        spoiler_free=True,
    )

    print(response.answer)

    print(response.recommended_movie_ids)
```

### Context grounding

The assistant receives a bounded collection of movie
candidates obtained from the local MovieLens catalog.

Returned recommendation identifiers must belong to the
supplied catalog context.

Invalid or invented identifiers are rejected through
structured response validation.

This validation does not guarantee that every statement
in the generated natural language answer is accurate.

### Conversation history

The assistant accepts bounded conversation history containing
user and assistant messages.

Conversation history is supplied by the caller.

The integration does not currently provide persistent
conversation sessions or automatic conversation memory.

### Real validation results

| Field | Result |
|---|---|
| Classified intent | recommendation |
| Clarification required | False |
| Requested movies | 3 |
| Returned movies | 3 |
| Valid catalog identifiers | 3/3 |
| Successful Gemini generations | 3 |
| Input tokens | 2555 |
| Output tokens | 237 |
| Total tokens | 2792 |

Recommended movie identifiers:

```text
60069
112852
134130
```

Recommended movies:

| Movie | Year | Rating | Votes |
|---|---:|---:|---:|
| WALL·E | 2008 | 4.06 | 104 |
| Guardians of the Galaxy | 2014 | 4.05 | 59 |
| The Martian | 2015 | 4.00 | 48 |

All recommended movies belonged to the filtered local catalog
and satisfied the requested constraints.

The generated answer was coherent and did not reveal
important plot outcomes during this validation.

Some Spanish accents were omitted, and the answer included
plot-related descriptions not explicitly supplied by the
MovieLens context.

These observations are documented as current limitations.

The assistant currently uses preference-based catalog searches.
It does not automatically execute the personalized hybrid
recommendation engine inside its conversational workflow.

---

## 18. API Usage and Resource Optimization

The integration records API request and token statistics.

### Available API metrics

- Request attempts.
- Successful requests.
- Failed requests.
- Input tokens.
- Output tokens.
- Total tokens.

### Available cache metrics

- Cache hits.
- Cache misses.
- Cache writes.
- Cache errors.
- Cache hit rate.

### Expected generation requirements

| Operation | Successful generations |
|---|---:|
| Local catalog search | 0 |
| Cached synopsis | 0 |
| New synopsis | 1 |
| Preference extraction | 1 |
| Natural language search | 1 |
| Recommendation explanation | 1 |
| Intent classification | 1 |
| Assistant clarification | 1 |
| Assistant with supplied preferences | 2 |
| Assistant with preference extraction | 3 |

These values describe normal successful workflows and
exclude potential retries.

### Usage example

```python
with GeminiService() as service:

    synopsis = service.generate_synopsis(1)

    stats = service.get_usage_stats()

    print(stats)
```

Usage statistics are maintained locally per client or
service instance.

They do not represent authoritative account-wide provider
quota information.

Successful client request counts describe accepted
generation responses and do not necessarily indicate
successful application-level semantic validation.

---

## 19. Testing Strategy

The integration uses automated unit and integration-oriented
tests, supported by controlled manual functional validations.

Automated tests use:

- Synthetic credentials.
- Mocked Gemini SDK responses.
- Injected client dependencies.
- Synthetic movie data.
- Temporary SQLite databases.
- Controlled exception scenarios.
- Isolated cache state.
- Deterministic test fixtures.

Automated testing does not intentionally consume real
Gemini API quota.

### Automated test results

| Test module | Passed |
|---|---:|
| test_gemini_config.py | 202 |
| test_gemini_exceptions.py | 191 |
| test_gemini_client.py | 331 |
| test_gemini_schemas.py | 780 |
| test_gemini_prompts.py | 602 |
| test_gemini_cache.py | 524 |
| test_gemini_service.py | 76 |
| **Total** | **2706** |

All Gemini automated tests passed in the local development
environment.

### Service manual validations

| Validation group | Passed |
|---|---:|
| Initialization and catalog access | 11/11 |
| Mocked generation and cache integration | 15/15 |
| Assistant and structured responses | 12/12 |
| **Total simulated service checks** | **38/38** |

The service test suite was intentionally kept more compact
than previous component-level suites.

The project prioritizes meaningful behavioral coverage,
integration correctness, and maintainability over increasing
the number of test cases.

Test counts are not equivalent to measured code coverage.

### Execute Gemini service tests

```powershell
python -m pytest tests/test_gemini_service.py -v -W error
```

### Execute Gemini integration tests

```powershell
python -m pytest tests/test_gemini_*.py -q -W error
```

If wildcard expansion is unavailable in the active shell,
provide the individual test paths or run the complete suite.

### Execute the complete regression suite

```powershell
python -m pytest -q -W error
```

Confirmed complete regression result:

```text
5163 passed
```

This result includes the existing data pipeline, storage,
recommendation engine, evaluation, TMDB, and Gemini tests.

---

## 20. Real API Integration Validation

Four functional workflows were validated using real Gemini
API responses and the local MovieLens catalog.

### Validation results

| Workflow | Passed checks | Requests | Tokens |
|---|---:|---:|---:|
| Synopsis generation and cache | 8/8 | 1 | 624 |
| Natural language search | 8/8 | 1 | 877 |
| Hybrid recommendation explanation | 8/8 | 1 | 773 |
| Conversational assistant | 11/11 | 3 | 2792 |
| **Total** | **35/35** | **6** | **5066** |

All six request attempts in these functional workflows
completed successfully.

### Detailed token usage

| Workflow | Input | Output | Total |
|---|---:|---:|---:|
| Synopsis generation | 489 | 135 | 624 |
| Natural language search | 809 | 68 | 877 |
| Recommendation explanation | 718 | 55 | 773 |
| Conversational assistant | 2555 | 237 | 2792 |
| **Total** | **4571** | **495** | **5066** |

Total output tokens for the four integration workflows:

```text
495
```

### Accumulated development usage

Including the three preliminary successful API requests:

| Metric | Value |
|---|---:|
| Successful API requests | 9 |
| Input tokens | 4713 |
| Output tokens | 771 |
| Total tokens | 5484 |
| Expected API cost under the Free Tier | EUR 0.00 |

The expected cost is based on the Free Tier configuration
used during development and has not been independently
verified against a billing statement.

These results represent a small controlled functional
validation sample.

They do not establish production reliability, statistical
generation accuracy, or performance under concurrent load.

---

## 21. Security and Privacy

### Credential management

- API credentials are loaded from environment variables.
- The local `.env` file is excluded from version control.
- Example configuration contains placeholders only.
- Expected provider errors use controlled application messages.
- Automated tests use synthetic credentials.

### Data minimization

The Gemini integration is designed to use MovieLens catalog
information and locally generated recommendation evidence.

TMDB metadata is not included in the intended Gemini
generation workflows.

Movie context is restricted to explicitly supported fields.

This field allowlist does not independently establish data
provenance or remove sensitive information embedded within
otherwise permitted text.

### External data processing

Natural language queries and supported contextual information
are transmitted to the external Gemini API.

Not storing this information in the local Gemini cache does
not mean that the external provider cannot process or retain it.

Provider data handling policies must be reviewed before
public deployment.

Sensitive personal information should not be included in
generation requests.

### Recommendation evidence

Recommendation explanations should receive evidence generated
by trusted application components.

The future backend must not accept arbitrary client-supplied
recommendation scores or explanations as authoritative evidence.

### Deployment considerations

The application layer must address:

- Authentication and authorization.
- Request rate limiting.
- Abuse prevention.
- Input validation.
- Secure error responses.
- Concurrency management.
- Provider quota protection.
- Privacy disclosures.
- Dependency and credential management.

---

## 22. Known Limitations

### Generative accuracy

Gemini-generated text is not independently fact-checked.

The model may produce inaccurate descriptions, translations,
or unsupported statements.

### Spoiler avoidance

Spoiler-free generation is requested through prompt
instructions but cannot be guaranteed.

### Structured output consistency

Structured responses are validated locally, but the provider
may return invalid, incomplete, or blocked responses.

### Natural language interpretation

User requests may be interpreted differently from their
intended meaning.

Genre combinations currently use logical AND semantics for
required genres.

More complex logical expressions are not fully supported.

### Keyword retrieval

Keyword filtering relies on lexical matching against movie
titles, genres, and available MovieLens tags.

Sparse tag coverage may reduce search effectiveness.

Additional keyword filtering may require repeated repository
lookups.

### Conversational grounding

Structured movie identifiers are restricted to the supplied
catalog context.

Natural language statements may still include information
outside the provided evidence.

### Conversation continuity

Conversation history is accepted as bounded caller-supplied
context.

Persistent sessions and comprehensive conversational
preference resolution are not implemented.

### Recommendation explanations

Generated explanations may not perfectly represent every
aspect of the underlying recommendation algorithm.

Only a limited real recommendation sample has been validated.

### Cache behavior

Expired cache entries require maintenance for physical removal.

Uncertainty notices generated as synopsis text may also be
cached if they satisfy structural validation.

Concurrent cache requests may generate duplicate external
requests because request coalescing is not implemented.

### API quota management

Usage statistics are local rather than account-wide.

There is no shared global rate limiter or distributed
quota manager.

### Retry handling

Only supported retry-delay formats are interpreted.

Retry jitter and broader HTTP Retry-After date handling
are not currently implemented.

### Dependency management

The API client directly references HTTP transport exception
types from httpx and httpx2.

The httpx2 dependency is currently provided transitively
through the Google SDK and should be reviewed for explicit
dependency declaration.

### Concurrency

The integration has not been validated under concurrent
production workloads.

Shared service instances require careful lifecycle and
state management.

### Dataset limitations

MovieLens Latest Small contains historical movie ratings
and limited metadata.

The dataset does not represent a complete or continuously
updated movie catalog.

### Provider availability

The integration depends on an external AI provider.

Model availability, API behavior, quotas, and pricing
may change.

---

## 23. Future Improvements

Potential improvements include:

- Application-wide rate limiting.
- Improved conversational context resolution.
- Personalized hybrid recommendations inside the assistant.
- Semantic movie search.
- More advanced prompt injection defenses.
- Automated synopsis factuality evaluation.
- Recommendation explanation faithfulness evaluation.
- Improved multilingual generation quality.
- Request coalescing for concurrent cache misses.
- Automatic cache maintenance.
- Shared provider usage monitoring.
- Explicit dependency management improvements.
- Production observability and latency monitoring.
- Broader real-world functional evaluation.

These improvements are not part of the currently validated
implementation.

---

## 24. Integration Status

| Component | Status |
|---|---|
| Configuration | Implemented and tested |
| Exception architecture | Implemented and tested |
| Gemini API client | Implemented and tested |
| Response schemas | Implemented and tested |
| Prompt engineering | Implemented and tested |
| Persistent cache | Implemented and tested |
| Gemini service | Implemented and tested |
| Automated regression | Passed |
| Planned real API validation | Passed |
| FastAPI integration | Planned |
| Production deployment | Planned |

### Development summary

- Eight package modules implemented.
- Seven automated Gemini test modules.
- 2706 Gemini automated tests passed.
- 5163 complete project regression tests passed.
- 38 simulated service checks passed.
- 35 real service integration checks passed.
- Four real functional workflows validated.
- Nine successful real API requests recorded during development.
- 5484 accumulated real API tokens reported.
- Expected API cost of EUR 0.00 under the development Free Tier.

The Gemini integration is functionally validated in the
local development environment and ready for the next
application integration phase.

Production readiness requires additional application-level
security, concurrency, operational, and deployment validation.

---

## 25. References

### Google Gemini

- Google AI Studio:
  https://aistudio.google.com/

- Gemini API documentation:
  https://ai.google.dev/gemini-api/docs

- Google Gen AI Python SDK:
  https://github.com/googleapis/python-genai

### MovieLens

- GroupLens:
  https://grouplens.org/

- MovieLens Latest Datasets:
  https://grouplens.org/datasets/movielens/latest/

### Python and SQLite

- Python documentation:
  https://docs.python.org/3/

- SQLite documentation:
  https://www.sqlite.org/docs.html

- pytest documentation:
  https://docs.pytest.org/

---

## Author

**Developed by CntrlZ**

GitHub: https://github.com/CntrlZGit

---

**FRAMEO — Intelligent Movie Discovery Platform**

*Your next favorite movie.*
