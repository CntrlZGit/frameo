
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for the data quality validation module."""

import pandas as pd
import pytest

from frameo.pipeline.validation import (
    validate_schema,
    validate_record_counts,
    validate_required_values,
    validate_primary_keys,
    validate_referential_integrity,
    validate_ratings,
    validate_external_ids,
    validate_all,
)


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def valid_datasets():
    """Create valid processed datasets for testing."""

    return {
        "movies": pd.DataFrame({
            "movie_id": [1, 2],
            "title": ["Toy Story", "Jumanji"],
            "original_title": [
                "Toy Story (1995)",
                "Jumanji (1995)"
            ],
            "release_year": pd.Series(
                [1995, 1995], dtype="Int64"
            ),
            "genres": ["Animation|Comedy", "Adventure"]
        }),

        "ratings": pd.DataFrame({
            "user_id": [1, 2],
            "movie_id": [1, 2],
            "rating": [4.5, 3.0],
            "rated_at": pd.to_datetime(
                [946684800, 946684800],
                unit="s",
                utc=True
            )
        }),

        "tags": pd.DataFrame({
            "user_id": [1, 2],
            "movie_id": [1, 2],
            "tag": ["animation", "adventure"],
            "original_tag": ["Animation", "Adventure"],
            "tagged_at": pd.to_datetime(
                [946684800, 946684800],
                unit="s",
                utc=True
            )
        }),

        "links": pd.DataFrame({
            "movie_id": [1, 2],
            "imdb_id": ["tt0114709", "tt0113497"],
            "tmdb_id": pd.Series(
                [862, 8844], dtype="Int64"
            )
        })
    }


# ============================================================
# 01. SCHEMA VALIDATION
# ============================================================

def test_validate_schema_accepts_valid_data(valid_datasets):
    """Verify that valid datasets pass schema validation."""

    validate_schema(valid_datasets)


@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_validate_schema_rejects_missing_dataset(
    valid_datasets, dataset
):
    """Verify that missing datasets are rejected."""

    del valid_datasets[dataset]

    with pytest.raises(ValueError, match="Missing dataset"):
        validate_schema(valid_datasets)


@pytest.mark.parametrize(
    "dataset,column",
    [
        ("movies", "title"),
        ("ratings", "rating"),
        ("tags", "tag"),
        ("links", "imdb_id"),
    ]
)
def test_validate_schema_rejects_missing_columns(
    valid_datasets, dataset, column
):
    """Verify that missing required columns are rejected."""

    valid_datasets[dataset] = (
        valid_datasets[dataset].drop(columns=[column])
    )

    with pytest.raises(ValueError, match="missing columns"):
        validate_schema(valid_datasets)


@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_validate_schema_rejects_empty_datasets(
    valid_datasets, dataset
):
    """Verify that empty datasets are rejected."""

    valid_datasets[dataset] = (
        valid_datasets[dataset].iloc[0:0]
    )

    with pytest.raises(ValueError, match="dataset is empty"):
        validate_schema(valid_datasets)


# ============================================================
# 02. RECORD COUNT VALIDATION
# ============================================================

def test_validate_record_counts_accepts_matching_counts(
    valid_datasets
):
    """Verify that matching record counts are accepted."""

    raw_data = {
        name: df.copy(deep=True)
        for name, df in valid_datasets.items()
    }

    validate_record_counts(raw_data, valid_datasets)


@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_validate_record_counts_rejects_missing_records(
    valid_datasets, dataset
):
    """Verify that accidental record loss is detected."""

    raw_data = {
        name: df.copy(deep=True)
        for name, df in valid_datasets.items()
    }

    valid_datasets[dataset] = (
        valid_datasets[dataset].iloc[:-1]
    )

    with pytest.raises(ValueError, match="record count mismatch"):
        validate_record_counts(raw_data, valid_datasets)


def test_validate_record_counts_rejects_extra_records(
    valid_datasets
):
    """Verify that unexpected additional records are detected."""

    raw_data = {
        name: df.copy(deep=True)
        for name, df in valid_datasets.items()
    }

    valid_datasets["movies"] = pd.concat(
        [
            valid_datasets["movies"],
            valid_datasets["movies"].iloc[[0]]
        ],
        ignore_index=True
    )

    with pytest.raises(ValueError, match="record count mismatch"):
        validate_record_counts(raw_data, valid_datasets)


# ============================================================
# 03. REQUIRED VALUES VALIDATION
# ============================================================

def test_validate_required_values_accepts_valid_data(
    valid_datasets
):
    """Verify that complete required fields are accepted."""

    validate_required_values(valid_datasets)


@pytest.mark.parametrize(
    "dataset,column",
    [
        ("movies", "movie_id"),
        ("movies", "title"),
        ("movies", "original_title"),
        ("ratings", "user_id"),
        ("ratings", "movie_id"),
        ("ratings", "rating"),
        ("ratings", "rated_at"),
        ("tags", "user_id"),
        ("tags", "movie_id"),
        ("tags", "tag"),
        ("tags", "original_tag"),
        ("tags", "tagged_at"),
        ("links", "movie_id"),
        ("links", "imdb_id"),
    ]
)
def test_validate_required_values_rejects_missing_values(
    valid_datasets, dataset, column
):
    """Verify that missing required values are rejected."""

    valid_datasets[dataset][column] = (
        valid_datasets[dataset][column].astype("object")
    )

    valid_datasets[dataset].loc[0, column] = pd.NA

    with pytest.raises(
        ValueError, match="missing required values"
    ):
        validate_required_values(valid_datasets)


@pytest.mark.parametrize(
    "dataset,column",
    [
        ("movies", "release_year"),
        ("movies", "genres"),
        ("links", "tmdb_id"),
    ]
)
def test_validate_required_values_accepts_optional_nulls(
    valid_datasets, dataset, column
):
    """Verify that optional fields may contain missing values."""

    valid_datasets[dataset].loc[0, column] = pd.NA

    validate_required_values(valid_datasets)


# ============================================================
# 04. PRIMARY KEY VALIDATION
# ============================================================

def test_validate_primary_keys_accepts_unique_keys(
    valid_datasets
):
    """Verify that valid unique primary keys are accepted."""

    validate_primary_keys(valid_datasets)


@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "links"]
)
def test_validate_primary_keys_rejects_duplicates(
    valid_datasets, dataset
):
    """Verify that duplicate primary keys are rejected."""

    valid_datasets[dataset] = pd.concat(
        [
            valid_datasets[dataset],
            valid_datasets[dataset].iloc[[0]]
        ],
        ignore_index=True
    )

    with pytest.raises(ValueError, match="duplicate primary keys"):
        validate_primary_keys(valid_datasets)


@pytest.mark.parametrize(
    "dataset,column",
    [
        ("movies", "movie_id"),
        ("ratings", "user_id"),
        ("ratings", "movie_id"),
        ("links", "movie_id"),
    ]
)
def test_validate_primary_keys_rejects_missing_keys(
    valid_datasets, dataset, column
):
    """Verify that missing primary keys are rejected."""

    valid_datasets[dataset][column] = (
        valid_datasets[dataset][column].astype("Int64")
    )

    valid_datasets[dataset].loc[0, column] = pd.NA

    with pytest.raises(ValueError, match="missing primary keys"):
        validate_primary_keys(valid_datasets)


def test_validate_primary_keys_accepts_composite_keys(
    valid_datasets
):
    """Verify that different users may rate the same movie."""

    valid_datasets["ratings"].loc[1, "movie_id"] = 1

    validate_primary_keys(valid_datasets)


# ============================================================
# 05. REFERENTIAL INTEGRITY VALIDATION
# ============================================================

def test_validate_referential_integrity_accepts_valid_data(
    valid_datasets
):
    """Verify that existing movie references are accepted."""

    validate_referential_integrity(valid_datasets)


@pytest.mark.parametrize(
    "dataset",
    ["ratings", "tags", "links"]
)
def test_validate_referential_integrity_rejects_orphans(
    valid_datasets, dataset
):
    """Verify that nonexistent movie references are rejected."""

    valid_datasets[dataset].loc[0, "movie_id"] = 999999

    with pytest.raises(
        ValueError, match="invalid movie references"
    ):
        validate_referential_integrity(valid_datasets)


# ============================================================
# 06. RATING VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "rating",
    [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
)
def test_validate_ratings_accepts_valid_values(
    valid_datasets, rating
):
    """Verify that every valid MovieLens rating is accepted."""

    valid_datasets["ratings"].loc[0, "rating"] = rating

    validate_ratings(valid_datasets)


@pytest.mark.parametrize(
    "rating",
    [-1.0, 0.0, 3.7, 5.5, 10.0, float("nan")]
)
def test_validate_ratings_rejects_invalid_values(
    valid_datasets, rating
):
    """Verify that invalid ratings are rejected."""

    valid_datasets["ratings"].loc[0, "rating"] = rating

    with pytest.raises(ValueError, match="invalid rating values"):
        validate_ratings(valid_datasets)


# ============================================================
# 07. EXTERNAL IDENTIFIER VALIDATION
# ============================================================

def test_validate_external_ids_accepts_valid_identifiers(
    valid_datasets
):
    """Verify that valid external identifiers are accepted."""

    validate_external_ids(valid_datasets)


@pytest.mark.parametrize(
    "imdb_id",
    ["tt0114709", "tt12345678", "tt123456789"]
)
def test_validate_external_ids_accepts_valid_imdb_formats(
    valid_datasets, imdb_id
):
    """Verify that IMDb identifiers may contain seven or more digits."""

    valid_datasets["links"].loc[0, "imdb_id"] = imdb_id

    validate_external_ids(valid_datasets)


@pytest.mark.parametrize(
    "imdb_id",
    ["114709", "tt123", "invalid", "ttabcdefg", "", None]
)
def test_validate_external_ids_rejects_invalid_imdb_ids(
    valid_datasets, imdb_id
):
    """Verify that invalid IMDb identifiers are rejected."""

    valid_datasets["links"].loc[0, "imdb_id"] = imdb_id

    with pytest.raises(ValueError, match="invalid IMDb identifiers"):
        validate_external_ids(valid_datasets)


@pytest.mark.parametrize(
    "tmdb_id",
    [-862, 0, 862.5]
)
def test_validate_external_ids_rejects_invalid_tmdb_ids(
    valid_datasets, tmdb_id
):
    """Verify that invalid TMDB identifiers are rejected."""

    valid_datasets["links"]["tmdb_id"] = (
        valid_datasets["links"]["tmdb_id"].astype("Float64")
    )

    valid_datasets["links"].loc[0, "tmdb_id"] = tmdb_id

    with pytest.raises(ValueError, match="invalid TMDB identifiers"):
        validate_external_ids(valid_datasets)


def test_validate_external_ids_accepts_missing_tmdb_ids(
    valid_datasets
):
    """Verify that missing TMDB identifiers are permitted."""

    valid_datasets["links"].loc[0, "tmdb_id"] = pd.NA

    validate_external_ids(valid_datasets)


# ============================================================
# 08. GLOBAL VALIDATION
# ============================================================

def test_validate_all_accepts_valid_datasets(valid_datasets):
    """Verify that all validations accept valid datasets."""

    raw_data = {
        name: df.copy(deep=True)
        for name, df in valid_datasets.items()
    }

    validate_all(raw_data, valid_datasets)


def test_validate_all_rejects_invalid_datasets(valid_datasets):
    """Verify that global validation detects invalid data."""

    raw_data = {
        name: df.copy(deep=True)
        for name, df in valid_datasets.items()
    }

    valid_datasets["ratings"].loc[0, "rating"] = 10.0

    with pytest.raises(ValueError, match="invalid rating values"):
        validate_all(raw_data, valid_datasets)


def test_validate_all_preserves_input(valid_datasets):
    """Verify that validation does not modify input datasets."""

    original_data = {
        name: df.copy(deep=True)
        for name, df in valid_datasets.items()
    }

    validate_all(original_data, valid_datasets)

    for name in original_data:
        pd.testing.assert_frame_equal(
            original_data[name],
            valid_datasets[name]
        )
