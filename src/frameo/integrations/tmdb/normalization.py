
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Validate and normalize raw TMDB movie metadata."""

import math
import re
from datetime import date, datetime

from frameo.integrations.tmdb.exceptions import (
    TMDBResponseError,
)

from frameo.integrations.tmdb.schemas import (
    TMDBGenre,
    TMDBCastMember,
    TMDBCrewMember,
    TMDBVideo,
    TMDBProductionCompany,
    TMDBMovieMetadata,
)


# ============================================================
# 01. VALIDATION PATTERNS
# ============================================================

IMDB_ID_PATTERN = re.compile(r"tt[0-9]{7,}")

IMAGE_PATH_PATTERN = re.compile(
    r"/[a-zA-Z0-9_-]+\.(?:jpg|jpeg|png|webp|svg)",
    re.IGNORECASE,
)

DATE_PATTERN = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
)


# ============================================================
# 02. TEXT NORMALIZATION
# ============================================================

def normalize_text(
    value: object,
    default: str = "",
) -> str:
    """Return a stripped string or a default value."""

    if not isinstance(value, str):
        return default

    value = value.strip()

    return value if value else default


def normalize_optional_text(
    value: object,
) -> str | None:
    """Return a nonempty string or None."""

    return normalize_text(value) or None


# ============================================================
# 03. NUMERIC NORMALIZATION
# ============================================================

def normalize_integer(
    value: object,
    minimum: int | None = None,
    maximum: int | None = None,
    default: int | None = None,
) -> int | None:
    """Normalize an integer within optional boundaries."""

    if type(value) is not int:
        return default

    if minimum is not None and value < minimum:
        return default

    if maximum is not None and value > maximum:
        return default

    return value


def normalize_float(
    value: object,
    minimum: float | None = None,
    maximum: float | None = None,
    default: float | None = None,
) -> float | None:
    """Normalize a finite numeric value."""

    if type(value) not in (int, float):
        return default

    try:
        result = float(value)

    except (ValueError, OverflowError):
        return default

    if not math.isfinite(result):
        return default

    if minimum is not None and result < minimum:
        return default

    if maximum is not None and result > maximum:
        return default

    return result


def normalize_boolean(
    value: object,
    default: bool = False,
) -> bool:
    """Accept only explicit boolean values."""

    if type(value) is bool:
        return value

    return default


# ============================================================
# 04. DATE NORMALIZATION
# ============================================================

def normalize_date(
    value: object,
) -> str | None:
    """Validate and normalize an ISO calendar date."""

    value = normalize_optional_text(value)

    if value is None:
        return None

    if DATE_PATTERN.fullmatch(value) is None:
        return None

    try:
        return date.fromisoformat(value).isoformat()

    except ValueError:
        return None


def normalize_datetime(
    value: object,
) -> str | None:
    """Validate an ISO datetime with timezone information."""

    value = normalize_optional_text(value)

    if value is None:
        return None

    try:
        parsed = datetime.fromisoformat(value)

    except ValueError:
        return None

    if parsed.tzinfo is None:
        return None

    return parsed.isoformat()


# ============================================================
# 05. EXTERNAL IDENTIFIERS AND IMAGE PATHS
# ============================================================

def normalize_imdb_id(
    value: object,
) -> str | None:
    """Validate an IMDb identifier."""

    value = normalize_optional_text(value)

    if value is None:
        return None

    if IMDB_ID_PATTERN.fullmatch(value) is None:
        return None

    return value


def normalize_image_path(
    value: object,
) -> str | None:
    """Validate a relative TMDB image path."""

    value = normalize_optional_text(value)

    if value is None:
        return None

    if IMAGE_PATH_PATTERN.fullmatch(value) is None:
        return None

    return value


# ============================================================
# 06. COLLECTION NORMALIZATION
# ============================================================

def normalize_object_list(
    value: object,
) -> list[dict]:
    """Extract dictionary objects from a JSON array."""

    if not isinstance(value, list):
        return []

    return [
        item
        for item in value
        if isinstance(item, dict)
    ]


# ============================================================
# 07. GENRE NORMALIZATION
# ============================================================

def normalize_genres(
    value: object,
) -> tuple[TMDBGenre, ...]:
    """Normalize movie genres and remove duplicate IDs."""

    genres = []
    seen_ids = set()

    for item in normalize_object_list(value):

        genre_id = normalize_integer(
            item.get("id"),
            minimum=1,
        )

        name = normalize_text(
            item.get("name")
        )

        if genre_id is None or not name:
            continue

        if genre_id in seen_ids:
            continue

        genres.append(
            TMDBGenre(
                genre_id=genre_id,
                name=name,
            )
        )

        seen_ids.add(genre_id)

    return tuple(genres)


# ============================================================
# 08. CAST NORMALIZATION
# ============================================================

def normalize_cast(
    value: object,
) -> tuple[TMDBCastMember, ...]:
    """Normalize cast members in billing order."""

    cast = []
    seen_credits = set()

    for index, item in enumerate(
        normalize_object_list(value)
    ):

        person_id = normalize_integer(
            item.get("id"),
            minimum=1,
        )

        name = normalize_text(
            item.get("name")
        )

        if person_id is None or not name:
            continue

        character = normalize_text(
            item.get("character")
        )

        credit_key = (
            person_id,
            character,
        )

        if credit_key in seen_credits:
            continue

        cast.append(
            TMDBCastMember(
                person_id=person_id,
                name=name,
                character=character,
                profile_path=normalize_image_path(
                    item.get("profile_path")
                ),
                order=normalize_integer(
                    item.get("order"),
                    minimum=0,
                    default=index,
                ),
            )
        )

        seen_credits.add(credit_key)

    cast.sort(
        key=lambda member: member.order
    )

    return tuple(cast)


# ============================================================
# 09. CREW NORMALIZATION
# ============================================================

def normalize_crew(
    value: object,
) -> tuple[TMDBCrewMember, ...]:
    """Normalize production crew credits."""

    crew = []
    seen_credits = set()

    for item in normalize_object_list(value):

        person_id = normalize_integer(
            item.get("id"),
            minimum=1,
        )

        name = normalize_text(
            item.get("name")
        )

        if person_id is None or not name:
            continue

        job = normalize_text(
            item.get("job")
        )

        department = normalize_text(
            item.get("department")
        )

        credit_key = (
            person_id,
            job.casefold(),
            department.casefold(),
        )

        if credit_key in seen_credits:
            continue

        crew.append(
            TMDBCrewMember(
                person_id=person_id,
                name=name,
                job=job,
                department=department,
                profile_path=normalize_image_path(
                    item.get("profile_path")
                ),
            )
        )

        seen_credits.add(credit_key)

    return tuple(crew)


# ============================================================
# 10. VIDEO NORMALIZATION
# ============================================================

def normalize_videos(
    value: object,
) -> tuple[TMDBVideo, ...]:
    """Normalize movie videos and remove duplicate IDs."""

    videos = []
    seen_ids = set()

    for item in normalize_object_list(value):

        video_id = normalize_text(
            item.get("id")
        )

        key = normalize_text(
            item.get("key")
        )

        name = normalize_text(
            item.get("name")
        )

        site = normalize_text(
            item.get("site")
        )

        video_type = normalize_text(
            item.get("type")
        )

        if not all(
            (
                video_id,
                key,
                name,
                site,
                video_type,
            )
        ):
            continue

        if video_id in seen_ids:
            continue

        videos.append(
            TMDBVideo(
                video_id=video_id,
                key=key,
                name=name,
                site=site,
                video_type=video_type,
                official=normalize_boolean(
                    item.get("official")
                ),
                language=normalize_optional_text(
                    item.get("iso_639_1")
                ),
                published_at=normalize_datetime(
                    item.get("published_at")
                ),
            )
        )

        seen_ids.add(video_id)

    return tuple(videos)


# ============================================================
# 11. PRODUCTION COMPANY NORMALIZATION
# ============================================================

def normalize_production_companies(
    value: object,
) -> tuple[TMDBProductionCompany, ...]:
    """Normalize production companies."""

    companies = []
    seen_ids = set()

    for item in normalize_object_list(value):

        company_id = normalize_integer(
            item.get("id"),
            minimum=1,
        )

        name = normalize_text(
            item.get("name")
        )

        if company_id is None or not name:
            continue

        if company_id in seen_ids:
            continue

        companies.append(
            TMDBProductionCompany(
                company_id=company_id,
                name=name,
                origin_country=normalize_optional_text(
                    item.get("origin_country")
                ),
                logo_path=normalize_image_path(
                    item.get("logo_path")
                ),
            )
        )

        seen_ids.add(company_id)

    return tuple(companies)


# ============================================================
# 12. COMPLETE MOVIE METADATA NORMALIZATION
# ============================================================

def normalize_movie_metadata(
    data: dict,
    language: str = "en-US",
    expected_tmdb_id: int | None = None,
) -> TMDBMovieMetadata:
    """Transform a raw TMDB response into movie metadata."""

    # Validate normalization parameters.
    if not isinstance(language, str) or not language.strip():
        raise ValueError(
            "Language must be a nonempty string."
        )

    language = language.strip()

    if expected_tmdb_id is not None:
        if normalize_integer(
            expected_tmdb_id,
            minimum=1,
        ) is None:
            raise ValueError(
                "Expected TMDB ID must be a positive integer."
            )

    # Validate the root response.
    if not isinstance(data, dict):
        raise TMDBResponseError(
            "Movie metadata must contain a JSON object."
        )

    if data.get("success") is False:
        raise TMDBResponseError(
            "TMDB reported an unsuccessful operation."
        )

    tmdb_id = normalize_integer(
        data.get("id"),
        minimum=1,
    )

    if tmdb_id is None:
        raise TMDBResponseError(
            "Movie metadata contains an invalid TMDB ID."
        )

    if (
        expected_tmdb_id is not None
        and tmdb_id != expected_tmdb_id
    ):
        raise TMDBResponseError(
            "Movie metadata does not match the requested TMDB ID."
        )

    # Validate the movie title.
    original_title = normalize_text(
        data.get("original_title")
    )

    title = normalize_text(
        data.get("title"),
        default=original_title,
    )

    if not title:
        raise TMDBResponseError(
            "Movie metadata does not contain a valid title."
        )

    # Extract nested response objects.
    credits = data.get("credits")

    if not isinstance(credits, dict):
        credits = {}

    videos = data.get("videos")

    if not isinstance(videos, dict):
        videos = {}

    # Build the standardized metadata object.
    return TMDBMovieMetadata(
        tmdb_id=tmdb_id,
        title=title,
        original_title=original_title,
        overview=normalize_text(
            data.get("overview")
        ),
        tagline=normalize_text(
            data.get("tagline")
        ),
        imdb_id=normalize_imdb_id(
            data.get("imdb_id")
        ),
        release_date=normalize_date(
            data.get("release_date")
        ),
        runtime=normalize_integer(
            data.get("runtime"),
            minimum=1,
        ),
        original_language=normalize_optional_text(
            data.get("original_language")
        ),
        status=normalize_optional_text(
            data.get("status")
        ),
        poster_path=normalize_image_path(
            data.get("poster_path")
        ),
        backdrop_path=normalize_image_path(
            data.get("backdrop_path")
        ),
        vote_average=normalize_float(
            data.get("vote_average"),
            minimum=0.0,
            maximum=10.0,
        ),
        vote_count=normalize_integer(
            data.get("vote_count"),
            minimum=0,
            default=0,
        ),
        popularity=normalize_float(
            data.get("popularity"),
            minimum=0.0,
        ),
        budget=normalize_integer(
            data.get("budget"),
            minimum=1,
        ),
        revenue=normalize_integer(
            data.get("revenue"),
            minimum=1,
        ),
        adult=normalize_boolean(
            data.get("adult")
        ),
        language=language,
        genres=normalize_genres(
            data.get("genres")
        ),
        cast=normalize_cast(
            credits.get("cast")
        ),
        crew=normalize_crew(
            credits.get("crew")
        ),
        videos=normalize_videos(
            videos.get("results")
        ),
        production_companies=normalize_production_companies(
            data.get("production_companies")
        ),
    )
