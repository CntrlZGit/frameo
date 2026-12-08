<div align="center">

<img src="portfolio-card.svg" width="100%" alt="FRAMEO — Intelligent Movie Discovery Platform. Developed by CntrlZ. 9,742 movies, 100,836 historical ratings, 5,430 Python tests passed at the validated checkpoint, and five recommendation approaches."/>

<br>

<a href="https://frameo.enzonic.dev/?v=977b7889e812b9c7"><img src="https://img.shields.io/badge/LIVE_DEMO-2563EB?style=for-the-badge" alt="Live demo"/></a>
<a href="../README.md"><img src="https://img.shields.io/badge/REPOSITORY-334155?style=for-the-badge" alt="Repository overview"/></a>
<a href="deployment_enzonic.md"><img src="https://img.shields.io/badge/DOCUMENTATION-334155?style=for-the-badge" alt="Deployment documentation"/></a>

<br><br>

</div>

---

## Project overview

FRAMEO is an independent portfolio project that transforms a structured movie dataset into a personalized discovery experience. It combines a searchable catalog, multiple recommendation strategies, persistent user accounts and a conversational AI assistant in a single browser application.

## The engineering challenge

The challenge was not simply to display movie information, but to connect data preparation, recommendation logic, backend services, user-facing interactions and external APIs into an application that could operate under real deployment constraints.

The project also needed to retain user data across restarts, protect integration credentials, handle limited provider resources and deliver frontend updates reliably on a small hosting instance.

## Solution

| Area | Implementation |
| --- | --- |
| Data engineering | MovieLens-derived SQLite catalog with 9,742 movies and 100,836 historical ratings |
| Recommendation systems | Popularity, content-based, collaborative, hybrid and cold-start approaches |
| Backend | Python, FastAPI, Pydantic and modular application services |
| Frontend | HTML, CSS and native JavaScript modules with a hash-based router |
| Generative AI | Google Gemini conversational discovery linked to catalog entries |
| Metadata | TMDB artwork and movie metadata |
| Personalization | Authentication, favorites, watchlists, ratings and viewing preferences |
| Deployment | Enzonic, HTTPS, persistent databases and versioned frontend delivery |

## Selected engineering decisions

- **Independent recommendation services:** conventional recommender approaches remain available without requiring a generative AI call for every discovery request.
- **Separated persistence:** the source movie catalog and application user data use separate databases.
- **Bounded integration use:** provider limits, caching and server-side credentials help manage external services under constrained resources.
- **Navigation-safe assistant:** recommendation IDs and movie details are retained during in-app navigation, avoiding a repeated Gemini request when restoring cards.
- **Revisioned frontend:** module paths incorporate a release identifier to mitigate stale browser code after deployment.

## Verified results

| Metric | Observed result |
| --- | ---: |
| Movies in the initial catalog | 9,742 |
| Original MovieLens users | 610 |
| Historical ratings | 100,836 |
| Python tests passed at checkpoint 52fe22f | 5,430 |
| Isolated JavaScript logic checks passed | 5 |
| Successful HTTP requests in sequential validation | 35/35 |
| Hosting expenditure reported at validation | EUR 0 |

On December 8, 2026, the operator confirmed HTTPS access, live TMDB and Gemini integration, recommendation card restoration across navigation, and persistence of favorites, watchlists, ratings and valid preferences after a server restart.

### Observed production response times

| Endpoint | Mean |
| --- | ---: |
| Frontend HTML | 159 ms |
| API health | 98 ms |
| Catalog statistics | 133 ms |
| Movie catalog | 796 ms |

Five sequential requests were measured per endpoint, including network latency. These are not concurrent load-test results, browser rendering benchmarks, Gemini latency measurements or long-term uptime guarantees.

## Skills demonstrated

Python application development, REST API design, data processing, SQL and SQLite, recommender systems, frontend engineering, third-party API integration, authentication, regression testing, deployment troubleshooting, technical documentation and resource-conscious hosting.

## Short portfolio description

FRAMEO is a full-stack movie discovery platform combining data analytics, five recommendation approaches and a Gemini-powered AI assistant. Built with Python, FastAPI, SQLite and native JavaScript, the application integrates a 9,742-movie catalog, persistent user personalization and TMDB metadata. Deployed over HTTPS on a free Enzonic instance, it passed 5,430 automated Python tests at its validated deployment checkpoint.

## Suggested CV entry

**FRAMEO — Full-Stack Movie Discovery Platform | Independent Project**

- Developed a Python/FastAPI and JavaScript application integrating a catalog of 9,742 movies and 100,836 historical ratings.
- Implemented movie discovery, five recommendation approaches, persistent user personalization and conversational AI integration.
- Validated the deployment with 5,430 passing Python tests and 35 successful sequential production HTTP requests.
- Deployed the application over HTTPS on a resource-constrained free hosting instance, resolving frontend cache and navigation-state issues.

## Demo and limitations

The demonstration is hosted on a free instance and may be subject to hosting renewal requirements and external provider availability. The final preference-warning change was hash-verified after deployment; its warning behavior has not been explicitly exercised in a browser. The reported Python test count applies to the validated checkpoint, not a new test execution on later documentation changes. The portfolio case study describes technical validation, not a security certification or licensing review.

Movie and rating data: GroupLens / MovieLens. Artwork and metadata: TMDB. Generative AI: Google Gemini. This project uses the TMDB API but is not endorsed or certified by TMDB.
