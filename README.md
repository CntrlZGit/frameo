<div align="center">

<img src="docs/frameo-banner.svg" width="100%" alt="FRAMEO — Intelligent Movie Discovery Platform"/>

### Your next favorite movie.

**Discover. Explore. Personalize.**

<br>

[![Version](https://img.shields.io/badge/Version-0.1.0-2563EB?style=for-the-badge)](#)
[![Python](https://img.shields.io/badge/Python-3.14+-3776AB?style=for-the-badge&logo=python&logoColor=white)](#)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](#)
[![JavaScript](https://img.shields.io/badge/JavaScript-ES_Modules-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](#)

[![Tests](https://img.shields.io/badge/Tests-5430_Passed-238636?style=for-the-badge&logo=pytest&logoColor=white)](#testing)
[![Deployment](https://img.shields.io/badge/Deployment-Live-238636?style=for-the-badge)](https://frameo.enzonic.dev/?v=977b7889e812b9c7)
[![HTTPS](https://img.shields.io/badge/HTTPS-Enabled-2563EB?style=for-the-badge)](#deployment)
[![Status](https://img.shields.io/badge/Status-Production_Validated-238636?style=for-the-badge)](#production-validation)

<br>

<a href="https://frameo.enzonic.dev/?v=977b7889e812b9c7">
    <img src="https://img.shields.io/badge/EXPLORE_LIVE_DEMO-2563EB?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Live Demo"/>
</a>
<a href="docs/portfolio.md">
    <img src="https://img.shields.io/badge/VISUAL_PORTFOLIO-334155?style=for-the-badge" alt="Visual Portfolio"/>
</a>
<a href="docs/deployment_enzonic.md">
    <img src="https://img.shields.io/badge/TECHNICAL_DOCUMENTATION-161B22?style=for-the-badge&logo=gitbook&logoColor=white" alt="Documentation"/>
</a>

<br><br>

<img src="docs/readme-overview.svg" width="100%" alt="9,742 movies, 100,836 dataset ratings, 5,430 Python tests passed and €0 hosting cost at validation"/>

<br>

</div>

---

## Table of Contents

- [Overview](#overview)
- [Live Demo](#live-demo)
- [Application Preview](#application-preview)
- [Core Features](#core-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Recommendation Engine](#recommendation-engine)
- [Artificial Intelligence](#artificial-intelligence)
- [Dataset](#dataset)
- [Security and Persistence](#security-and-persistence)
- [Repository Structure](#repository-structure)
- [Getting Started](#getting-started)
- [Environment Configuration](#environment-configuration)
- [Testing](#testing)
- [Production Validation](#production-validation)
- [Performance](#performance)
- [Deployment](#deployment)
- [Project Status](#project-status)
- [Acknowledgments](#acknowledgments)
- [Author](#author)

---

## Overview

**FRAMEO** is an intelligent movie discovery platform that combines full-stack software engineering, data analytics, recommendation systems and conversational artificial intelligence into a unified cinematic experience.

The platform helps users discover movies through structured catalog exploration, personalized recommendations and natural-language interaction.

FRAMEO was developed as an independent **software engineering and data science portfolio project**, demonstrating the complete application lifecycle, from data processing and recommendation development to frontend implementation, automated testing and production deployment.

### Project Objectives

- Transform structured movie data into an interactive discovery experience.
- Implement multiple recommendation strategies.
- Provide personalized movie discovery.
- Integrate external metadata and generative AI services.
- Maintain a modular, maintainable application architecture.
- Validate the platform through automated testing.
- Deploy a functional web application using a zero-cost hosting strategy.

---

## Live Demo

<div align="center">

<br>

### Discover FRAMEO

<a href="https://frameo.enzonic.dev/?v=977b7889e812b9c7">
    <img src="https://img.shields.io/badge/LAUNCH_FRAMEO-2563EB?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Launch FRAMEO"/>
</a>

<br><br>

**https://frameo.enzonic.dev**

Public HTTPS deployment · No installation required

<br>

</div>

> The demonstration is hosted on a free cloud instance. Availability and external integrations are subject to hosting and provider limits.

---

## Application Preview

<div align="center">

<br>

<a href="docs/images/frameo-home-hero.webp"><img src="docs/images/frameo-home-hero.webp" width="100%" alt="FRAMEO home — featured cinematic movie discovery"/></a>

<br>

<strong>Home · Featured Discovery</strong>

<br><br>

<table width="100%">
<tr>
<td width="50%" align="center" valign="top">
<a href="docs/images/frameo-explore-filters.webp"><img src="docs/images/frameo-explore-filters.webp" width="100%" alt="Advanced search — Filter the catalog by genre, year, rating and minimum votes."/></a>
<br><strong>Advanced search</strong><br>
<sub>Filter the catalog by genre, year, rating and minimum votes.</sub><br><br>
</td>
<td width="50%" align="center" valign="top">
<a href="docs/images/frameo-movie-details.webp"><img src="docs/images/frameo-movie-details.webp" width="100%" alt="Movie details — Explore artwork, synopsis, genres, ratings and library actions."/></a>
<br><strong>Movie details</strong><br>
<sub>Explore artwork, synopsis, genres, ratings and library actions.</sub><br><br>
</td>
</tr>
<tr>
<td width="50%" align="center" valign="top">
<a href="docs/images/frameo-for-you-overview.webp"><img src="docs/images/frameo-for-you-overview.webp" width="100%" alt="Personalized discovery — Saved preferences, personal activity and recommendation context."/></a>
<br><strong>Personalized discovery</strong><br>
<sub>Saved preferences, personal activity and recommendation context.</sub><br><br>
</td>
<td width="50%" align="center" valign="top">
<a href="docs/images/frameo-ai-results.webp"><img src="docs/images/frameo-ai-results.webp" width="100%" alt="AI recommendations — Interactive catalog cards linked to conversational suggestions."/></a>
<br><strong>AI recommendations</strong><br>
<sub>Interactive catalog cards linked to conversational suggestions.</sub><br><br>
</td>
</tr>
</table>

<br>

<a href="docs/images/frameo-favorites.webp"><img src="docs/images/frameo-favorites.webp" width="100%" alt="FRAMEO favorites — personal movie library"/></a>

<br>

<strong>Favorites · Personal Movie Library</strong>

<br><br>

<a href="docs/portfolio.md"><img src="https://img.shields.io/badge/VIEW_FULL_VISUAL_PORTFOLIO-2563EB?style=for-the-badge" alt="View complete visual portfolio with twelve production screenshots"/></a>

<br><br>

<sub>Real application screenshots. Select an image to view it at full size.</sub>

<br>

</div>

---

## Core Features

<table>
<tr>
<td width="50%" valign="top">

### 🎬 Movie Discovery

- Browse 9,742 movies.
- Search movies by title.
- Filter by genre, year and rating.
- Explore popular and top-rated movies.
- Discover related titles.

</td>
<td width="50%" valign="top">

### 🧠 Intelligent Recommendations

- Popularity-based recommendations.
- Content-based recommendations.
- Collaborative filtering.
- Hybrid recommendations.
- Cold-start recommendations.

</td>
</tr>

<tr>
<td width="50%" valign="top">

### 🤖 AI Assistant

- Natural-language movie discovery.
- Contextual recommendations.
- Personalized movie suggestions.
- Conversation history during navigation.
- Interactive recommendation cards.

</td>
<td width="50%" valign="top">

### 👤 User Personalization

- Account registration.
- User authentication.
- Favorites management.
- Personal watchlists.
- Movie ratings and preferences.

</td>
</tr>

<tr>
<td width="50%" valign="top">

### 🖼️ Cinematic Experience

- Movie posters and artwork.
- TMDB metadata enrichment.
- Responsive interface.
- Dedicated movie detail pages.
- Cinema-inspired visual design.

</td>
<td width="50%" valign="top">

### 🔐 Production Engineering

- REST API architecture.
- Persistent SQLite databases.
- Server-side API credentials.
- Integration rate controls.
- Versioned frontend delivery.

</td>
</tr>
</table>

---

## System Architecture

FRAMEO follows a modular architecture that separates presentation, application logic, recommendation services, data persistence and external integrations.

```mermaid
flowchart TD
    UI["Frontend<br/>HTML · CSS · JavaScript"]
    API["FastAPI REST API<br/>/api/v1"]

    UI --> API

    API --> MOVIES["Movie Services"]
    API --> REC["Recommendation Engine"]
    API --> USER["User & Authentication Services"]
    API --> EXT["External Integrations"]

    MOVIES --> CATALOG[("SQLite Catalog")]
    REC --> CATALOG
    REC --> USERDB[("SQLite User Data")]
    USER --> USERDB

    EXT --> TMDB["TMDB API"]
    EXT --> GEMINI["Google Gemini API"]
    EXT --> CACHE[("Integration Caches")]

    classDef primary fill:#172b46,stroke:#60a5fa,color:#ffffff
    classDef service fill:#172033,stroke:#475569,color:#ffffff
    classDef database fill:#123b36,stroke:#2dd4bf,color:#ffffff
    classDef external fill:#31234d,stroke:#a78bfa,color:#ffffff

    class UI,API primary
    class MOVIES,REC,USER,EXT service
    class CATALOG,USERDB,CACHE database
    class TMDB,GEMINI external
```

### Architectural Principles

| Principle | Implementation |
| :--- | :--- |
| Separation of concerns | Independent frontend, API, service and data layers |
| Modularity | Reusable Python packages and JavaScript modules |
| Persistence | Dedicated SQLite catalog and user databases |
| Security | Session-based authentication and server-side credentials |
| Maintainability | Structured project organization and automated testing |
| Deployment reliability | Versioned JavaScript module delivery |
| Resource efficiency | Single-worker deployment on a lightweight instance |

---

## Technology Stack

<div align="center">

<br>

### Frontend

<img src="https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white" alt="HTML5"/>
<img src="https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css3&logoColor=white" alt="CSS3"/>
<img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black" alt="JavaScript"/>

### Backend

<img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
<img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI"/>
<img src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white" alt="Pydantic"/>
<img src="https://img.shields.io/badge/Uvicorn-20232A?style=for-the-badge" alt="Uvicorn"/>

### Data and Analytics

<img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
<img src="https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white" alt="Pandas"/>
<img src="https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white" alt="NumPy"/>

### Artificial Intelligence and Integrations

<img src="https://img.shields.io/badge/Google_Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini"/>
<img src="https://img.shields.io/badge/TMDB-01B4E4?style=for-the-badge&logo=themoviedatabase&logoColor=white" alt="TMDB"/>
<img src="https://img.shields.io/badge/HTTPX-20232A?style=for-the-badge" alt="HTTPX"/>

### Testing and Deployment

<img src="https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white" alt="Pytest"/>
<img src="https://img.shields.io/badge/Git-F05032?style=for-the-badge&logo=git&logoColor=white" alt="Git"/>
<img src="https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"/>
<img src="https://img.shields.io/badge/Enzonic-2563EB?style=for-the-badge" alt="Enzonic"/>

<br><br>

</div>

---

## Recommendation Engine

FRAMEO implements multiple recommendation approaches to support different movie discovery scenarios.

| Strategy | Purpose |
| :--- | :--- |
| **Popularity-Based** | Discover movies using aggregate audience information. |
| **Content-Based** | Identify movies with similar content characteristics. |
| **Collaborative Filtering** | Generate recommendations from historical rating patterns. |
| **Hybrid** | Combine complementary recommendation approaches. |
| **Cold-Start** | Provide recommendations when limited user information is available. |

```mermaid
flowchart TD
    A["Movie Catalog & Ratings"] --> B["Recommendation Services"]
    C["User Preferences & Activity"] --> B

    B --> D["Popularity"]
    B --> E["Content-Based"]
    B --> F["Collaborative"]
    B --> G["Hybrid"]
    B --> H["Cold-Start"]

    D --> I["Movie Recommendations"]
    E --> I
    F --> I
    G --> I
    H --> I

    I --> J["FRAMEO Interface"]

    classDef primary fill:#172b46,stroke:#60a5fa,color:#ffffff
    classDef strategy fill:#172033,stroke:#475569,color:#ffffff
    classDef result fill:#123b36,stroke:#2dd4bf,color:#ffffff

    class A,B,C primary
    class D,E,F,G,H strategy
    class I,J result
```

The recommendation services support catalog exploration and personalized discovery without requiring generative AI for every recommendation.

---

## Artificial Intelligence

FRAMEO integrates **Google Gemini** to provide a conversational movie discovery experience.

<div align="center">

<br>

<img src="https://img.shields.io/badge/Powered_by-Google_Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Powered by Gemini"/>

<br><br>

</div>

### AI Capabilities

- Natural-language movie recommendations.
- Contextual movie searches.
- AI-assisted recommendation explanations.
- AI-generated movie synopses.
- Conversation-aware interactions.
- Optional user preference context.
- Catalog-linked movie recommendation cards.

### Example Interaction

**User**

> Recommend me five science fiction movies similar to Interstellar.

**FRAMEO AI**

> Provides contextual movie suggestions and displays matching catalog entries as interactive movie cards.

### Integration Design

```mermaid
sequenceDiagram
    participant U as User
    participant F as FRAMEO Frontend
    participant A as FRAMEO API
    participant G as Gemini
    participant D as Movie Catalog

    U->>F: Movie discovery request
    F->>A: Authenticated AI request
    A->>G: Generate response
    G-->>A: AI response
    A-->>F: Answer and recommendation IDs
    F-->>U: Display conversational answer
    F->>A: Request matching movie details
    A->>D: Retrieve movie information
    D-->>A: Catalog entries
    A-->>F: Movie details
    F-->>U: Display recommendation cards
```

Recommendation identifiers and movie details are retained during in-app navigation, allowing cards to be reconstructed without submitting another request to Gemini.

AI-generated information may contain inaccuracies and external service availability can vary.

---

## Dataset

FRAMEO uses movie and rating information derived from the MovieLens dataset published by GroupLens.

<div align="center">

<br>

<img src="docs/readme-dataset.svg" width="100%" alt="9,742 movies, 610 original MovieLens users and 100,836 original ratings"/>

<br><br>

</div>

The dataset provides structured information used by FRAMEO for movie discovery, statistical analysis and recommendation services.

### Data Categories

- Movie identifiers and titles.
- Movie genres.
- Historical user ratings.
- Movie tags.
- External movie identifiers.

> Original MovieLens users are historical dataset records, not registered FRAMEO accounts. Application user information is stored separately.

---

## Security and Persistence

FRAMEO includes mechanisms designed to protect authenticated operations and maintain persistent application data.

### Security

- User authentication.
- Session validation and invalidation.
- Protected user-specific API operations.
- Server-side storage of integration credentials.
- Input and response validation.
- Integration request limits.
- HTTPS production access.
- Production debugging and API documentation disabled by default.

### Persistent User Data

| Data | Persistence |
| :--- | :---: |
| User accounts | ✅ |
| Favorites | ✅ |
| Watchlists | ✅ |
| Movie ratings | ✅ |
| Movie preferences | ✅ |

User-specific data is stored separately from the original movie catalog.

Favorites, watchlists, ratings and valid preferences were confirmed to persist after a production server restart and subsequent login.

---

## Repository Structure

```text
frameo/
│
├── frontend/
│   ├── assets/
│   ├── css/
│   ├── js/
│   │   ├── components/
│   │   ├── core/
│   │   ├── pages/
│   │   ├── services/
│   │   └── utils/
│   └── index.html
│
├── src/
│   └── frameo/
│
├── data/
│   └── processed/
│
├── tests/
├── scripts/
│
├── docs/
│   ├── frameo-banner.svg
│   ├── readme-overview.svg
│   ├── readme-dataset.svg
│   ├── readme-http.svg
│   └── deployment_enzonic.md
│
├── main.py
├── pyproject.toml
├── requirements.txt
└── README.md
```

| Directory | Responsibility |
| :--- | :--- |
| `frontend/` | Web application and visual interface |
| `src/frameo/` | Backend application and Python services |
| `data/processed/` | Runtime database location |
| `tests/` | Automated Python test suite |
| `scripts/` | Project and deployment utilities |
| `docs/` | Technical documentation and project assets |

Private user databases, API credentials and provider caches should not be included in public source distributions.

---

## Getting Started

### Requirements

- Python 3.14 or newer.
- Git.
- Prepared FRAMEO catalog database.
- Modern web browser.

### 1. Clone the Repository

```bash
git clone https://github.com/CntrlZGit/frameo.git
cd frameo
git switch deployment/enzonic
```

Repository access is required.

### 2. Create a Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
python -m pip install -e ".[dev]"
```

### 4. Prepare Runtime Data

Provision the prepared movie catalog at:

```text
data/processed/frameo.db
```

### 5. Configure the Environment

Set the required environment variables described in the following section.

### 6. Start FRAMEO

```powershell
$env:FRAMEO_PORT = "8000"
python main.py
```

### 7. Open the Application

```text
http://127.0.0.1:8000
```

API base path:

```text
/api/v1
```

---

## Environment Configuration

FRAMEO uses environment variables for runtime settings and external integration credentials.

| Variable | Description |
| :--- | :--- |
| `FRAMEO_API_ACCESS_TOKEN` | Server-side API access token |
| `FRAMEO_PORT` | Application port |
| `FRAMEO_TMDB_ENABLED` | Enable or disable TMDB integration |
| `FRAMEO_GEMINI_ENABLED` | Enable or disable Gemini integration |
| `TMDB_READ_ACCESS_TOKEN` | TMDB integration credential |
| `GEMINI_API_KEY` | Google Gemini integration credential |

Example local configuration:

```powershell
$env:FRAMEO_PORT = "8000"
$env:FRAMEO_API_ACCESS_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:FRAMEO_TMDB_ENABLED = "false"
$env:FRAMEO_GEMINI_ENABLED = "false"
```

Configure a strong API access token through your environment or secret manager.

External integrations are disabled by default in the production entry point and can be enabled when their credentials are configured.

> [!IMPORTANT]
> Never commit real API keys, access tokens, passwords or private user information.

---

## Testing

<div align="center">

<br>

<p>
    <img src="https://img.shields.io/badge/Python_Tests-5430_Passed-238636?style=for-the-badge&logo=pytest&logoColor=white" alt="Python tests"/>
    <img src="https://img.shields.io/badge/Failed-0-238636?style=for-the-badge" alt="Failed tests"/>
    <img src="https://img.shields.io/badge/JS_Logic_Checks-5%2F5-238636?style=for-the-badge&logo=javascript&logoColor=white" alt="JavaScript checks"/>
</p>

<br>

<img src="https://img.shields.io/badge/5%2C430_%2F_5%2C430-TESTS_PASSED-238636?style=for-the-badge" alt="5,430 out of 5,430 Python tests passed"/>

<p>
    <strong>100% of Python tests passed at the validated checkpoint.</strong>
</p>

<br>

</div>

### Automated Python Tests

```powershell
python -m pytest -q
```

Validated result at deployment checkpoint `52fe22f`:

```text
5430 passed
```

### Validation Summary

| Category | Result |
| :--- | :---: |
| Original Python test suite | 5,424 passed |
| Deployment security tests | 6 passed |
| Total Python tests | **5,430 passed** |
| Isolated JavaScript logic checks | 5 passed |

The JavaScript checks used simulated services to validate recommendation restoration and session-related behavior.

These checks are separate from a complete browser automation suite.

---

## Production Validation

FRAMEO was validated in production on **December 8, 2026**.

| Validation | Status |
| :--- | :---: |
| Public deployment | ✅ |
| HTTPS connectivity | ✅ |
| API availability | ✅ |
| Movie catalog | ✅ |
| TMDB integration | ✅ |
| Gemini integration | ✅ |
| User registration and login | ✅ |
| Favorites persistence | ✅ |
| Watchlist persistence | ✅ |
| Ratings persistence | ✅ |
| Preferences persistence | ✅ |
| Data persistence after server restart | ✅ |
| AI recommendation card restoration | ✅ |
| Frontend revision verification | ✅ |

### HTTP Validation

<div align="center">

<br>

<img src="docs/readme-http.svg" width="100%" alt="35 successful requests out of 35, zero HTTP errors and 100% observed success"/>

<br><br>

</div>

The result represents the successful sequential validation run against the correct production endpoints. It is not a long-term uptime guarantee.

---

## Performance

The deployed application was evaluated through sequential HTTP requests to the frontend and API.

| Endpoint | Average | Minimum | Maximum |
| :--- | ---: | ---: | ---: |
| Frontend `/` | 159 ms | 122 ms | 241 ms |
| `/api/v1/health` | 98 ms | 91 ms | 114 ms |
| `/api/v1/health/live` | 94 ms | 88 ms | 104 ms |
| `/api/v1/health/ready` | 88 ms | 83 ms | 90 ms |
| `/api/v1/movies/stats` | 133 ms | 119 ms | 159 ms |
| `/api/v1/movies/genres` | 117 ms | 109 ms | 129 ms |
| `/api/v1/movies` | 796 ms | 723 ms | 895 ms |

### Average Response Times

```text
Readiness             88 ms   ██
Health Live           94 ms   ██
Health                98 ms   ██
Genres               117 ms   ███
Catalog Statistics   133 ms   ███
Frontend             159 ms   ████
Movie Catalog        796 ms   ████████████████████
```

> Measurements include network latency and represent five sequential requests per endpoint. They are not concurrent load tests, browser rendering benchmarks or Gemini response-time measurements.

---

## Deployment

<div align="center">

<br>

<img src="https://img.shields.io/badge/Hosting-Enzonic-2563EB?style=for-the-badge" alt="Enzonic"/>
<img src="https://img.shields.io/badge/Environment-Production-238636?style=for-the-badge" alt="Production"/>
<img src="https://img.shields.io/badge/HTTPS-Enabled-238636?style=for-the-badge" alt="HTTPS"/>

<br><br>

</div>

### Production Environment

| Resource | Configuration |
| :--- | :--- |
| Hosting | Enzonic |
| Runtime | Python 3.14 |
| Application Server | Uvicorn |
| Workers | 1 |
| Memory Allocation | 512 MiB |
| Storage Allocation | 1 GiB |
| Database | SQLite |
| Frontend Delivery | Versioned JavaScript modules |
| Transport | HTTPS |
| Reported Hosting Cost | €0 |

### Deployment Workflow

```mermaid
flowchart LR
    A["GitHub Repository"] --> B["Deployment Worktree"]
    B --> C["Deployment Package"]
    C --> D["Enzonic Server"]
    D --> E["Uvicorn"]
    E --> F["FRAMEO Live"]

    classDef source fill:#172033,stroke:#475569,color:#ffffff
    classDef deploy fill:#172b46,stroke:#60a5fa,color:#ffffff
    classDef live fill:#123b36,stroke:#2dd4bf,color:#ffffff

    class A,B,C source
    class D,E deploy
    class F live
```

The deployment process preserves runtime databases and keeps integration credentials outside version control.

The frontend uses a revision identifier derived from its JavaScript module graph to prevent outdated browser assets from being mixed with new releases.

### Latest Verified Frontend Revision

```text
977b7889e812b9c7
```

The final preference-validation update was deployed and verified through file hashes. Its new warning message has not yet been explicitly tested in a browser.

For operational procedures and deployment validation details, see:

**[Deployment Documentation](docs/deployment_enzonic.md)**

---

## Project Status

<div align="center">

<br>

<p>
    <img src="https://img.shields.io/badge/Core_Application-Completed-238636?style=for-the-badge" alt="Core completed"/>
    <img src="https://img.shields.io/badge/Production_Deployment-Validated-238636?style=for-the-badge" alt="Deployment validated"/>
    <img src="https://img.shields.io/badge/Portfolio-Finalization-2563EB?style=for-the-badge" alt="Portfolio finalization"/>
</p>

<br>

<table width="80%" align="center">
<thead>
<tr>
<th width="65%" align="center">Milestone</th>
<th width="35%" align="center">Status</th>
</tr>
</thead>
<tbody>
<tr>
<td align="left">Application development</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Data processing</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Recommendation systems</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Backend integration</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Frontend integration</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Automated testing</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Final adjustments</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Production deployment</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Production persistence validation</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Technical documentation</td>
<td align="center">✅ Completed</td>
</tr>
<tr>
<td align="left">Portfolio finalization</td>
<td align="center">🔵 In progress</td>
</tr>
</tbody>
</table>

<br>

<p><strong>Current Version</strong></p>

<img src="https://img.shields.io/badge/FRAMEO-v0.1.0-2563EB?style=for-the-badge" alt="FRAMEO version 0.1.0"/>

<br><br>

</div>

---

## Acknowledgments

FRAMEO incorporates data and services from the following projects and providers:

- [GroupLens / MovieLens](https://grouplens.org/datasets/movielens/) — movie and rating data.
- [The Movie Database](https://www.themoviedb.org/) — movie metadata and artwork.
- [Google Gemini](https://ai.google.dev/) — generative AI integration.
- [FastAPI](https://fastapi.tiangolo.com/) — REST API framework.
- [Python](https://www.python.org/) — application development and data processing.

This project uses the TMDB API but is not endorsed or certified by TMDB.

---

## Author

<div align="center">

<br>

### CntrlZ

**Software Engineering · Data Analytics · Artificial Intelligence**

Creator and developer of FRAMEO.

<br>

<a href="https://github.com/CntrlZGit">
    <img src="https://img.shields.io/badge/GitHub-CntrlZGit-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub profile"/>
</a>

<br><br>

</div>

---

<div align="center">

<br>

<img src="docs/frameo-banner.svg" width="60%" alt="FRAMEO"/>

<br><br>

**Your next favorite movie.**

Designed & developed by **CntrlZ**

[Live Demo](https://frameo.enzonic.dev/?v=977b7889e812b9c7) · [Documentation](docs/deployment_enzonic.md) · [GitHub](https://github.com/CntrlZGit)

<br>

</div>
