
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Shared fixtures for Frameo backend integration tests."""

import sqlite3

import pytest

from fastapi.testclient import TestClient

from frameo.api.app import create_app
from frameo.api.config import APIConfig
from frameo.storage.database import initialize_database

from frameo.users.repository import UserRepository
from frameo.users.service import UserService
from frameo.users.personalization import PersonalizationService


# ============================================================
# 01. TEST CATALOG DATABASE
# ============================================================

@pytest.fixture
def api_database_path(tmp_path):
    """Create an isolated SQLite catalog for API tests."""

    database_path = tmp_path / "frameo_test.db"

    initialize_database(database_path)

    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")

        connection.executemany(
            """
            INSERT INTO movies (
                movie_id,
                title,
                original_title,
                release_year
            )
            VALUES (?, ?, ?, ?)
            """,
            [
                (1, "Toy Story (1995)", "Toy Story", 1995),
                (2, "Jumanji (1995)", "Jumanji", 1995),
                (3, "The Matrix (1999)", "The Matrix", 1999),
                (4, "Inception (2010)", "Inception", 2010),
                (5, "Interstellar (2014)", "Interstellar", 2014),
                (6, "Alien (1979)", "Alien", 1979),
            ],
        )

        connection.executemany(
            """
            INSERT INTO users (user_id)
            VALUES (?)
            """,
            [(1,), (2,), (3,), (4,)],
        )

        connection.executemany(
            """
            INSERT INTO genres (genre_id, name)
            VALUES (?, ?)
            """,
            [
                (1, "Adventure"),
                (2, "Animation"),
                (3, "Comedy"),
                (4, "Action"),
                (5, "Sci-Fi"),
                (6, "Horror"),
                (7, "Drama"),
            ],
        )

        connection.executemany(
            """
            INSERT INTO movie_genres (movie_id, genre_id)
            VALUES (?, ?)
            """,
            [
                (1, 1), (1, 2), (1, 3),
                (2, 1), (2, 3),
                (3, 4), (3, 5),
                (4, 4), (4, 5),
                (5, 1), (5, 5), (5, 7),
                (6, 5), (6, 6),
            ],
        )

        ratings = [
            (1, 1, 4.5),
            (1, 2, 3.5),
            (1, 3, 5.0),
            (1, 4, 4.5),
            (1, 5, 5.0),
            (1, 6, 3.0),
            (2, 1, 4.0),
            (2, 2, 3.0),
            (2, 3, 5.0),
            (2, 4, 4.5),
            (2, 5, 4.5),
            (2, 6, 4.0),
            (3, 1, 5.0),
            (3, 2, 4.5),
            (3, 3, 3.0),
            (3, 4, 3.5),
            (3, 5, 4.0),
            (3, 6, 2.0),
            (4, 1, 3.5),
            (4, 2, 2.5),
            (4, 3, 4.5),
            (4, 4, 5.0),
            (4, 5, 4.5),
            (4, 6, 4.0),
        ]

        connection.executemany(
            """
            INSERT INTO ratings (
                user_id,
                movie_id,
                rating,
                rated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            [
                (*rating, "2020-01-01T00:00:00+00:00")
                for rating in ratings
            ],
        )

        tags = [
            (1, 1, "pixar"),
            (2, 1, "animation"),
            (3, 2, "adventure"),
            (1, 3, "artificial intelligence"),
            (2, 3, "science fiction"),
            (1, 4, "science fiction"),
            (2, 4, "dreams"),
            (1, 5, "science fiction"),
            (4, 5, "space"),
            (4, 6, "space"),
            (2, 6, "horror"),
        ]

        connection.executemany(
            """
            INSERT INTO tags (
                user_id,
                movie_id,
                tag,
                original_tag,
                tagged_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    user_id,
                    movie_id,
                    tag,
                    tag,
                    "2020-01-01T00:00:00+00:00",
                )
                for user_id, movie_id, tag in tags
            ],
        )

        connection.executemany(
            """
            INSERT INTO links (
                movie_id,
                imdb_id,
                tmdb_id
            )
            VALUES (?, ?, ?)
            """,
            [
                (1, "tt0114709", 862),
                (2, "tt0113497", 8844),
                (3, "tt0133093", 603),
                (4, "tt1375666", 27205),
                (5, "tt0816692", 157336),
                (6, "tt0078748", None),
            ],
        )

        assert connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall() == []

    connection.close()

    return database_path


# ============================================================
# 02. TEST USER DATABASE
# ============================================================

@pytest.fixture
def users_database_path(tmp_path):
    """Provide an isolated path for persistent user data."""

    return tmp_path / "frameo_users_test.db"


# ============================================================
# 03. TEST APPLICATION CONFIGURATION
# ============================================================

@pytest.fixture
def api_config(
    api_database_path,
    users_database_path,
    tmp_path,
):
    """Provide isolated API configuration without external services."""

    return APIConfig(
        environment="testing",
        database_path=api_database_path,
        users_database_path=users_database_path,
        tmdb_cache_path=tmp_path / "tmdb_cache_test.db",
        gemini_cache_path=tmp_path / "gemini_cache_test.db",
        debug=False,
        docs_enabled=True,
        tmdb_enabled=False,
        gemini_enabled=False,
        default_page_size=5,
        max_page_size=100,
        cors_origins=("http://localhost:3000",),
    )


# ============================================================
# 04. TEST APPLICATION
# ============================================================

@pytest.fixture
def api_app(api_config, monkeypatch):
    """Create an isolated FastAPI application."""

    monkeypatch.delenv(
        "FRAMEO_API_ACCESS_TOKEN",
        raising=False,
    )

    return create_app(api_config)


# ============================================================
# 05. HTTP TEST CLIENT
# ============================================================

@pytest.fixture
def api_client(api_app):
    """Provide a test client with managed application lifecycle."""

    with TestClient(api_app) as client:
        yield client


# ============================================================
# 06. API PREFIX
# ============================================================

@pytest.fixture
def api_prefix(api_config):
    """Return the configured API version prefix."""

    return api_config.api_prefix


# ============================================================
# 07. PERSONAL RATING PROFILE
# ============================================================

@pytest.fixture
def api_rating_profile():
    """Provide a valid personal recommendation request."""

    return {
        "profile": {
            "ratings": [
                {"movie_id": 1, "rating": 3.0},
                {"movie_id": 3, "rating": 5.0},
                {"movie_id": 4, "rating": 4.5},
            ],
        },
        "limit": 3,
        "min_votes": 0,
        "min_support": 2,
    }


# ============================================================
# 08. USER REPOSITORY
# ============================================================

@pytest.fixture
def user_repository(users_database_path):
    """Provide an isolated user repository."""

    return UserRepository(
        database_path=users_database_path,
    )


# ============================================================
# 09. USER SERVICE
# ============================================================

@pytest.fixture
def user_service(
    api_database_path,
    users_database_path,
    user_repository,
):
    """Provide an isolated user management service."""

    return UserService(
        database_path=users_database_path,
        catalog_database_path=api_database_path,
        repository=user_repository,
    )


# ============================================================
# 10. PERSONALIZATION SERVICE
# ============================================================

@pytest.fixture
def personalization_service(user_service):
    """Provide an isolated personalization service."""

    return PersonalizationService(
        user_service=user_service,
    )


# ============================================================
# 11. TEST USER CREDENTIALS
# ============================================================

@pytest.fixture
def user_credentials():
    """Provide valid synthetic account credentials."""

    return {
        "username": "test_user",
        "password": "Frameo-Test-Password-2026!",
        "display_name": "Test User",
    }


@pytest.fixture
def second_user_credentials():
    """Provide credentials for a separate synthetic account."""

    return {
        "username": "second_user",
        "password": "Frameo-Second-Password-2026!",
        "display_name": "Second User",
    }


# ============================================================
# 12. AUTHENTICATED DOMAIN USER
# ============================================================

@pytest.fixture
def authenticated_user(
    user_service,
    user_credentials,
):
    """Register and authenticate a domain-level test user."""

    user_service.register(**user_credentials)

    return user_service.login(
        username=user_credentials["username"],
        password=user_credentials["password"],
    )


# ============================================================
# 13. AUTHENTICATED API USER
# ============================================================

@pytest.fixture
def api_authenticated_user(
    api_client,
    api_prefix,
    user_credentials,
):
    """Register and authenticate a user through the REST API."""

    registration = api_client.post(
        f"{api_prefix}/users/register",
        json=user_credentials,
    )

    assert registration.status_code == 201

    login = api_client.post(
        f"{api_prefix}/users/login",
        json={
            "username": user_credentials["username"],
            "password": user_credentials["password"],
        },
    )

    assert login.status_code == 200

    return login.json()


# ============================================================
# 14. AUTHENTICATION HEADERS
# ============================================================

@pytest.fixture
def api_auth_headers(api_authenticated_user):
    """Provide authorization headers for authenticated requests."""

    return {
        "Authorization": (
            f"Bearer {api_authenticated_user['token']}"
        ),
    }
