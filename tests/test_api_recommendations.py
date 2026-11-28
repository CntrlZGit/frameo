
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Integration tests for recommendation API endpoints."""

from copy import deepcopy

import pytest

from frameo.api.schemas.common import (
    MAX_SQLITE_INTEGER,
    MAX_PAGINATION_OFFSET,
)


# ============================================================
# 01. POPULARITY RECOMMENDATIONS
# ============================================================

def test_popularity_recommendations(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/recommendations/popularity",
        params={"limit": 3, "min_votes": 0},
    )

    assert response.status_code == 200, response.text

    items = response.json()["items"]

    assert len(items) == 3

    assert all(
        item["recommendation_type"] == "popularity"
        for item in items
    )

    scores = [item["weighted_rating"] for item in items]

    assert scores == sorted(scores, reverse=True)


# ============================================================
# 02. CONTENT-BASED RECOMMENDATIONS
# ============================================================

def test_content_recommendations(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/recommendations/content/3",
        params={"limit": 3},
    )

    assert response.status_code == 200, response.text

    items = response.json()["items"]

    assert items

    assert all(
        item["movie_id"] != 3
        and item["source_movie_id"] == 3
        and item["recommendation_type"] == "content_based"
        for item in items
    )

    assert all(
        0 <= item["similarity_score"] <= 1
        for item in items
    )


def test_movie_self_similarity(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/recommendations/similarity/3/3"
    )

    assert response.status_code == 200, response.text

    payload = response.json()

    assert payload["movie_id_a"] == 3
    assert payload["movie_id_b"] == 3
    assert payload["similarity_score"] == 1.0


def test_similarity_is_symmetric(api_client, api_prefix):
    first = api_client.get(
        f"{api_prefix}/recommendations/similarity/3/4"
    )

    second = api_client.get(
        f"{api_prefix}/recommendations/similarity/4/3"
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text

    assert (
        first.json()["similarity_score"]
        == second.json()["similarity_score"]
    )


# ============================================================
# 03. PERSONALIZED RECOMMENDATIONS
# ============================================================

@pytest.mark.parametrize(
    "endpoint",
    ["collaborative", "hybrid"],
)
def test_personalized_recommendations(
    api_client,
    api_prefix,
    api_rating_profile,
    endpoint,
):
    response = api_client.post(
        f"{api_prefix}/recommendations/{endpoint}",
        json=api_rating_profile,
    )

    assert response.status_code == 200, response.text

    items = response.json()["items"]

    assert 0 < len(items) <= 3

    rated_ids = {
        item["movie_id"]
        for item in api_rating_profile["profile"]["ratings"]
    }

    assert all(
        item["movie_id"] not in rated_ids
        for item in items
    )

    assert len({
        item["movie_id"] for item in items
    }) == len(items)

    assert all(
        item["recommendation_type"] == endpoint
        for item in items
    )


# ============================================================
# 04. COLD-START RECOMMENDATIONS
# ============================================================

def test_cold_start_recommendations(api_client, api_prefix):
    response = api_client.get(
        f"{api_prefix}/recommendations/cold-start",
        params={"limit": 3, "min_votes": 0},
    )

    assert response.status_code == 200, response.text

    items = response.json()["items"]

    assert len(items) == 3

    assert all(
        item["recommendation_type"] == "popularity"
        for item in items
    )


def test_recommendation_pagination(api_client, api_prefix):
    endpoint = f"{api_prefix}/recommendations/popularity"

    first = api_client.get(
        endpoint,
        params={"limit": 2, "offset": 0, "min_votes": 0},
    )

    second = api_client.get(
        endpoint,
        params={"limit": 2, "offset": 2, "min_votes": 0},
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text

    first_payload = first.json()
    second_payload = second.json()

    first_ids = {
        item["movie_id"]
        for item in first_payload["items"]
    }

    second_ids = {
        item["movie_id"]
        for item in second_payload["items"]
    }

    assert len(first_ids) == 2
    assert len(second_ids) == 2
    assert first_ids.isdisjoint(second_ids)

    assert first_payload["pagination"]["has_more"] is True
    assert second_payload["pagination"]["offset"] == 2


# ============================================================
# 05. INVALID REQUEST PROTECTION
# ============================================================

@pytest.mark.parametrize(
    ("endpoint", "parameters"),
    [
        (
            "/popularity",
            {"offset": MAX_PAGINATION_OFFSET + 1},
        ),
        (
            f"/content/{MAX_SQLITE_INTEGER + 1}",
            {},
        ),
        (
            f"/similarity/1/{MAX_SQLITE_INTEGER + 1}",
            {},
        ),
        (
            "/cold-start",
            {"min_votes": MAX_SQLITE_INTEGER + 1},
        ),
    ],
)
def test_invalid_get_requests_avoid_initialization(
    api_client,
    api_app,
    api_prefix,
    endpoint,
    parameters,
):
    response = api_client.get(
        f"{api_prefix}/recommendations{endpoint}",
        params=parameters,
    )

    assert response.status_code == 422, response.text

    assert api_app.state.resources.get_resource_stats()[
        "initialized_resources"
    ] == []


@pytest.mark.parametrize(
    "endpoint",
    ["collaborative", "hybrid"],
)
def test_oversized_profile_identifier(
    api_client,
    api_app,
    api_prefix,
    api_rating_profile,
    endpoint,
):
    payload = deepcopy(api_rating_profile)

    payload["profile"]["ratings"][0]["movie_id"] = (
        MAX_SQLITE_INTEGER + 1
    )

    response = api_client.post(
        f"{api_prefix}/recommendations/{endpoint}",
        json=payload,
    )

    assert response.status_code == 422, response.text

    assert any(
        detail["location"] == [
            "body", "profile", "ratings", 0, "movie_id"
        ]
        for detail in response.json()["error"]["details"]
    )

    assert api_app.state.resources.get_resource_stats()[
        "initialized_resources"
    ] == []


@pytest.mark.parametrize(
    "endpoint",
    ["collaborative", "hybrid"],
)
def test_unknown_profile_movie(
    api_client,
    api_app,
    api_prefix,
    api_rating_profile,
    endpoint,
):
    payload = deepcopy(api_rating_profile)

    payload["profile"]["ratings"][0]["movie_id"] = 999999999

    response = api_client.post(
        f"{api_prefix}/recommendations/{endpoint}",
        json=payload,
    )

    assert response.status_code == 422, response.text

    assert "unknown movie identifier" in (
        response.json()["error"]["message"].lower()
    )

    assert api_app.state.resources.get_resource_stats()[
        "initialized_resources"
    ] == ["repository"]


def test_unknown_content_movie(
    api_client,
    api_app,
    api_prefix,
):
    response = api_client.get(
        f"{api_prefix}/recommendations/content/999999999"
    )

    assert response.status_code == 404, response.text

    assert api_app.state.resources.get_resource_stats()[
        "initialized_resources"
    ] == ["repository"]


# ============================================================
# 06. SHARED MODEL REUSE
# ============================================================

def test_content_model_is_reused(
    api_client,
    api_app,
    api_prefix,
):
    endpoint = f"{api_prefix}/recommendations/content/3"

    first_response = api_client.get(endpoint)

    assert first_response.status_code == 200

    resources = api_app.state.resources
    first_model = resources.get_content_recommender()

    second_response = api_client.get(endpoint)

    assert second_response.status_code == 200

    assert resources.get_content_recommender() is first_model

    assert first_response.json() == second_response.json()


def test_hybrid_model_is_reused(
    api_client,
    api_app,
    api_prefix,
    api_rating_profile,
):
    response = api_client.post(
        f"{api_prefix}/recommendations/hybrid",
        json=api_rating_profile,
    )

    assert response.status_code == 200, response.text

    resources = api_app.state.resources
    first_model = resources.get_hybrid_recommender()

    response = api_client.get(
        f"{api_prefix}/recommendations/cold-start",
        params={"limit": 3, "min_votes": 0},
    )

    assert response.status_code == 200, response.text

    assert resources.get_hybrid_recommender() is first_model
