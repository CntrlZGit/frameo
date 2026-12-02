
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Read-only repository for the Frameo movie catalog."""

from contextlib import closing
from pathlib import Path

from frameo.storage.database import get_connection


# ============================================================
# 01. BASE SQL QUERIES
# ============================================================

MOVIE_QUERY = """
    SELECT
        m.movie_id,
        m.title,
        m.original_title,
        m.release_year,
        l.imdb_id,
        l.tmdb_id,
        ROUND(AVG(r.rating), 2) AS average_rating,
        COUNT(r.rating) AS rating_count,
        (
            SELECT GROUP_CONCAT(name, '|')
            FROM (
                SELECT g.name
                FROM movie_genres AS mg
                JOIN genres AS g
                    ON mg.genre_id = g.genre_id
                WHERE mg.movie_id = m.movie_id
                ORDER BY g.name
            )
        ) AS genres
    FROM movies AS m
    LEFT JOIN links AS l
        ON m.movie_id = l.movie_id
    LEFT JOIN ratings AS r
        ON m.movie_id = r.movie_id
"""


MOVIE_GROUP_BY = """
    GROUP BY
        m.movie_id,
        m.title,
        m.original_title,
        m.release_year,
        l.imdb_id,
        l.tmdb_id
"""


SORT_OPTIONS = {
    "title": "m.title COLLATE NOCASE ASC, m.movie_id ASC",
    "newest": "m.release_year DESC, m.movie_id ASC",
    "oldest": (
        "m.release_year IS NULL ASC, "
        "m.release_year ASC, m.movie_id ASC"
    ),
    "rating": (
        "average_rating DESC, "
        "rating_count DESC, m.movie_id ASC"
    ),
    "popularity": (
        "rating_count DESC, "
        "average_rating DESC, m.movie_id ASC"
    ),
}


# ============================================================
# 02. RESULT FORMATTING
# ============================================================

def format_movie(row) -> dict:
    """Convert a SQLite movie row into a dictionary."""

    movie = dict(row)

    movie["genres"] = (
        movie["genres"].split("|")
        if movie["genres"]
        else []
    )

    return movie


# ============================================================
# 03. MOVIE REPOSITORY
# ============================================================

class MovieRepository:
    """Provide read-only access to the Frameo movie catalog."""

    def __init__(self, database_path: str | Path):
        """Initialize the repository with a database path."""

        self.database_path = Path(database_path)

        if not self.database_path.is_file():
            raise FileNotFoundError(
                f"Database not found: {self.database_path}"
            )

    def _connect(self):
        """Open a connection with query-only mode enabled."""

        connection = get_connection(self.database_path)

        try:
            connection.execute("PRAGMA query_only = ON")
        except Exception:
            connection.close()
            raise

        return connection

    @staticmethod
    def _validate_pagination(limit: int, offset: int):
        """Validate pagination parameters."""

        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError(
                "Limit must be an integer between 1 and 100."
            )

        if type(offset) is not int or offset < 0:
            raise ValueError(
                "Offset must be a nonnegative integer."
            )

    # ========================================================
    # 04. MOVIE SEARCH AND FILTERING
    # ========================================================

    def search_movies(
        self,
        title: str | None = None,
        genre: str | None = None,
        year_from: int | None = None,
        year_to: int | None = None,
        min_rating: float | None = None,
        min_votes: int = 0,
        sort_by: str = "title",
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict]:
        """Search movies using optional filters and pagination."""

        self._validate_pagination(limit, offset)

        if sort_by not in SORT_OPTIONS:
            raise ValueError(
                f"Invalid sorting option: {sort_by}"
            )

        if (
            year_from is not None
            and year_to is not None
            and year_from > year_to
        ):
            raise ValueError(
                "year_from cannot be greater than year_to."
            )

        if min_rating is not None and not 0.5 <= min_rating <= 5.0:
            raise ValueError(
                "Minimum rating must be between 0.5 and 5.0."
            )

        if type(min_votes) is not int or min_votes < 0:
            raise ValueError(
                "Minimum votes must be a nonnegative integer."
            )

        conditions = []
        having_conditions = []
        parameters = []
        having_parameters = []

               # Search by literal partial title and article variants
        if title and title.strip():
            normalized_title = title.strip()

            title_variants = [normalized_title]

            articles = ("the", "a", "an")

            # Convert natural titles into MovieLens title format.
            article, separator, remaining_title = (
                normalized_title.partition(" ")
            )

            if (
                separator
                and article.lower() in articles
                and remaining_title.strip()
            ):
                title_variants.append(
                    f"{remaining_title.strip()}, {article}"
                )

            # Convert inverted titles into natural title format.
            remaining_title, separator, article = (
                normalized_title.rpartition(",")
            )

            if (
                separator
                and article.strip().lower() in articles
                and remaining_title.strip()
            ):
                title_variants.append(
                    f"{article.strip()} {remaining_title.strip()}"
                )

            title_conditions = []

            for variant in title_variants:
                search_term = (
                    variant
                    .replace("\\", "\\\\")
                    .replace("%", "\\%")
                    .replace("_", "\\_")
                )

                title_conditions.append(
                    "m.title LIKE ? ESCAPE '\\'"
                )

                parameters.append(
                    f"%{search_term}%"
                )

            conditions.append(
                "(" + " OR ".join(title_conditions) + ")"
            )

        # Filter by genre without duplicating rating rows
        if genre and genre.strip():
            conditions.append("""
                EXISTS (
                    SELECT 1
                    FROM movie_genres AS mg
                    JOIN genres AS g
                        ON mg.genre_id = g.genre_id
                    WHERE mg.movie_id = m.movie_id
                        AND g.name = ? COLLATE NOCASE
                )
            """)

            parameters.append(genre.strip())

        # Filter by release year
        if year_from is not None:
            conditions.append(
                "m.release_year >= ?"
            )
            parameters.append(year_from)

        if year_to is not None:
            conditions.append(
                "m.release_year <= ?"
            )
            parameters.append(year_to)

        # Filter by average rating
        if min_rating is not None:
            having_conditions.append(
                "AVG(r.rating) >= ?"
            )
            having_parameters.append(min_rating)

        # Filter by number of ratings
        if min_votes > 0:
            having_conditions.append(
                "COUNT(r.rating) >= ?"
            )
            having_parameters.append(min_votes)

        query = MOVIE_QUERY

        if conditions:
            query += (
                " WHERE " + " AND ".join(conditions)
            )

        query += MOVIE_GROUP_BY

        if having_conditions:
            query += (
                " HAVING "
                + " AND ".join(having_conditions)
            )

        query += (
            f" ORDER BY {SORT_OPTIONS[sort_by]}"
        )

        query += " LIMIT ? OFFSET ?"

        parameters.extend(having_parameters)
        parameters.extend([limit, offset])

        with closing(self._connect()) as connection:
            rows = connection.execute(
                query,
                parameters
            ).fetchall()

        return [
            format_movie(row)
            for row in rows
        ]

    # ========================================================
    # 05. MOVIE DETAILS
    # ========================================================

    def get_movie_by_id(
        self,
        movie_id: int
    ) -> dict | None:
        """Retrieve detailed information about a single movie."""

        query = (
            MOVIE_QUERY
            + " WHERE m.movie_id = ? "
            + MOVIE_GROUP_BY
        )

        with closing(self._connect()) as connection:
            row = connection.execute(
                query,
                (movie_id,)
            ).fetchone()

            if row is None:
                return None

            movie = format_movie(row)

            tags = connection.execute(
                """
                SELECT
                    tag,
                    COUNT(*) AS frequency
                FROM tags
                WHERE movie_id = ?
                GROUP BY tag
                ORDER BY frequency DESC, tag ASC
                """,
                (movie_id,)
            ).fetchall()

            movie["tags"] = [
                dict(tag)
                for tag in tags
            ]

        return movie

    # ========================================================
    # 06. TOP-RATED MOVIES
    # ========================================================

    def get_top_rated_movies(
        self,
        limit: int = 20,
        min_votes: int = 50,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Retrieve highly rated movies with sufficient votes."""

        return self.search_movies(
            genre=genre,
            min_votes=min_votes,
            sort_by="rating",
            limit=limit,
            offset=offset,
        )

    # ========================================================
    # 07. POPULAR MOVIES
    # ========================================================

    def get_popular_movies(
        self,
        limit: int = 20,
        genre: str | None = None,
        offset: int = 0,
    ) -> list[dict]:
        """Retrieve movies ranked by number of ratings."""

        return self.search_movies(
            genre=genre,
            sort_by="popularity",
            limit=limit,
            offset=offset,
        )

    # ========================================================
    # 08. GENRE CATALOG
    # ========================================================

    def get_genres(self) -> list[dict]:
        """Retrieve all genres and their movie counts."""

        query = """
            SELECT
                g.genre_id,
                g.name,
                COUNT(mg.movie_id) AS movie_count
            FROM genres AS g
            LEFT JOIN movie_genres AS mg
                ON g.genre_id = mg.genre_id
            GROUP BY g.genre_id, g.name
            ORDER BY g.name ASC
        """

        with closing(self._connect()) as connection:
            rows = connection.execute(
                query
            ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    # ========================================================
    # 09. CATALOG STATISTICS
    # ========================================================

    def get_catalog_stats(self) -> dict:
        """Retrieve general statistics about the movie catalog."""

        query = """
            SELECT
                (SELECT COUNT(*) FROM movies)
                    AS total_movies,

                (SELECT COUNT(*) FROM users)
                    AS total_users,

                (SELECT COUNT(*) FROM genres)
                    AS total_genres,

                (SELECT COUNT(*) FROM ratings)
                    AS total_ratings,

                (SELECT COUNT(*) FROM tags)
                    AS total_tags,

                (SELECT ROUND(AVG(rating), 2) FROM ratings)
                    AS average_rating,

                (SELECT MIN(release_year) FROM movies)
                    AS oldest_release_year,

                (SELECT MAX(release_year) FROM movies)
                    AS newest_release_year,

                (
                    SELECT COUNT(*)
                    FROM movies
                    WHERE release_year IS NULL
                ) AS movies_without_release_year,

                (
                    SELECT COUNT(*)
                    FROM links
                    WHERE tmdb_id IS NULL
                ) AS links_without_tmdb_id
        """

        with closing(self._connect()) as connection:
            row = connection.execute(
                query
            ).fetchone()

        return dict(row)

    # ========================================================
    # 10. MOVIE RATING DISTRIBUTION
    # ========================================================

    def get_rating_distribution(
        self,
        movie_id: int
    ) -> list[dict]:
        """Retrieve the rating frequency distribution of a movie."""

        query = """
            SELECT
                rating,
                COUNT(*) AS frequency
            FROM ratings
            WHERE movie_id = ?
            GROUP BY rating
            ORDER BY rating ASC
        """

        with closing(self._connect()) as connection:
            rows = connection.execute(
                query,
                (movie_id,)
            ).fetchall()

        frequencies = {
            row["rating"]: row["frequency"]
            for row in rows
        }

        return [
            {
                "rating": value / 2,
                "frequency": frequencies.get(value / 2, 0)
            }
            for value in range(1, 11)
        ]
