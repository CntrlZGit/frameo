
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Data quality validation for the MovieLens pipeline."""

import pandas as pd


REQUIRED_COLUMNS = {
    "movies": {
        "movie_id", "title", "original_title",
        "release_year", "genres"
    },
    "ratings": {
        "user_id", "movie_id", "rating", "rated_at"
    },
    "tags": {
        "user_id", "movie_id", "tag",
        "original_tag", "tagged_at"
    },
    "links": {
        "movie_id", "imdb_id", "tmdb_id"
    },
}


def validate_schema(
    datasets: dict[str, pd.DataFrame]
) -> None:
    """Validate the presence of required datasets and columns."""

    for name, required in REQUIRED_COLUMNS.items():

        # Check dataset availability
        if name not in datasets:
            raise ValueError(f"Missing dataset: {name}")

        df = datasets[name]

        # Check required columns
        missing_columns = required - set(df.columns)

        if missing_columns:
            raise ValueError(
                f"{name}: missing columns "
                f"{sorted(missing_columns)}"
            )

        # Check that the dataset contains records
        if df.empty:
            raise ValueError(f"{name}: dataset is empty")

def validate_record_counts(
    raw_data: dict[str, pd.DataFrame],
    processed_data: dict[str, pd.DataFrame]
) -> None:
    """Ensure that data transformations preserve all records."""

    for name in REQUIRED_COLUMNS:

        # Compare original and processed record counts
        raw_count = len(raw_data[name])
        processed_count = len(processed_data[name])

        if raw_count != processed_count:
            raise ValueError(
                f"{name}: record count mismatch. "
                f"Expected {raw_count}, got {processed_count}."
            )

def validate_required_values(
    datasets: dict[str, pd.DataFrame]
) -> None:
    """Ensure that required fields contain no missing values."""

    required_fields = {
        "movies": ["movie_id", "title", "original_title"],
        "ratings": ["user_id", "movie_id", "rating", "rated_at"],
        "tags": ["user_id", "movie_id", "tag", "original_tag", "tagged_at"],
        "links": ["movie_id", "imdb_id"],
    }

    for name, columns in required_fields.items():

        df = datasets[name]

        for column in columns:
            missing_count = int(df[column].isna().sum())

            if missing_count > 0:
                raise ValueError(
                    f"{name}.{column}: "
                    f"{missing_count} missing required values."
                )

def validate_primary_keys(
    datasets: dict[str, pd.DataFrame]
) -> None:
    """Ensure that primary keys are unique and non-null."""

    primary_keys = {
        "movies": ["movie_id"],
        "ratings": ["user_id", "movie_id"],
        "links": ["movie_id"],
    }

    for name, columns in primary_keys.items():

        df = datasets[name]

        # Check for missing primary key values
        missing_keys = int(
            df[columns].isna().any(axis=1).sum()
        )

        if missing_keys > 0:
            raise ValueError(
                f"{name}: {missing_keys} missing primary keys."
            )

        # Check for duplicate primary keys
        duplicate_keys = int(
            df.duplicated(subset=columns).sum()
        )

        if duplicate_keys > 0:
            raise ValueError(
                f"{name}: {duplicate_keys} duplicate primary keys."
            )

def validate_referential_integrity(
    datasets: dict[str, pd.DataFrame]
) -> None:
    """Ensure that all movie references exist in the catalog."""

    # Get valid movie identifiers
    valid_movie_ids = datasets["movies"]["movie_id"]

    # Validate related datasets
    for name in ("ratings", "tags", "links"):

        df = datasets[name]

        invalid_references = int(
            (~df["movie_id"].isin(valid_movie_ids)).sum()
        )

        if invalid_references > 0:
            raise ValueError(
                f"{name}: {invalid_references} "
                "invalid movie references."
            )

def validate_ratings(
    datasets: dict[str, pd.DataFrame]
) -> None:
    """Ensure that ratings follow the MovieLens rating scale."""

    # Define valid rating values
    valid_ratings = [value / 2 for value in range(1, 11)]

    # Get movie ratings
    ratings = datasets["ratings"]["rating"]

    # Identify invalid rating values
    invalid_count = int(
        (~ratings.isin(valid_ratings)).sum()
    )

    if invalid_count > 0:
        raise ValueError(
            f"ratings: {invalid_count} invalid rating values."
        )

def validate_external_ids(
    datasets: dict[str, pd.DataFrame]
) -> None:
    """Validate IMDb and TMDB external identifiers."""

    links = datasets["links"]

    # Validate IMDb identifier format
    invalid_imdb = int(
        (~links["imdb_id"].str.fullmatch(
            r"tt\d{7,}", na=False
        )).sum()
    )

    if invalid_imdb > 0:
        raise ValueError(
            f"links: {invalid_imdb} invalid IMDb identifiers."
        )

    # Validate available TMDB identifiers
    tmdb_ids = links["tmdb_id"].dropna()

    invalid_tmdb = int(
        ((tmdb_ids <= 0) | (tmdb_ids % 1 != 0)).sum()
    )

    if invalid_tmdb > 0:
        raise ValueError(
            f"links: {invalid_tmdb} invalid TMDB identifiers."
        )

def validate_all(
    raw_data: dict[str, pd.DataFrame],
    processed_data: dict[str, pd.DataFrame]
) -> None:
    """Execute all data quality validations."""

    validate_schema(processed_data)
    validate_record_counts(raw_data, processed_data)
    validate_required_values(processed_data)
    validate_primary_keys(processed_data)
    validate_referential_integrity(processed_data)
    validate_ratings(processed_data)
    validate_external_ids(processed_data)
