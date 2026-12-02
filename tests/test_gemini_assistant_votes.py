# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Regression tests for the assistant minimum vote threshold."""

import json

import pytest

from frameo.integrations.gemini.prompts import build_preference_prompt
from frameo.integrations.gemini.schemas import (
    GeminiGenerationMetadata,
    MoviePreferences,
)
from frameo.integrations.gemini.service import GeminiService


def test_preference_prompt_distinguishes_unspecified_votes():
    """Keep the structured vote count nullable until policy is applied."""

    request = build_preference_prompt("Recommend action movies")
    schema = request.response_schema
    assert schema["properties"]["min_votes"]["nullable"] is True
    assert "min_votes" in schema["required"]
    payload = json.loads(request.prompt.split("\n\n")[-1])
    assert payload["defaults"]["min_votes"] is None


@pytest.mark.parametrize(
    "intent, extracted_votes, expected_votes, expected_ids",
    [
        ("recommendation", None, 10, [2, 3]),
        ("recommendation", 0, 0, [1, 2, 3]),
        ("recommendation", 5, 5, [2, 3]),
        ("recommendation", 50, 50, [3]),
        ("movie_search", None, 0, [1, 2, 3]),
        ("movie_information", None, 0, [1, 2, 3]),
    ],
)
def test_assistant_minimum_votes(
    monkeypatch, intent, extracted_votes, expected_votes, expected_ids,
):
    """Apply the default only to recommendations without a requested minimum."""

    movies = [
        {
            "movie_id": movie_id,
            "title": f"Movie {movie_id}",
            "release_year": 2000,
            "genres": ["Action"],
            "average_rating": 4.0,
            "rating_count": votes,
        }
        for movie_id, votes in [(1, 1), (2, 10), (3, 50)]
    ]

    class Repository:
        def search_movies(self, **kwargs):
            assert kwargs["min_votes"] == expected_votes
            return [
                movie for movie in movies
                if movie["rating_count"] >= kwargs["min_votes"]
            ]

    service = GeminiService(repository=Repository(), cache_enabled=False)
    metadata = GeminiGenerationMetadata(
        model="test-model",
        generated_at="2026-01-01T00:00:00+00:00",
        language="en",
    )

    def generate_json(request):
        if request.prompt_type == "intent_classification":
            return {
                "intent": intent,
                "requires_clarification": False,
                "clarification_question": None,
            }, metadata

        if request.prompt_type == "preferences":
            return {
                **MoviePreferences(genres=("Action",)).to_dict(),
                "min_votes": extracted_votes,
            }, metadata

        payload = json.loads(request.prompt.split("\n\n")[-1])
        assert payload["preferences"]["min_votes"] == expected_votes
        assert payload["allowed_movie_ids"] == expected_ids
        return {
            "answer": "Matching movies.",
            "intent": intent,
            "recommended_movie_ids": expected_ids,
            "requires_clarification": False,
            "clarification_question": None,
        }, metadata

    monkeypatch.setattr(service, "_generate_json", generate_json)

    result = service.ask_assistant("Action movies", language="en")

    assert result.preferences.min_votes == expected_votes
    assert list(result.recommended_movie_ids) == expected_ids
