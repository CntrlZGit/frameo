
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for the processed data export module."""

import pandas as pd
import pytest

from frameo.storage.export import export_processed_data


# ============================================================
# TEST FIXTURE
# ============================================================

@pytest.fixture
def sample_datasets():
    """Create sample processed datasets for testing."""

    return {
        "movies": pd.DataFrame({
            "movie_id": [1, 2],
            "title": ["Toy Story", "Amélie"],
            "original_title": [
                "Toy Story (1995)",
                "Amélie (2001)"
            ],
            "release_year": [1995, 2001],
            "genres": ["Animation|Comedy", "Romance"]
        }),

        "ratings": pd.DataFrame({
            "user_id": [1, 2],
            "movie_id": [1, 2],
            "rating": [4.5, 5.0],
            "rated_at": pd.to_datetime(
                [946684800, 946684800],
                unit="s",
                utc=True
            )
        }),

        "tags": pd.DataFrame({
            "user_id": [1],
            "movie_id": [1],
            "tag": ["animation"],
            "original_tag": ["Animation"],
            "tagged_at": pd.to_datetime(
                [946684800],
                unit="s",
                utc=True
            )
        }),

        "links": pd.DataFrame({
            "movie_id": [1, 2],
            "imdb_id": ["tt0114709", "tt0211915"],
            "tmdb_id": pd.Series(
                [862, pd.NA],
                dtype="Int64"
            )
        })
    }


# ============================================================
# 01. FILE EXPORT
# ============================================================

def test_export_creates_output_directory(
    sample_datasets, tmp_path
):
    """Verify that the output directory is created."""

    output_dir = tmp_path / "processed"

    export_processed_data(sample_datasets, output_dir)

    assert output_dir.is_dir()


def test_export_creates_all_files(
    sample_datasets, tmp_path
):
    """Verify that all expected CSV files are created."""

    export_processed_data(sample_datasets, tmp_path)

    expected_files = {
        "movies_clean.csv",
        "ratings_clean.csv",
        "tags_clean.csv",
        "links_clean.csv"
    }

    actual_files = {
        path.name for path in tmp_path.glob("*.csv")
    }

    assert actual_files == expected_files


def test_export_returns_valid_paths(
    sample_datasets, tmp_path
):
    """Verify that returned paths point to exported files."""

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    assert set(result.keys()) == set(sample_datasets.keys())

    assert all(
        path.is_file() for path in result.values()
    )


# ============================================================
# 02. DATA INTEGRITY
# ============================================================

@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_export_preserves_record_counts(
    sample_datasets, tmp_path, dataset
):
    """Verify that exported files preserve record counts."""

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    exported = pd.read_csv(result[dataset])

    assert len(exported) == len(sample_datasets[dataset])


@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_export_preserves_columns(
    sample_datasets, tmp_path, dataset
):
    """Verify that column names are preserved without extra indexes."""

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    exported = pd.read_csv(result[dataset])

    assert exported.columns.tolist() == (
        sample_datasets[dataset].columns.tolist()
    )


def test_export_preserves_unicode_characters(
    sample_datasets, tmp_path
):
    """Verify that international characters are preserved."""

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    movies = pd.read_csv(
        result["movies"],
        encoding="utf-8"
    )

    assert movies.loc[1, "title"] == "Amélie"


def test_export_preserves_missing_values(
    sample_datasets, tmp_path
):
    """Verify that missing optional values remain missing."""

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    links = pd.read_csv(result["links"])

    assert pd.isna(links.loc[1, "tmdb_id"])


def test_export_preserves_rating_values(
    sample_datasets, tmp_path
):
    """Verify that rating values are exported correctly."""

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    ratings = pd.read_csv(result["ratings"])

    assert ratings["rating"].tolist() == [4.5, 5.0]


# ============================================================
# 03. ERROR HANDLING
# ============================================================

@pytest.mark.parametrize(
    "dataset",
    ["movies", "ratings", "tags", "links"]
)
def test_export_rejects_missing_datasets(
    sample_datasets, tmp_path, dataset
):
    """Verify that missing datasets prevent file exports."""

    del sample_datasets[dataset]

    output_dir = tmp_path / "processed"

    with pytest.raises(
        ValueError,
        match="Missing dataset for export"
    ):
        export_processed_data(sample_datasets, output_dir)

    assert not output_dir.exists()


# ============================================================
# 04. SAFETY AND REPRODUCIBILITY
# ============================================================

def test_export_preserves_input_data(
    sample_datasets, tmp_path
):
    """Verify that exporting does not modify input DataFrames."""

    original = {
        name: df.copy(deep=True)
        for name, df in sample_datasets.items()
    }

    export_processed_data(sample_datasets, tmp_path)

    for name in original:
        pd.testing.assert_frame_equal(
            original[name],
            sample_datasets[name]
        )


def test_export_overwrites_existing_files(
    sample_datasets, tmp_path
):
    """Verify that repeated exports update existing files."""

    export_processed_data(sample_datasets, tmp_path)

    sample_datasets["ratings"].loc[0, "rating"] = 3.5

    result = export_processed_data(
        sample_datasets, tmp_path
    )

    ratings = pd.read_csv(result["ratings"])

    assert ratings.loc[0, "rating"] == 3.5

    assert len(list(tmp_path.glob("*.csv"))) == 4


def test_export_is_reproducible(
    sample_datasets, tmp_path
):
    """Verify that identical inputs produce identical CSV files."""

    first = export_processed_data(
        sample_datasets, tmp_path / "first"
    )

    second = export_processed_data(
        sample_datasets, tmp_path / "second"
    )

    for name in first:
        assert first[name].read_bytes() == (
            second[name].read_bytes()
        )
