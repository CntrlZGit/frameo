
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""REST endpoints for user accounts and personalization."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from frameo.api.dependencies import (
    UserServiceDependency,
    PersonalizationServiceDependency,
)

MoviePathIdentifier = Annotated[
    int,
    Path(ge=1, le=2**63 - 1),
]

from frameo.api.schemas.users import (
    UserRegistrationRequest,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserPasswordChangeRequest,
    UserAccountDeletionRequest,
    UserProfileResponse,
    UserSessionResponse,
    UserOperationResponse,
    UserSessionRevocationResponse,
    UserPreferencesRequest,
    UserPreferencesResponse,
    UserRatingRequest,
    UserRatingResponse,
    UserRatingListResponse,
    UserMovieEntryResponse,
    UserMovieListResponse,
    PersonalizedRecommendationResponse,
)

from frameo.users.exceptions import UserRatingNotFoundError


# ============================================================
# 01. ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/users",
    tags=["Users"],
)

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="UserSession",
    description="Authenticated Frameo user session token.",
)


# ============================================================
# 02. SESSION AUTHENTICATION
# ============================================================

def get_session_token(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> str:
    """Extract the bearer token from the authorization header."""

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return credentials.credentials


SessionTokenDependency = Annotated[
    str,
    Depends(get_session_token),
]


# ============================================================
# 03. ACCOUNT REGISTRATION AND AUTHENTICATION
# ============================================================

@router.post(
    "/register",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    request: UserRegistrationRequest,
    service: UserServiceDependency,
):
    """Register a new Frameo user."""

    return service.register(
        username=request.username,
        password=request.password.get_secret_value(),
        display_name=request.display_name,
    ).to_dict()


@router.post(
    "/login",
    response_model=UserSessionResponse,
)
def login_user(
    request: UserLoginRequest,
    service: UserServiceDependency,
):
    """Authenticate a user and issue a session token."""

    return service.login(
        username=request.username,
        password=request.password.get_secret_value(),
    ).to_dict()


@router.post(
    "/logout",
    response_model=UserOperationResponse,
)
def logout_user(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Revoke the current session."""

    service.logout(token)

    return {
        "success": True,
        "message": "Session revoked.",
    }


@router.post(
    "/logout-all",
    response_model=UserSessionRevocationResponse,
)
def logout_all_sessions(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Revoke every active session belonging to the user."""

    revoked_sessions = service.logout_all(token)

    return {
        "success": True,
        "revoked_sessions": revoked_sessions,
    }


# ============================================================
# 04. USER PROFILE MANAGEMENT
# ============================================================

@router.get(
    "/me",
    response_model=UserProfileResponse,
)
def get_user_profile(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Return the authenticated user profile."""

    return service.get_profile(token).to_dict()


@router.patch(
    "/me",
    response_model=UserProfileResponse,
)
def update_user_profile(
    request: UserProfileUpdateRequest,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Update the authenticated user profile."""

    return service.update_profile(
        token=token,
        display_name=request.display_name,
    ).to_dict()


@router.put(
    "/me/password",
    response_model=UserOperationResponse,
)
def change_user_password(
    request: UserPasswordChangeRequest,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Change the account password and revoke existing sessions."""

    service.change_password(
        token=token,
        current_password=(
            request.current_password.get_secret_value()
        ),
        new_password=(
            request.new_password.get_secret_value()
        ),
    )

    return {
        "success": True,
        "message": "Password updated. Please sign in again.",
    }


@router.delete(
    "/me",
    response_model=UserOperationResponse,
)
def delete_user_account(
    request: UserAccountDeletionRequest,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Delete the account and its associated personal data."""

    service.delete_account(
        token=token,
        password=request.password.get_secret_value(),
    )

    return {
        "success": True,
        "message": "Account deleted.",
    }


# ============================================================
# 05. PERSONAL MOVIE PREFERENCES
# ============================================================

@router.get(
    "/me/preferences",
    response_model=UserPreferencesResponse,
)
def get_user_preferences(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Return stored movie preferences."""

    return service.get_preferences(token).to_dict()


@router.put(
    "/me/preferences",
    response_model=UserPreferencesResponse,
)
def set_user_preferences(
    request: UserPreferencesRequest,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Replace the authenticated user's movie preferences."""

    service.authenticate(token)

    return service.set_preferences(
        token=token,
        preferences=request.to_domain_preferences(),
    ).to_dict()


# ============================================================
# 06. PERSONAL MOVIE RATINGS
# ============================================================

@router.get(
    "/me/ratings",
    response_model=UserRatingListResponse,
)
def get_user_ratings(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Return every movie rating belonging to the user."""

    items = [
        rating.to_dict()
        for rating in service.get_ratings(token)
    ]

    return {
        "items": items,
        "count": len(items),
    }


@router.get(
    "/me/ratings/{movie_id}",
    response_model=UserRatingResponse,
)
def get_user_rating(
    movie_id: MoviePathIdentifier,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Return the user's rating for a specific movie."""

    rating = service.get_rating(
        token=token,
        movie_id=movie_id,
    )

    if rating is None:
        raise UserRatingNotFoundError(
            "Personal movie rating not found."
        )

    return rating.to_dict()


@router.put(
    "/me/ratings/{movie_id}",
    response_model=UserRatingResponse,
)
def set_user_rating(
    movie_id: MoviePathIdentifier,
    request: UserRatingRequest,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Create or update a personal movie rating."""

    return service.set_rating(
        token=token,
        movie_id=movie_id,
        rating=request.rating,
    ).to_dict()


@router.delete(
    "/me/ratings/{movie_id}",
    response_model=UserOperationResponse,
)
def delete_user_rating(
    movie_id: MoviePathIdentifier,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Remove a personal movie rating."""

    service.delete_rating(
        token=token,
        movie_id=movie_id,
    )

    return {
        "success": True,
        "message": "Rating removed.",
    }


# ============================================================
# 07. FAVORITE MOVIES
# ============================================================

@router.get(
    "/me/favorites",
    response_model=UserMovieListResponse,
)
def get_user_favorites(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Return the authenticated user's favorite movies."""

    items = [
        movie.to_dict()
        for movie in service.get_favorites(token)
    ]

    return {
        "items": items,
        "count": len(items),
    }


@router.put(
    "/me/favorites/{movie_id}",
    response_model=UserMovieEntryResponse,
)
def add_user_favorite(
    movie_id: MoviePathIdentifier,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Add a movie to the personal favorites collection."""

    return service.add_favorite(
        token=token,
        movie_id=movie_id,
    ).to_dict()


@router.delete(
    "/me/favorites/{movie_id}",
    response_model=UserOperationResponse,
)
def remove_user_favorite(
    movie_id: MoviePathIdentifier,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Remove a movie from the personal favorites collection."""

    service.remove_favorite(
        token=token,
        movie_id=movie_id,
    )

    return {
        "success": True,
        "message": "Movie removed from favorites.",
    }


# ============================================================
# 08. PERSONAL WATCHLIST
# ============================================================

@router.get(
    "/me/watchlist",
    response_model=UserMovieListResponse,
)
def get_user_watchlist(
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Return the authenticated user's watchlist."""

    items = [
        movie.to_dict()
        for movie in service.get_watchlist(token)
    ]

    return {
        "items": items,
        "count": len(items),
    }


@router.put(
    "/me/watchlist/{movie_id}",
    response_model=UserMovieEntryResponse,
)
def add_user_watchlist_movie(
    movie_id: MoviePathIdentifier,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Add a movie to the personal watchlist."""

    return service.add_watchlist_movie(
        token=token,
        movie_id=movie_id,
    ).to_dict()


@router.delete(
    "/me/watchlist/{movie_id}",
    response_model=UserOperationResponse,
)
def remove_user_watchlist_movie(
    movie_id: MoviePathIdentifier,
    token: SessionTokenDependency,
    service: UserServiceDependency,
):
    """Remove a movie from the personal watchlist."""

    service.remove_watchlist_movie(
        token=token,
        movie_id=movie_id,
    )

    return {
        "success": True,
        "message": "Movie removed from watchlist.",
    }


# ============================================================
# 09. PERSONALIZED RECOMMENDATIONS
# ============================================================

@router.get(
    "/me/recommendations",
    response_model=PersonalizedRecommendationResponse,
)
def get_personalized_recommendations(
    token: SessionTokenDependency,
    service: PersonalizationServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
    min_votes: Annotated[
        int,
        Query(ge=0, le=2**63 - 1),
    ] = 10,
    min_support: Annotated[
        int,
        Query(ge=1, le=2**63 - 1),
    ] = 2,
):
    """Generate personalized movie recommendations."""

    return service.recommend(
        token=token,
        limit=limit,
        offset=offset,
        min_votes=min_votes,
        min_support=min_support,
    )
