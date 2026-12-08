# FRAMEO — Intelligent Movie Discovery Platform

**Your next favorite movie.**  
Developed by CntrlZ · Version 0.1.0

FRAMEO combines movie discovery, data analytics, recommendation systems and conversational artificial intelligence in a single web application. It is an independent software engineering and data science portfolio project.

**Live demo:** [frameo.enzonic.dev](https://frameo.enzonic.dev/?v=977b7889e812b9c7)

## Features

- Browse, search and filter a catalog of 9,742 movies.
- Explore popular, top-rated and similar movies.
- Discover personalized recommendations through popularity, content-based, collaborative, hybrid and cold-start recommendation approaches.
- Ask a conversational AI assistant for movie suggestions and explore the matching catalog entries.
- Access movie artwork and metadata through TMDB.
- Register, sign in and manage favorites, watchlists, ratings and viewing preferences.
- Use a responsive, cinema-inspired web interface without installing a client application.

## Architecture

```mermaid
flowchart TD
    Browser[Browser: HTML, CSS, JavaScript] --> API[FastAPI REST API /api/v1]
    API --> Rec[Recommendation and analytics services]
    API --> Accounts[Authentication and user services]
    API --> Integrations[External integration services]
    Rec --> Catalog[(SQLite movie catalog)]
    Accounts --> Users[(SQLite user database)]
    Integrations --> TMDB[TMDB API]
    Integrations --> Gemini[Google Gemini API]
    Integrations --> Cache[(Integration caches)]
```

The frontend uses native JavaScript modules and a hash-based router. The backend separates application services, data access, recommendation logic and external integrations. The deployment entry point serves the frontend and API on the same origin. A revisioned module graph prevents stale JavaScript releases from being mixed with new ones.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | HTML5, CSS3, JavaScript ES modules |
| API | Python 3.14+, FastAPI, Pydantic, Uvicorn |
| Data and analytics | SQLite, pandas, NumPy |
| Integrations | TMDB, Google Gemini, HTTPX |
| Testing | pytest and isolated JavaScript logic checks |
| Deployment | Enzonic, HTTPS, single-worker Uvicorn |
| Version control | Git, GitHub |

## Dataset

The initial catalog is derived from the MovieLens dataset published by GroupLens. The deployed catalog was verified with the following counts:

| Metric | Count |
| --- | ---: |
| Movies | 9,742 |
| Original MovieLens users | 610 |
| Original ratings | 100,836 |

MovieLens users are historical dataset records, not registered FRAMEO accounts. Application user data is stored separately from the source catalog. External artwork and metadata are provided by TMDB, and conversational AI is powered by Google Gemini.

## Repository layout

```text
frameo/
├── frontend/               # Browser application
│   ├── assets/
│   ├── css/
│   └── js/
├── src/frameo/             # Python application
├── tests/                  # Automated Python tests
├── scripts/                # Project and deployment utilities
├── docs/                   # Technical documentation
├── data/processed/         # Runtime database location
├── main.py                 # Enzonic deployment entry point
├── pyproject.toml          # Project metadata and dependencies
└── requirements.txt       # Deployment dependencies
```

The runtime data directory must be provisioned with the required catalog database. Private user databases, API credentials and provider caches must not be published as source artifacts.

## Getting started

Requirements: Python 3.14 or newer, Git, and the prepared FRAMEO catalog database.

Clone the repository if you have access, then run the following in the deployment worktree:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
$env:FRAMEO_PORT = "8000"
python main.py
```

For this entry point, provision `data/processed/frameo.db` before starting. Configure a strong `FRAMEO_API_ACCESS_TOKEN` through the process environment or hosting secret manager. The entry point defaults to production settings, with external integrations disabled unless explicitly enabled. To exercise TMDB or Gemini, supply the relevant provider secret and enable its integration. Never commit secret values.

Open the application at `http://127.0.0.1:8000`. The API is mounted at `/api/v1`. See [the deployment guide](docs/deployment_enzonic.md) for deployment configuration, database persistence and release verification.

## Validation

The deployment checkpoint `52fe22f` passed **5,430 Python tests**, including six deployment security tests, in the reported local pytest run. Five additional isolated JavaScript logic checks passed with simulated services. These checks are distinct from a full browser test suite.

Run the Python suite from the repository root:

```powershell
python -m pytest -q
```

Production validation on December 8, 2026 confirmed:

- Public HTTPS access and successful TMDB and Gemini integration flows.
- Recommendation cards preserved across in-app navigation.
- Favorites, watchlists, ratings and valid preferences preserved after a server restart.
- 35 successful HTTP responses out of 35 sequential requests to the frontend and six valid API paths.

### Observed response times

| Endpoint | Mean response time |
| --- | ---: |
| Frontend | 159 ms |
| API health | 98 ms |
| API readiness | 88 ms |
| Catalog statistics | 133 ms |
| Genres | 117 ms |
| Movie catalog | 796 ms |

Five sequential requests were measured per endpoint, from the operator's connection. These figures are not concurrent load-test results, browser rendering benchmarks, Gemini latency measurements or long-term availability guarantees.

## Deployment and project status

The live deployment uses a free Enzonic instance with 512 MiB RAM and 1 GiB disk allocation. Reported hosting expenditure at validation was EUR 0. Availability and external integration usage remain subject to provider limits and hosting renewal requirements.

The deployment branch is `deployment/enzonic`. The latest verified frontend revision is `977b7889e812b9c7`, including the preference-validation message improvement. The updated asset hash was verified against the local deployment copy; the new warning has not yet been explicitly exercised in the browser.

The core deployment is operational. See [deployment notes](docs/deployment_enzonic.md) for the validation record and operational constraints.

## Acknowledgments

- [GroupLens / MovieLens](https://grouplens.org/datasets/movielens/) — source movie and rating data.
- [TMDB](https://www.themoviedb.org/) — movie artwork and metadata.
- [Google Gemini](https://ai.google.dev/) — generative AI integration.

This project uses the TMDB API but is not endorsed or certified by TMDB.

## Author

**CntrlZ** — FRAMEO, Intelligent Movie Discovery Platform.
