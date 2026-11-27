
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Reproducible data splitting for recommendation model evaluation."""

import math
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd

from frameo.storage.database import get_connection
from frameo.storage.loader import load_database


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_TEST_SIZE = 0.20
DEFAULT_RANDOM_STATE = 42
DEFAULT_MIN_TRAIN_RATINGS = 3

REQUIRED_RATING_COLUMNS = {
    "user_id",
    "movie_id",
    "rating",
    "rated_at",
}

REQUIRED_DATASETS = {
    "movies",
    "ratings",
    "tags",
    "links",
}


# ============================================================
# 02. CONFIGURATION VALIDATION
# ============================================================

def validate_split_parameters(
    test_size: float,
    random_state: int,
    min_train_ratings: int,
) -> None:
    """Validate data splitting configuration."""

    if (
        isinstance(test_size, bool)
        or not isinstance(test_size, (int, float))
        or not math.isfinite(test_size)
        or not 0 < test_size < 1
    ):
        raise ValueError(
            "Test size must be strictly between 0 and 1."
        )

    if (
        type(random_state) is not int
        or random_state < 0
    ):
        raise ValueError(
            "Random state must be a nonnegative integer."
        )

    if (
        type(min_train_ratings) is not int
        or min_train_ratings <= 0
    ):
        raise ValueError(
            "Minimum training ratings must be "
            "a positive integer."
        )


# ============================================================
# 03. RATING VALIDATION
# ============================================================

def validate_ratings_dataframe(
    ratings: pd.DataFrame,
) -> None:
    """Validate rating records before splitting."""

    if not isinstance(ratings, pd.DataFrame):
        raise ValueError(
            "Ratings must be provided as a pandas DataFrame."
        )

    missing_columns = (
        REQUIRED_RATING_COLUMNS
        - set(ratings.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing rating columns: "
            f"{sorted(missing_columns)}"
        )

    if ratings.empty:
        raise ValueError(
            "Ratings cannot be empty."
        )

    required = sorted(
        REQUIRED_RATING_COLUMNS
    )

    if ratings[required].isna().any().any():
        raise ValueError(
            "Required rating fields cannot contain "
            "missing values."
        )

    if ratings.duplicated(
        subset=["user_id", "movie_id"]
    ).any():
        raise ValueError(
            "Duplicate user-movie ratings detected."
        )

    for column in ["user_id", "movie_id"]:

        if not pd.api.types.is_integer_dtype(
            ratings[column]
        ):
            raise ValueError(
                f"{column} must contain integer values."
            )

        if (ratings[column] <= 0).any():
            raise ValueError(
                f"{column} must contain positive values."
            )

    if (
        not pd.api.types.is_numeric_dtype(
            ratings["rating"]
        )
        or pd.api.types.is_bool_dtype(
            ratings["rating"]
        )
    ):
        raise ValueError(
            "Ratings must contain numeric values."
        )

    values = ratings["rating"].to_numpy(
        dtype=np.float64
    )

    if not np.isfinite(values).all():
        raise ValueError(
            "Ratings must contain finite values."
        )

    if np.any(
        (values < 0.5) | (values > 5.0)
    ):
        raise ValueError(
            "Ratings must be between 0.5 and 5.0."
        )

    if not np.all(
        values * 2 == np.round(values * 2)
    ):
        raise ValueError(
            "Ratings must use increments of 0.5."
        )


# ============================================================
# 04. USER-LEVEL TRAIN-TEST SPLIT
# ============================================================

def split_ratings(
    ratings: pd.DataFrame,
    test_size: float = DEFAULT_TEST_SIZE,
    random_state: int = DEFAULT_RANDOM_STATE,
    min_train_ratings: int = (
        DEFAULT_MIN_TRAIN_RATINGS
    ),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split historical ratings independently for each user."""

    validate_split_parameters(
        test_size,
        random_state,
        min_train_ratings,
    )

    validate_ratings_dataframe(ratings)

    # Canonical ordering ensures reproducibility even when
    # the input DataFrame is supplied in a different order.
    ordered = ratings.sort_values(
        by=["user_id", "movie_id"]
    ).reset_index(drop=True)

    rng = np.random.default_rng(
        random_state
    )

    train_positions = []
    test_positions = []

    for _, group in ordered.groupby(
        "user_id",
        sort=True,
    ):

        positions = group.index.to_numpy()

        total_ratings = len(positions)

        # Keep users with insufficient history in training.
        if total_ratings <= min_train_ratings:

            train_positions.extend(
                positions.tolist()
            )

            continue

        shuffled = rng.permutation(
            positions
        )

        requested_test_count = max(
            1,
            int(
                total_ratings * test_size
            ),
        )

        maximum_test_count = (
            total_ratings - min_train_ratings
        )

        test_count = min(
            requested_test_count,
            maximum_test_count,
        )

        test_positions.extend(
            shuffled[:test_count].tolist()
        )

        train_positions.extend(
            shuffled[test_count:].tolist()
        )

    train = ordered.iloc[
        sorted(train_positions)
    ].copy().reset_index(drop=True)

    test = ordered.iloc[
        sorted(test_positions)
    ].copy().reset_index(drop=True)

    validate_split(
        original=ordered,
        train=train,
        test=test,
        min_train_ratings=min_train_ratings,
    )

    return train, test


# ============================================================
# 05. SPLIT INTEGRITY VALIDATION
# ============================================================

def validate_split(
    original: pd.DataFrame,
    train: pd.DataFrame,
    test: pd.DataFrame,
    min_train_ratings: int = (
        DEFAULT_MIN_TRAIN_RATINGS
    ),
) -> None:
    """Verify completeness and isolation of data partitions."""

    if (
        type(min_train_ratings) is not int
        or min_train_ratings <= 0
    ):
        raise ValueError(
            "Minimum training ratings must be "
            "a positive integer."
        )

    validate_ratings_dataframe(original)
    validate_ratings_dataframe(train)

    if not isinstance(test, pd.DataFrame):
        raise ValueError(
            "Test ratings must be a pandas DataFrame."
        )

    if (
        list(train.columns) != list(original.columns)
        or list(test.columns) != list(original.columns)
    ):
        raise ValueError(
            "Data partitions must preserve "
            "the original schema."
        )

    if not test.empty:
        validate_ratings_dataframe(test)

    if len(train) + len(test) != len(original):
        raise ValueError(
            "Training and test record counts do not "
            "match the original dataset."
        )

    train_pairs = set(
        zip(
            train["user_id"],
            train["movie_id"],
        )
    )

    test_pairs = set(
        zip(
            test["user_id"],
            test["movie_id"],
        )
    )

    original_pairs = set(
        zip(
            original["user_id"],
            original["movie_id"],
        )
    )

    # Detect shared user-movie ratings across partitions.
    if not train_pairs.isdisjoint(test_pairs):
        raise ValueError(
            "Data leakage detected: training and test "
            "ratings overlap."
        )

    # Verify that no records have been lost or added.
    if train_pairs | test_pairs != original_pairs:
        raise ValueError(
            "The split does not preserve all original ratings."
        )

    # Verify that partitioning did not alter rating records.
    reconstructed = pd.concat(
        [train, test],
        ignore_index=True,
    ).sort_values(
        ["user_id", "movie_id"]
    ).reset_index(drop=True)

    expected = original.sort_values(
        ["user_id", "movie_id"]
    ).reset_index(drop=True)

    if not reconstructed.equals(expected):
        raise ValueError(
            "The split modifies original rating records."
        )

    train_users = set(
        train["user_id"]
    )

    test_users = set(
        test["user_id"]
    )

    if not test_users.issubset(train_users):
        raise ValueError(
            "Test users must also exist in training data."
        )

    train_counts = train.groupby(
        "user_id"
    ).size()

    for user_id in test_users:

        if train_counts[user_id] < min_train_ratings:
            raise ValueError(
                f"User {user_id} has insufficient "
                "training ratings."
            )


# ============================================================
# 06. SPLIT STATISTICS
# ============================================================

def get_split_stats(
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> dict:
    """Return statistics for the training and test partitions."""

    train_count = len(train)
    test_count = len(test)

    total_ratings = (
        train_count + test_count
    )

    train_users = set(
        train["user_id"]
    )

    test_users = set(
        test["user_id"]
    )

    train_movies = set(
        train["movie_id"]
    )

    test_movies = set(
        test["movie_id"]
    )

    train_pairs = set(
        zip(
            train["user_id"],
            train["movie_id"],
        )
    )

    test_pairs = set(
        zip(
            test["user_id"],
            test["movie_id"],
        )
    )

    train_user_counts = train.groupby(
        "user_id"
    ).size()

    return {
        "total_ratings": total_ratings,

        "train_ratings": train_count,

        "test_ratings": test_count,

        "train_percent": round(
            train_count / total_ratings * 100,
            4,
        ) if total_ratings else 0.0,

        "test_percent": round(
            test_count / total_ratings * 100,
            4,
        ) if total_ratings else 0.0,

        "train_users": len(train_users),

        "test_users": len(test_users),

        "train_movies": len(train_movies),

        "test_movies": len(test_movies),

        "test_only_users": len(
            test_users - train_users
        ),

        "test_only_movies": len(
            test_movies - train_movies
        ),

        "overlapping_ratings": len(
            train_pairs & test_pairs
        ),

        "min_train_ratings_per_user": (
            int(train_user_counts.min())
            if not train_user_counts.empty
            else 0
        ),

        "train_average_rating": (
            round(float(train["rating"].mean()), 4)
            if train_count
            else None
        ),

        "test_average_rating": (
            round(float(test["rating"].mean()), 4)
            if test_count
            else None
        ),
    }


# ============================================================
# 07. EVALUATION DATASET PREPARATION
# ============================================================

def prepare_evaluation_datasets(
    datasets: dict[str, pd.DataFrame],
    test_size: float = DEFAULT_TEST_SIZE,
    random_state: int = DEFAULT_RANDOM_STATE,
    min_train_ratings: int = (
        DEFAULT_MIN_TRAIN_RATINGS
    ),
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Create isolated training datasets and held-out ratings."""

    if not isinstance(datasets, dict):
        raise ValueError(
            "Datasets must be provided as a dictionary."
        )

    missing = REQUIRED_DATASETS - set(datasets)

    if missing:
        raise ValueError(
            f"Missing required datasets: {sorted(missing)}"
        )

    for name in REQUIRED_DATASETS:

        if not isinstance(
            datasets[name],
            pd.DataFrame,
        ):
            raise ValueError(
                f"Dataset '{name}' must be a DataFrame."
            )

    train_ratings, test_ratings = split_ratings(
        ratings=datasets["ratings"],
        test_size=test_size,
        random_state=random_state,
        min_train_ratings=min_train_ratings,
    )

    # Movie metadata and external identifiers are catalog data.
    training_datasets = {
        "movies": datasets["movies"].copy(deep=True),

        "ratings": train_ratings.copy(deep=True),

        "links": datasets["links"].copy(deep=True),
    }

    # User-generated tags may reveal held-out interactions.
    # Exclude all tags for a conservative evaluation protocol.
    training_datasets["tags"] = (
        datasets["tags"].iloc[0:0].copy(deep=True)
    )

    return (
        training_datasets,
        test_ratings.copy(deep=True),
    )


# ============================================================
# 08. ISOLATED TRAINING DATABASE
# ============================================================

def create_training_database(
    datasets: dict[str, pd.DataFrame],
    database_path: str | Path,
    test_size: float = DEFAULT_TEST_SIZE,
    random_state: int = DEFAULT_RANDOM_STATE,
    min_train_ratings: int = (
        DEFAULT_MIN_TRAIN_RATINGS
    ),
) -> tuple[Path, pd.DataFrame, dict]:
    """Create a separate SQLite database for model evaluation."""

    path = Path(database_path)

    if path.exists():
        raise FileExistsError(
            f"Training database already exists: {path}"
        )

    training_datasets, test_ratings = (
        prepare_evaluation_datasets(
            datasets=datasets,
            test_size=test_size,
            random_state=random_state,
            min_train_ratings=min_train_ratings,
        )
    )

    stats = get_split_stats(
        training_datasets["ratings"],
        test_ratings,
    )

    if test_ratings.empty:
        raise ValueError(
            "No test ratings are available for evaluation."
        )

    # The storage loader requires a nonempty tags dataset.
    # Retain valid original tags only during database loading,
    # then remove them before any recommendation model is fitted.
    temporary_datasets = {
        **training_datasets,
        "tags": datasets["tags"].copy(deep=True),
    }

    load_database(
        temporary_datasets,
        path,
    )

    with closing(get_connection(path)) as connection:

        with connection:

            # Remove all user-generated content signals.
            connection.execute(
                "DELETE FROM tags"
            )

            # Remove users introduced exclusively by tag records.
            connection.execute(
                """
                DELETE FROM users
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM ratings
                    WHERE ratings.user_id = users.user_id
                )
                """
            )

            stored_ratings = connection.execute(
                "SELECT COUNT(*) FROM ratings"
            ).fetchone()[0]

            stored_tags = connection.execute(
                "SELECT COUNT(*) FROM tags"
            ).fetchone()[0]

            if stored_ratings != stats["train_ratings"]:
                raise RuntimeError(
                    "Training database rating count mismatch."
                )

            if stored_tags != 0:
                raise RuntimeError(
                    "Unexpected tags in training database."
                )

            violations = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise RuntimeError(
                    "Training database contains "
                    "foreign key violations."
                )

    stats["excluded_tags"] = len(
        datasets["tags"]
    )

    stats["training_tags"] = 0

    return path, test_ratings, stats
