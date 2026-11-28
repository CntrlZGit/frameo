
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for persistent user data and repository operations."""

import pytest

from frameo.users.repository import UserRepository
from frameo.users.schemas import UserPreferences

from frameo.users.security import (
    hash_password,
    generate_session_token,
    hash_session_token,
)

from frameo.users.exceptions import (
    UsernameAlreadyExistsError,
    UserNotFoundError,
)


# ============================================================
# 01. LOCAL TEST FIXTURES
# ============================================================

@pytest.fixture(scope="module")
def password_hash():
    """Generate a reusable hash for synthetic repository accounts."""

    return hash_password("Frameo-Test-Password-2026!")


@pytest.fixture
def stored_user(user_repository, password_hash):
    """Create a persistent test account."""

    return user_repository.create_user(
        username="test_user",
        password_hash=password_hash,
        display_name="Test User",
    )


@pytest.fixture
def second_stored_user(user_repository, password_hash):
    """Create an independent test account."""

    return user_repository.create_user(
        username="second_user",
        password_hash=password_hash,
        display_name="Second User",
    )


# ============================================================
# 02. USER ACCOUNT OPERATIONS
# ============================================================

def test_create_user(stored_user):
    assert stored_user.user_id > 0
    assert stored_user.username == "test_user"
    assert stored_user.display_name == "Test User"
    assert stored_user.is_active is True


def test_get_user(user_repository, stored_user):
    assert user_repository.get_user(
        stored_user.user_id
    ) == stored_user


def test_get_unknown_user(user_repository):
    assert user_repository.get_user(999999) is None


def test_username_normalization(
    user_repository,
    password_hash,
):
    user = user_repository.create_user(
        username="  TEST_USER  ",
        password_hash=password_hash,
        display_name="  Test User  ",
    )

    assert user.username == "test_user"
    assert user.display_name == "Test User"


def test_duplicate_username_rejected(
    user_repository,
    stored_user,
    password_hash,
):
    with pytest.raises(UsernameAlreadyExistsError):
        user_repository.create_user(
            username="TEST_USER",
            password_hash=password_hash,
            display_name="Duplicate User",
        )


def test_get_credentials(
    user_repository,
    stored_user,
    password_hash,
):
    profile, encoded = user_repository.get_credentials(
        "TEST_USER"
    )

    assert profile == stored_user
    assert encoded == password_hash


def test_public_profile_excludes_password(stored_user):
    profile = stored_user.to_dict()

    assert "password" not in profile
    assert "password_hash" not in profile


def test_update_display_name(
    user_repository,
    stored_user,
):
    updated = user_repository.update_display_name(
        stored_user.user_id,
        "Updated User",
    )

    assert updated.display_name == "Updated User"
    assert updated.user_id == stored_user.user_id

    assert user_repository.get_user(
        stored_user.user_id
    ) == updated


def test_update_unknown_user(user_repository):
    with pytest.raises(UserNotFoundError):
        user_repository.update_display_name(
            999999,
            "Unknown User",
        )


# ============================================================
# 03. PERSONAL PREFERENCES
# ============================================================

def test_default_preferences(
    user_repository,
    stored_user,
):
    preferences = user_repository.get_preferences(
        stored_user.user_id
    )

    assert preferences == UserPreferences()
    assert not preferences.has_preferences


def test_save_preferences(
    user_repository,
    stored_user,
):
    preferences = UserPreferences(
        favorite_genres=("Sci-Fi", "Action"),
        excluded_genres=("Horror",),
        year_from=1990,
        year_to=2020,
        min_rating=3.5,
    )

    user_repository.set_preferences(
        stored_user.user_id,
        preferences,
    )

    assert user_repository.get_preferences(
        stored_user.user_id
    ) == preferences


def test_preferences_isolation(
    user_repository,
    stored_user,
    second_stored_user,
):
    user_repository.set_preferences(
        stored_user.user_id,
        UserPreferences(favorite_genres=("Action",)),
    )

    assert user_repository.get_preferences(
        second_stored_user.user_id
    ) == UserPreferences()


# ============================================================
# 04. PERSONAL RATINGS
# ============================================================

def test_create_rating(user_repository, stored_user):
    rating = user_repository.set_rating(
        stored_user.user_id,
        1,
        4.5,
    )

    assert rating.movie_id == 1
    assert rating.rating == 4.5
    assert rating.user_id == stored_user.user_id


def test_update_rating(user_repository, stored_user):
    first = user_repository.set_rating(
        stored_user.user_id, 1, 3.0
    )

    updated = user_repository.set_rating(
        stored_user.user_id, 1, 5.0
    )

    assert updated.rating == 5.0
    assert updated.created_at == first.created_at

    assert len(
        user_repository.get_ratings(stored_user.user_id)
    ) == 1


def test_delete_rating(user_repository, stored_user):
    user_repository.set_rating(
        stored_user.user_id, 1, 4.0
    )

    assert user_repository.delete_rating(
        stored_user.user_id, 1
    )

    assert user_repository.get_rating(
        stored_user.user_id, 1
    ) is None

    assert not user_repository.delete_rating(
        stored_user.user_id, 1
    )


def test_rating_isolation(
    user_repository,
    stored_user,
    second_stored_user,
):
    user_repository.set_rating(
        stored_user.user_id, 1, 5.0
    )

    user_repository.set_rating(
        second_stored_user.user_id, 1, 2.0
    )

    assert user_repository.get_rating(
        stored_user.user_id, 1
    ).rating == 5.0

    assert user_repository.get_rating(
        second_stored_user.user_id, 1
    ).rating == 2.0


# ============================================================
# 05. PERSONAL MOVIE COLLECTIONS
# ============================================================

@pytest.mark.parametrize(
    "add_method, get_method, remove_method",
    [
        (
            "add_favorite",
            "get_favorites",
            "remove_favorite",
        ),
        (
            "add_watchlist_movie",
            "get_watchlist",
            "remove_watchlist_movie",
        ),
    ],
)
def test_movie_collection_operations(
    user_repository,
    stored_user,
    add_method,
    get_method,
    remove_method,
):
    add = getattr(user_repository, add_method)
    get = getattr(user_repository, get_method)
    remove = getattr(user_repository, remove_method)

    entry = add(stored_user.user_id, 1)

    assert entry.movie_id == 1
    assert add(stored_user.user_id, 1) == entry
    assert len(get(stored_user.user_id)) == 1

    assert remove(stored_user.user_id, 1)
    assert get(stored_user.user_id) == []
    assert not remove(stored_user.user_id, 1)


def test_movie_collection_isolation(
    user_repository,
    stored_user,
    second_stored_user,
):
    user_repository.add_favorite(
        stored_user.user_id, 1
    )

    user_repository.add_watchlist_movie(
        stored_user.user_id, 2
    )

    assert user_repository.get_favorites(
        second_stored_user.user_id
    ) == []

    assert user_repository.get_watchlist(
        second_stored_user.user_id
    ) == []


# ============================================================
# 06. SESSION PERSISTENCE AND REVOCATION
# ============================================================

def test_session_persistence(user_repository, stored_user):
    digest = hash_session_token(
        generate_session_token()
    )

    user_repository.create_session(
        stored_user.user_id,
        digest,
        1000,
        2000,
    )

    session = user_repository.get_session(digest)

    assert session["user_id"] == stored_user.user_id
    assert session["created_at"] == 1000
    assert session["expires_at"] == 2000


def test_expired_session_cleanup(
    user_repository,
    stored_user,
):
    expired = hash_session_token(generate_session_token())
    active = hash_session_token(generate_session_token())

    user_repository.create_session(
        stored_user.user_id, expired, 1000, 2000
    )

    user_repository.create_session(
        stored_user.user_id, active, 1000, 3000
    )

    assert user_repository.delete_expired_sessions(2000) == 1

    assert user_repository.get_session(expired) is None
    assert user_repository.get_session(active) is not None


def test_password_update_revokes_sessions(
    user_repository,
    stored_user,
):
    digest = hash_session_token(generate_session_token())

    user_repository.create_session(
        stored_user.user_id, digest, 1000, 2000
    )

    new_hash = hash_password(
        "Frameo-New-Password-2026!"
    )

    user_repository.update_password_hash(
        stored_user.user_id,
        new_hash,
    )

    assert user_repository.get_session(digest) is None

    _, stored_hash = user_repository.get_credentials(
        stored_user.username
    )

    assert stored_hash == new_hash


# ============================================================
# 07. DATABASE PERSISTENCE AND ACCOUNT DELETION
# ============================================================

def test_repository_persistence(
    user_repository,
    stored_user,
):
    user_repository.set_rating(
        stored_user.user_id, 1, 4.5
    )

    reopened = UserRepository(
        user_repository.database_path
    )

    assert reopened.get_user(
        stored_user.user_id
    ) == stored_user

    assert reopened.get_rating(
        stored_user.user_id, 1
    ).rating == 4.5


def test_account_deletion_cascades(
    user_repository,
    stored_user,
    second_stored_user,
):
    user_id = stored_user.user_id

    digest = hash_session_token(generate_session_token())

    user_repository.create_session(
        user_id, digest, 1000, 2000
    )

    user_repository.set_rating(user_id, 1, 5.0)
    user_repository.add_favorite(user_id, 1)
    user_repository.add_watchlist_movie(user_id, 2)

    user_repository.set_preferences(
        user_id,
        UserPreferences(favorite_genres=("Action",)),
    )

    assert user_repository.delete_user(user_id)
    assert user_repository.get_user(user_id) is None
    assert user_repository.get_session(digest) is None

    from contextlib import closing
    from frameo.users.database import get_connection

    with closing(
        get_connection(user_repository.database_path)
    ) as connection:

        for table in (
            "sessions",
            "preferences",
            "ratings",
            "favorites",
            "watchlist",
        ):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table} WHERE user_id = ?",
                (user_id,),
            ).fetchone()[0]

            assert count == 0

    assert user_repository.get_user(
        second_stored_user.user_id
    ) == second_stored_user
