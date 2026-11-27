# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Standardized data models for TMDB movie metadata."""

from dataclasses import asdict, dataclass, field


# ============================================================
# 01. GENRE SCHEMA
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBGenre:
    """Represent a movie genre."""

    genre_id: int
    name: str


# ============================================================
# 02. CAST SCHEMA
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBCastMember:
    """Represent an actor and their movie character."""

    person_id: int
    name: str

    character: str = ""
    profile_path: str | None = None
    order: int = 0


# ============================================================
# 03. CREW SCHEMA
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBCrewMember:
    """Represent a member of the production crew."""

    person_id: int
    name: str

    job: str = ""
    department: str = ""
    profile_path: str | None = None


# ============================================================
# 04. VIDEO SCHEMA
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBVideo:
    """Represent a trailer or other movie video."""

    video_id: str
    key: str
    name: str
    site: str
    video_type: str

    official: bool = False
    language: str | None = None
    published_at: str | None = None

    @property
    def youtube_url(self) -> str | None:
        """Return a YouTube URL for supported videos."""

        if self.site.casefold() != "youtube":
            return None

        if not self.key or not all(
            character.isascii()
            and (
                character.isalnum()
                or character in "-_"
            )
            for character in self.key
        ):
            return None

        return f"https://www.youtube.com/watch?v={self.key}"


# ============================================================
# 05. PRODUCTION COMPANY SCHEMA
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBProductionCompany:
    """Represent a movie production company."""

    company_id: int
    name: str

    origin_country: str | None = None
    logo_path: str | None = None


# ============================================================
# 06. MOVIE METADATA SCHEMA
# ============================================================

@dataclass(frozen=True, slots=True)
class TMDBMovieMetadata:
    """Represent standardized cinematic movie metadata."""

    tmdb_id: int
    title: str

    original_title: str = ""
    overview: str = ""
    tagline: str = ""

    imdb_id: str | None = None
    release_date: str | None = None
    runtime: int | None = None

    original_language: str | None = None
    status: str | None = None

    poster_path: str | None = None
    backdrop_path: str | None = None

    vote_average: float | None = None
    vote_count: int = 0
    popularity: float | None = None

    budget: int | None = None
    revenue: int | None = None

    adult: bool = False
    language: str = "en-US"

    genres: tuple[TMDBGenre, ...] = field(
        default_factory=tuple
    )

    cast: tuple[TMDBCastMember, ...] = field(
        default_factory=tuple
    )

    crew: tuple[TMDBCrewMember, ...] = field(
        default_factory=tuple
    )

    videos: tuple[TMDBVideo, ...] = field(
        default_factory=tuple
    )

    production_companies: tuple[
        TMDBProductionCompany, ...
    ] = field(
        default_factory=tuple
    )

    # ========================================================
    # 07. DERIVED MOVIE PROPERTIES
    # ========================================================

    @property
    def release_year(self) -> int | None:
        """Extract the release year from the release date."""

        if not self.release_date:
            return None

        year = self.release_date[:4]

        if len(year) != 4 or not year.isascii():
            return None

        if not year.isdigit():
            return None

        value = int(year)

        return value if value > 0 else None

    @property
    def genre_names(self) -> tuple[str, ...]:
        """Return the names of all movie genres."""

        return tuple(
            genre.name
            for genre in self.genres
        )

    @property
    def directors(self) -> tuple[TMDBCrewMember, ...]:
        """Return crew members credited as directors."""

        return tuple(
            member
            for member in self.crew
            if member.job.casefold() == "director"
        )

    @property
    def director_names(self) -> tuple[str, ...]:
        """Return unique movie director names."""

        return tuple(
            dict.fromkeys(
                director.name
                for director in self.directors
            )
        )

    @property
    def has_poster(self) -> bool:
        """Return whether a poster path is available."""

        return bool(self.poster_path)

    @property
    def has_backdrop(self) -> bool:
        """Return whether a backdrop path is available."""

        return bool(self.backdrop_path)

    @property
    def trailers(self) -> tuple[TMDBVideo, ...]:
        """Return movie videos classified as trailers."""

        return tuple(
            video
            for video in self.videos
            if video.video_type.casefold() == "trailer"
        )

    @property
    def preferred_trailer(self) -> TMDBVideo | None:
        """Select an available YouTube trailer."""

        candidates = [
            video
            for video in self.trailers
            if video.youtube_url is not None
        ]

        if not candidates:
            return None

        # Prefer official trailers and preserve source order.
        return next(
            (
                video
                for video in candidates
                if video.official
            ),
            candidates[0],
        )

    @property
    def trailer_url(self) -> str | None:
        """Return the preferred trailer URL."""

        trailer = self.preferred_trailer

        if trailer is None:
            return None

        return trailer.youtube_url

    # ========================================================
    # 08. SERIALIZATION
    # ========================================================

    def to_dict(self) -> dict:
        """Convert movie metadata into a dictionary."""

        return asdict(self)