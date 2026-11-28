
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for user management and personalized recommendations."""

import pytest

from frameo.users.schemas import UserPreferences

from frameo.users.security import (
    generate_session_token,
    hash_session_token,
)

from frameo.users.exceptions import (
    InvalidCredentialsError,
    InvalidSessionError,
    ExpiredSessionError,
    UsernameAlreadyExistsError,
    UserValidationError,
    UserMovieNotFoundError,
)


# ============================================================
# 01. ACCOUNT REGISTRATION AND AUTHENTICATION
# ============================================================

def test_register_and_login(
    user_service,
    user_credentials,
):
    profile = user_service.register(**user_credentials)

    session = user_service.login(
        user_credentials["username"].upper(),
        user_credentials["password"],
    )

    assert session.user == profile
    assert user_service.authenticate(session.token) == profile

    assert session.token not in repr(session)

    assert user_service.repository.get_session(
        hash_session_token(session.token)
    ) is not None


def test_duplicate_registration(
    user_service,
    user_credentials,
):
    user_service.register(**user_credentials)

    with pytest.raises(UsernameAlreadyExistsError):
        user_service.register(**user_credentials)


@pytest.mark.parametrize(
    "username, password",
    [
        ("test_user", "Incorrect-Password-2026!"),
        ("unknown_user", "Frameo-Test-Password-2026!"),
    ],
)
def test_invalid_credentials(
    user_service,
    user_credentials,
    username,
    password,
):
    user_service.register(**user_credentials)

    with pytest.raises(InvalidCredentialsError):
        user_service.login(username, password)


def test_invalid_session(user_service):
    with pytest.raises(InvalidSessionError):
        user_service.authenticate(
            generate_session_token()
        )


def test_expired_session(
    user_service,
    authenticated_user,
):
    token = generate_session_token()

    user_service.repository.create_session(
        user_id=authenticated_user.user.user_id,
        token_hash=hash_session_token(token),
        created_at=1000,
        expires_at=2000,
    )

    with pytest.raises(ExpiredSessionError):
        user_service.authenticate(token)

    assert user_service.repository.get_session(
        hash_session_token(token)
    ) is None


# ============================================================
# 02. SESSION REVOCATION
# ============================================================

def test_logout(
    user_service,
    authenticated_user,
):
    token = authenticated_user.token

    assert user_service.logout(token)

    with pytest.raises(InvalidSessionError):
        user_service.authenticate(token)


def test_logout_all(
    user_service,
    authenticated_user,
    user_credentials,
):
    second_session = user_service.login(
        user_credentials["username"],
        user_credentials["password"],
    )

    assert user_service.logout_all(
        authenticated_user.token
    ) == 2

    for token in (
        authenticated_user.token,
        second_session.token,
    ):
        with pytest.raises(InvalidSessionError):
            user_service.authenticate(token)


def test_password_change(
    user_service,
    authenticated_user,
    user_credentials,
):
    new_password = "Frameo-New-Password-2026!"

    user_service.change_password(
        authenticated_user.token,
        user_credentials["password"],
        new_password,
    )

    with pytest.raises(InvalidSessionError):
        user_service.authenticate(
            authenticated_user.token
        )

    with pytest.raises(InvalidCredentialsError):
        user_service.login(
            user_credentials["username"],
            user_credentials["password"],
        )

    session = user_service.login(
        user_credentials["username"],
        new_password,
    )

    assert session.user.user_id == (
        authenticated_user.user.user_id
    )


# ============================================================
# 03. PERSONAL PROFILE MANAGEMENT
# ============================================================

def test_profile_update(
    user_service,
    authenticated_user,
):
    profile = user_service.update_profile(
        authenticated_user.token,
        "Updated User",
    )

    assert profile.display_name == "Updated User"

    assert user_service.get_profile(
        authenticated_user.token
    ) == profile


def test_preference_genre_normalization(
    user_service,
    authenticated_user,
):
    preferences = user_service.set_preferences(
        authenticated_user.token,
        UserPreferences(
            favorite_genres=("sci-fi",),
            excluded_genres=("horror",),
        ),
    )

    assert preferences.favorite_genres == ("Sci-Fi",)
    assert preferences.excluded_genres == ("Horror",)

    assert user_service.get_preferences(
        authenticated_user.token
    ) == preferences


def test_unknown_genre_rejected(
    user_service,
    authenticated_user,
):
    with pytest.raises(UserValidationError):
        user_service.set_preferences(
            authenticated_user.token,
            UserPreferences(
                favorite_genres=("Unknown Genre",),
            ),
        )


@pytest.mark.parametrize(
    "method, arguments",
    [
        ("set_rating", (999999, 4.5)),
        ("add_favorite", (999999,)),
        ("add_watchlist_movie", (999999,)),
    ],
)
def test_unknown_catalog_movie(
    user_service,
    authenticated_user,
    method,
    arguments,
):
    operation = getattr(user_service, method)

    with pytest.raises(UserMovieNotFoundError):
        operation(
            authenticated_user.token,
            *arguments,
        )


def test_authenticated_user_isolation(
    user_service,
    authenticated_user,
    second_user_credentials,
):
    first_token = authenticated_user.token

    user_service.set_rating(first_token, 1, 5.0)
    user_service.add_favorite(first_token, 1)
    user_service.add_watchlist_movie(first_token, 2)

    user_service.set_preferences(
        first_token,
        UserPreferences(favorite_genres=("Action",)),
    )

    user_service.register(**second_user_credentials)

    second = user_service.login(
        second_user_credentials["username"],
        second_user_credentials["password"],
    )

    assert user_service.get_ratings(second.token) == []
    assert user_service.get_favorites(second.token) == []
    assert user_service.get_watchlist(second.token) == []

    assert not user_service.get_preferences(
        second.token
    ).has_preferences


def test_account_deletion(
    user_service,
    authenticated_user,
    user_credentials,
):
    token = authenticated_user.token

    with pytest.raises(InvalidCredentialsError):
        user_service.delete_account(
            token,
            "Incorrect-Password-2026!",
        )

    assert user_service.authenticate(token)

    assert user_service.delete_account(
        token,
        user_credentials["password"],
    )

    assert user_service.repository.get_user(
        authenticated_user.user.user_id
    ) is None

    with pytest.raises(InvalidSessionError):
        user_service.authenticate(token)


# ============================================================
# 04. PERSONALIZED RECOMMENDATIONS
# ============================================================

def test_cold_start(
    personalization_service,
    authenticated_user,
):
    result = personalization_service.recommend(
        authenticated_user.token,
        limit=3,
        min_votes=0,
    )

    assert result["strategy"] == "cold_start"
    assert result["personal_rating_count"] == 0
    assert result["preferences_applied"] is False
    assert len(result["items"]) == 3

    assert personalization_service._hybrid_recommender is None


def test_preference_based_recommendations(
    personalization_service,
    user_service,
    authenticated_user,
):
    token = authenticated_user.token

    user_service.set_preferences(
        token,
        UserPreferences(
            favorite_genres=("Sci-Fi",),
            excluded_genres=("Horror",),
            year_from=1990,
            min_rating=3.5,
        ),
    )

    result = personalization_service.recommend(
        token,
        limit=10,
        min_votes=0,
    )

    assert result["strategy"] == "preference_based"
    assert result["preferences_applied"]
    assert result["items"]

    for movie in result["items"]:
        assert "Sci-Fi" in movie["genres"]
        assert "Horror" not in movie["genres"]
        assert movie["release_year"] >= 1990
        assert movie["average_rating"] >= 3.5


def test_hybrid_personalization(
    personalization_service,
    user_service,
    authenticated_user,
):
    token = authenticated_user.token

    ratings = {
        1: 2.0,
        3: 5.0,
        4: 4.5,
    }

    for movie_id, rating in ratings.items():
        user_service.set_rating(
            token,
            movie_id,
            rating,
        )

    result = personalization_service.recommend(
        token,
        limit=3,
        min_votes=0,
    )

    assert result["strategy"] == "hybrid"
    assert result["personal_rating_count"] == 3
    assert result["items"]

    assert all(
        movie["movie_id"] not in ratings
        for movie in result["items"]
    )


def test_personalized_pagination(
    personalization_service,
    authenticated_user,
):
    token = authenticated_user.token

    first = personalization_service.recommend(
        token,
        limit=2,
        min_votes=0,
    )

    second = personalization_service.recommend(
        token,
        limit=2,
        offset=2,
        min_votes=0,
    )

    first_ids = {
        movie["movie_id"]
        for movie in first["items"]
    }

    second_ids = {
        movie["movie_id"]
        for movie in second["items"]
    }

    assert len(first_ids) == 2
    assert len(second_ids) == 2
    assert first_ids.isdisjoint(second_ids)
    assert first["pagination"]["has_more"] is True


def test_empty_personalized_results(
    personalization_service,
    user_service,
    authenticated_user,
):
    token = authenticated_user.token

    user_service.set_preferences(
        token,
        UserPreferences(year_from=2090),
    )

    result = personalization_service.recommend(
        token,
        limit=5,
        min_votes=0,
    )

    assert result["items"] == []
    assert result["pagination"]["returned_count"] == 0
    assert result["pagination"]["has_more"] is False


def test_unauthorized_personalization(
    personalization_service,
):
    with pytest.raises(InvalidSessionError):
        personalization_service.recommend(
            generate_session_token()
        )
