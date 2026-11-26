
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for the MovieLens data ingestion module."""

import pandas as pd
import pytest

from frameo.pipeline.ingestion import load_movielens


@pytest.fixture
def sample_dataset(tmp_path):
    """Create temporary MovieLens CSV files for testing."""

    datasets = {
        "movies": pd.DataFrame({
            "movieId": [1],
            "title": ["Toy Story (1995)"],
            "genres": ["Animation|Comedy"]
        }),
        "ratings": pd.DataFrame({
            "userId": [1],
            "movieId": [1],
            "rating": [4.5],
            "timestamp": [946684800]
        }),
        "tags": pd.DataFrame({
            "userId": [1],
            "movieId": [1],
            "tag": ["Animation"],
            "timestamp": [946684800]
        }),
        "links": pd.DataFrame({
            "movieId": [1],
            "imdbId": [114709],
            "tmdbId": [862]
        })
    }

    for name, df in datasets.items():
        df.to_csv(tmp_path / f"{name}.csv", index=False)

    return tmp_path


def test_load_movielens_returns_all_datasets(sample_dataset):
    """Verify that all required datasets are loaded."""

    result = load_movielens(sample_dataset)

    assert set(result.keys()) == {
        "movies", "ratings", "tags", "links"
    }


def test_load_movielens_returns_dataframes(sample_dataset):
    """Verify that every dataset is a pandas DataFrame."""

    result = load_movielens(sample_dataset)

    assert all(
        isinstance(df, pd.DataFrame)
        for df in result.values()
    )


def test_load_movielens_preserves_data(sample_dataset):
    """Verify that CSV data is loaded correctly."""

    result = load_movielens(sample_dataset)

    assert result["movies"].loc[0, "title"] == "Toy Story (1995)"
    assert result["ratings"].loc[0, "rating"] == 4.5
    assert result["tags"].loc[0, "tag"] == "Animation"
    assert result["links"].loc[0, "tmdbId"] == 862


@pytest.mark.parametrize(
    "filename",
    ["movies.csv", "ratings.csv", "tags.csv", "links.csv"]
)
def test_load_movielens_missing_file(sample_dataset, filename):
    """Verify that missing files raise an appropriate error."""

    (sample_dataset / filename).unlink()

    with pytest.raises(FileNotFoundError, match=filename):
        load_movielens(sample_dataset)
