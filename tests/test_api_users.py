
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Integration tests for user REST endpoints and API security."""

import pytest

from frameo.users.security import generate_session_token


# ============================================================
# 01. ACCOUNT REGISTRATION AND AUTHENTICATION
# ============================================================

def test_register_user(
    api_client,
    api_prefix,
    user_credentials,
):
    response = api_client.post(
        f"{api_prefix}/users/register",
        json=user_credentials,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["username"] == user_credentials["username"]
    assert data["user_id"] > 0
    assert "password" not in data
    assert "password_hash" not in data
    assert response.headers["Cache-Control"] == "no-store"


def test_duplicate_registration(
    api_client,
    api_prefix,
    user_credentials,
):
    url = f"{api_prefix}/users/register"

    assert api_client.post(
        url,
        json=user_credentials,
    ).status_code == 201

    response = api_client.post(
        url,
        json=user_credentials,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == (
        "username_already_exists"
    )


def test_invalid_registration(
    api_client,
    api_prefix,
):
    response = api_client.post(
        f"{api_prefix}/users/register",
        json={
            "username": "x",
            "password": "short",
            "display_name": "Test User",
        },
    )

    assert response.status_code == 422


def test_login(api_authenticated_user):
    assert len(api_authenticated_user["token"]) == 43
    assert api_authenticated_user["token_type"] == "bearer"
    assert api_authenticated_user["expires_at"] > 0
    assert "password_hash" not in api_authenticated_user["user"]


def test_invalid_login(
    api_client,
    api_prefix,
):
    response = api_client.post(
        f"{api_prefix}/users/login",
        json={
            "username": "unknown_user",
            "password": "Incorrect-Password-2026!",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == (
        "invalid_credentials"
    )

    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_password_whitespace_preserved(
    api_client,
    api_prefix,
    user_credentials,
):
    credentials = {
        **user_credentials,
        "password": " Frameo-Test-Password-2026! ",
    }

    registration = api_client.post(
        f"{api_prefix}/users/register",
        json=credentials,
    )

    assert registration.status_code == 201

    login = api_client.post(
        f"{api_prefix}/users/login",
        json={
            "username": credentials["username"],
            "password": credentials["password"],
        },
    )

    assert login.status_code == 200

    incorrect_login = api_client.post(
        f"{api_prefix}/users/login",
        json={
            "username": credentials["username"],
            "password": credentials["password"].strip(),
        },
    )

    assert incorrect_login.status_code == 401


# ============================================================
# 02. SESSION AUTHORIZATION
# ============================================================

@pytest.mark.parametrize(
    "endpoint",
    [
        "/me",
        "/me/preferences",
        "/me/ratings",
        "/me/favorites",
        "/me/watchlist",
        "/me/recommendations",
    ],
)
def test_authentication_required(
    api_client,
    api_prefix,
    endpoint,
):
    response = api_client.get(
        f"{api_prefix}/users{endpoint}"
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.headers["Cache-Control"] == "no-store"


def test_invalid_session_token(
    api_client,
    api_prefix,
):
    response = api_client.get(
        f"{api_prefix}/users/me",
        headers={
            "Authorization": (
                f"Bearer {generate_session_token()}"
            ),
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_session"


def test_logout_revokes_session(
    api_client,
    api_prefix,
    api_auth_headers,
):
    response = api_client.post(
        f"{api_prefix}/users/logout",
        headers=api_auth_headers,
    )

    assert response.status_code == 200

    profile = api_client.get(
        f"{api_prefix}/users/me",
        headers=api_auth_headers,
    )

    assert profile.status_code == 401


def test_logout_all_sessions(
    api_client,
    api_prefix,
    api_auth_headers,
    user_credentials,
):
    login = api_client.post(
        f"{api_prefix}/users/login",
        json={
            "username": user_credentials["username"],
            "password": user_credentials["password"],
        },
    )

    assert login.status_code == 200

    second_headers = {
        "Authorization": f"Bearer {login.json()['token']}",
    }

    response = api_client.post(
        f"{api_prefix}/users/logout-all",
        headers=api_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["revoked_sessions"] == 2

    for headers in (api_auth_headers, second_headers):
        response = api_client.get(
            f"{api_prefix}/users/me",
            headers=headers,
        )

        assert response.status_code == 401


# ============================================================
# 03. USER PROFILE MANAGEMENT
# ============================================================

def test_get_profile(
    api_client,
    api_prefix,
    api_auth_headers,
    user_credentials,
):
    response = api_client.get(
        f"{api_prefix}/users/me",
        headers=api_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["username"] == (
        user_credentials["username"]
    )
    assert response.headers["Cache-Control"] == "no-store"


def test_update_profile(
    api_client,
    api_prefix,
    api_auth_headers,
):
    response = api_client.patch(
        f"{api_prefix}/users/me",
        headers=api_auth_headers,
        json={"display_name": "Updated User"},
    )

    assert response.status_code == 200
    assert response.json()["display_name"] == "Updated User"


def test_change_password(
    api_client,
    api_prefix,
    api_auth_headers,
    user_credentials,
):
    response = api_client.put(
        f"{api_prefix}/users/me/password",
        headers=api_auth_headers,
        json={
            "current_password": user_credentials["password"],
            "new_password": "Frameo-New-Password-2026!",
        },
    )

    assert response.status_code == 200

    profile = api_client.get(
        f"{api_prefix}/users/me",
        headers=api_auth_headers,
    )

    assert profile.status_code == 401


def test_delete_account(
    api_client,
    api_prefix,
    api_auth_headers,
    user_credentials,
):
    response = api_client.request(
        "DELETE",
        f"{api_prefix}/users/me",
        headers=api_auth_headers,
        json={"password": user_credentials["password"]},
    )

    assert response.status_code == 200

    profile = api_client.get(
        f"{api_prefix}/users/me",
        headers=api_auth_headers,
    )

    assert profile.status_code == 401


# ============================================================
# 04. PERSONAL PREFERENCES
# ============================================================

def test_update_preferences(
    api_client,
    api_prefix,
    api_auth_headers,
):
    url = f"{api_prefix}/users/me/preferences"

    response = api_client.put(
        url,
        headers=api_auth_headers,
        json={
            "favorite_genres": ["sci-fi"],
            "excluded_genres": ["Horror"],
            "year_from": 1990,
            "min_rating": 3.5,
        },
    )

    assert response.status_code == 200
    assert response.json()["favorite_genres"] == ["Sci-Fi"]

    stored = api_client.get(
        url,
        headers=api_auth_headers,
    )

    assert stored.status_code == 200
    assert stored.json() == response.json()


def test_unknown_genre(
    api_client,
    api_prefix,
    api_auth_headers,
):
    response = api_client.put(
        f"{api_prefix}/users/me/preferences",
        headers=api_auth_headers,
        json={"favorite_genres": ["Unknown Genre"]},
    )

    assert response.status_code == 422


# ============================================================
# 05. PERSONAL RATINGS
# ============================================================

def test_rating_lifecycle(
    api_client,
    api_prefix,
    api_auth_headers,
):
    url = f"{api_prefix}/users/me/ratings/1"

    response = api_client.put(
        url,
        headers=api_auth_headers,
        json={"rating": 4.5},
    )

    assert response.status_code == 200
    assert response.json()["rating"] == 4.5

    stored = api_client.get(
        url,
        headers=api_auth_headers,
    )

    assert stored.status_code == 200
    assert stored.json()["rating"] == 4.5

    listing = api_client.get(
        f"{api_prefix}/users/me/ratings",
        headers=api_auth_headers,
    )

    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    deleted = api_client.delete(
        url,
        headers=api_auth_headers,
    )

    assert deleted.status_code == 200

    missing = api_client.get(
        url,
        headers=api_auth_headers,
    )

    assert missing.status_code == 404


def test_invalid_rating(
    api_client,
    api_prefix,
    api_auth_headers,
):
    response = api_client.put(
        f"{api_prefix}/users/me/ratings/1",
        headers=api_auth_headers,
        json={"rating": 4.7},
    )

    assert response.status_code == 422


def test_rating_unknown_movie(
    api_client,
    api_prefix,
    api_auth_headers,
):
    response = api_client.put(
        f"{api_prefix}/users/me/ratings/999999",
        headers=api_auth_headers,
        json={"rating": 4.5},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "movie_not_found"


# ============================================================
# 06. FAVORITES AND WATCHLIST
# ============================================================

@pytest.mark.parametrize(
    "collection",
    ["favorites", "watchlist"],
)
def test_movie_collection_lifecycle(
    api_client,
    api_prefix,
    api_auth_headers,
    collection,
):
    base_url = f"{api_prefix}/users/me/{collection}"
    movie_url = f"{base_url}/1"

    response = api_client.put(
        movie_url,
        headers=api_auth_headers,
    )

    assert response.status_code == 200

    repeated = api_client.put(
        movie_url,
        headers=api_auth_headers,
    )

    assert repeated.status_code == 200
    assert repeated.json() == response.json()

    listing = api_client.get(
        base_url,
        headers=api_auth_headers,
    )

    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    deleted = api_client.delete(
        movie_url,
        headers=api_auth_headers,
    )

    assert deleted.status_code == 200

    listing = api_client.get(
        base_url,
        headers=api_auth_headers,
    )

    assert listing.status_code == 200
    assert listing.json()["count"] == 0


# ============================================================
# 07. PERSONALIZED RECOMMENDATIONS
# ============================================================

def test_personalized_recommendations(
    api_client,
    api_prefix,
    api_auth_headers,
):
    response = api_client.get(
        f"{api_prefix}/users/me/recommendations",
        headers=api_auth_headers,
        params={
            "limit": 3,
            "min_votes": 0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["strategy"] == "cold_start"
    assert len(data["items"]) == 3
    assert data["pagination"]["returned_count"] == 3

    assert response.headers["Cache-Control"] == "no-store"


def test_hybrid_recommendations(
    api_client,
    api_prefix,
    api_auth_headers,
):
    ratings = {
        1: 2.0,
        3: 5.0,
        4: 4.5,
    }

    for movie_id, rating in ratings.items():
        response = api_client.put(
            f"{api_prefix}/users/me/ratings/{movie_id}",
            headers=api_auth_headers,
            json={"rating": rating},
        )

        assert response.status_code == 200

    response = api_client.get(
        f"{api_prefix}/users/me/recommendations",
        headers=api_auth_headers,
        params={
            "limit": 3,
            "min_votes": 0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["strategy"] == "hybrid"
    assert data["personal_rating_count"] == 3
    assert data["items"]

    assert all(
        movie["movie_id"] not in ratings
        for movie in data["items"]
    )


# ============================================================
# 08. USER ISOLATION AND API SECURITY
# ============================================================

def test_api_user_isolation(
    api_client,
    api_prefix,
    api_auth_headers,
    second_user_credentials,
):
    response = api_client.put(
        f"{api_prefix}/users/me/ratings/1",
        headers=api_auth_headers,
        json={"rating": 5.0},
    )

    assert response.status_code == 200

    registration = api_client.post(
        f"{api_prefix}/users/register",
        json=second_user_credentials,
    )

    assert registration.status_code == 201

    login = api_client.post(
        f"{api_prefix}/users/login",
        json={
            "username": second_user_credentials["username"],
            "password": second_user_credentials["password"],
        },
    )

    assert login.status_code == 200

    headers = {
        "Authorization": f"Bearer {login.json()['token']}",
    }

    response = api_client.get(
        f"{api_prefix}/users/me/ratings",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_authentication_rate_limit(
    api_client,
    api_prefix,
):
    url = f"{api_prefix}/users/login"

    for _ in range(10):
        response = api_client.post(
            url,
            json={},
        )

        assert response.status_code == 422

    response = api_client.post(url, json={})

    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert response.headers["Cache-Control"] == "no-store"


def test_user_cors_preflight(
    api_client,
    api_prefix,
):
    response = api_client.options(
        f"{api_prefix}/users/me",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": (
                "authorization,content-type"
            ),
        },
    )

    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == (
        "http://localhost:3000"
    )

    assert "PATCH" in response.headers[
        "Access-Control-Allow-Methods"
    ]
