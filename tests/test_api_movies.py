
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Integration tests for movie catalog and health endpoints."""

import pytest

from frameo.api.schemas.common import (
    MAX_SQLITE_INTEGER,
    MAX_PAGINATION_OFFSET,
)


# ============================================================
# 01. HEALTH ENDPOINTS
# ============================================================

@pytest.mark.parametrize(
    "endpoint",
    ["/health", "/health/live", "/health/ready"],
)
def test_health_endpoints(api_client, api_prefix, endpoint):
    response = api_client.get(f"{api_prefix}{endpoint}")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


# ============================================================
# 02. MOVIE SEARCH
# ============================================================

def test_default_movie_pagination(api_client, api_prefix):
    response = api_client.get(f"{api_prefix}/movies")

    assert response.status_code == 200

    payload = response.json()

    assert len(payload["items"]) == 5
    assert payload["pagination"]["limit"] == 5
    assert payload["pagination"]["offset"] == 0
    assert payload["pagination"]["returned_count"] == 5
    assert payload["pagination"]["has_more"] is True


def test_movie_second_page(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies",
        params={"limit": 5, "offset": 5},
    )

    assert response.status_code == 200

    payload = response.json()

    assert len(payload["items"]) == 1
    assert payload["pagination"]["returned_count"] == 1
    assert payload["pagination"]["has_more"] is False


def test_movie_search_by_title(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies",
        params={"title": "Matrix"},
    )

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 1
    assert items[0]["movie_id"] == 3


def test_movie_search_combined_filters(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies",
        params={
            "genre": "Sci-Fi",
            "year_from": 2000,
            "year_to": 2020,
            "min_rating": 4.0,
            "min_votes": 2,
        },
    )

    assert response.status_code == 200

    movie_ids = {
        item["movie_id"]
        for item in response.json()["items"]
    }

    assert movie_ids == {4, 5}


def test_movie_search_empty_results(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies",
        params={"title": "Nonexistent movie title"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["items"] == []
    assert payload["pagination"]["returned_count"] == 0
    assert payload["pagination"]["has_more"] is False


# ============================================================
# 03. MOVIE COLLECTIONS
# ============================================================

def test_popular_movies(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies/popular",
        params={"limit": 3},
    )

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 3

    counts = [
        movie["rating_count"]
        for movie in items
    ]

    assert counts == sorted(counts, reverse=True)


def test_top_rated_movies(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies/top-rated",
        params={"limit": 3, "min_votes": 2},
    )

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 3
    assert all(movie["rating_count"] >= 2 for movie in items)

    ratings = [
        movie["average_rating"]
        for movie in items
    ]

    assert ratings == sorted(ratings, reverse=True)


def test_movie_genres(api_client, api_prefix):
    response = api_client.get(f"{api_prefix}/movies/genres")

    assert response.status_code == 200

    payload = response.json()

    assert payload["count"] == 7

    genres = {
        genre["name"]: genre["movie_count"]
        for genre in payload["items"]
    }

    assert genres["Sci-Fi"] == 4
    assert genres["Animation"] == 1
    assert genres["Horror"] == 1


def test_catalog_statistics(api_client, api_prefix):
    response = api_client.get(f"{api_prefix}/movies/stats")

    assert response.status_code == 200

    payload = response.json()

    assert payload["total_movies"] == 6
    assert payload["total_users"] == 4
    assert payload["total_genres"] == 7
    assert payload["total_ratings"] == 24
    assert payload["total_tags"] == 11
    assert payload["links_without_tmdb_id"] == 1


# ============================================================
# 04. MOVIE DETAILS
# ============================================================

def test_movie_details(api_client, api_prefix):
    response = api_client.get(f"{api_prefix}/movies/1")

    assert response.status_code == 200

    movie = response.json()

    assert movie["movie_id"] == 1
    assert movie["original_title"] == "Toy Story"
    assert movie["release_year"] == 1995
    assert movie["tmdb_id"] == 862
    assert movie["rating_count"] == 4
    assert movie["average_rating"] == 4.25

    assert set(movie["genres"]) == {
        "Adventure",
        "Animation",
        "Comedy",
    }

    assert {
        tag["tag"] for tag in movie["tags"]
    } == {"pixar", "animation"}


def test_movie_rating_distribution(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/movies/1/ratings"
    )

    assert response.status_code == 200

    payload = response.json()

    # Support the declared rating distribution collection.
    distribution = payload.get("distribution", payload.get("items"))

    assert distribution is not None
    assert len(distribution) == 10

    frequencies = {
        item["rating"]: item["frequency"]
        for item in distribution
    }

    assert sum(frequencies.values()) == 4
    assert frequencies[3.5] == 1
    assert frequencies[4.0] == 1
    assert frequencies[4.5] == 1
    assert frequencies[5.0] == 1


@pytest.mark.parametrize(
    "endpoint",
    ["/movies/999999999", "/movies/999999999/ratings"],
)
def test_unknown_movie(api_client, api_prefix, endpoint):
    response = api_client.get(f"{api_prefix}{endpoint}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "movie_not_found"


# ============================================================
# 05. HTTP INPUT VALIDATION
# ============================================================

@pytest.mark.parametrize(
    ("endpoint", "parameters"),
    [
        ("/movies/0", {}),
        (f"/movies/{MAX_SQLITE_INTEGER + 1}", {}),
        ("/movies", {"offset": MAX_PAGINATION_OFFSET + 1}),
        ("/movies", {"min_votes": MAX_SQLITE_INTEGER + 1}),
        ("/movies", {"limit": 101}),
    ],
)
def test_invalid_movie_request(
    api_client,
    api_prefix,
    endpoint,
    parameters,
):
    response = api_client.get(
        f"{api_prefix}{endpoint}",
        params=parameters,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
