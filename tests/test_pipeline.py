
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Integration tests for the MovieLens data pipeline."""

import pandas as pd
import pytest

from frameo.pipeline.runner import run_pipeline


# ============================================================
# TEST FIXTURE
# ============================================================

@pytest.fixture
def sample_dataset(tmp_path):
    """Create a temporary MovieLens dataset."""

    datasets = {
        "movies": pd.DataFrame({
            "movieId": [1, 2, 3],
            "title": [
                "Toy Story (1995)",
                "Jumanji (1995)",
                "Unknown Movie"
            ],
            "genres": [
                "Animation|Comedy",
                "Adventure|Fantasy",
                "(no genres listed)"
            ]
        }),

        "ratings": pd.DataFrame({
            "userId": [1, 1, 2],
            "movieId": [1, 2, 3],
            "rating": [4.5, 3.0, 5.0],
            "timestamp": [946684800] * 3
        }),

        "tags": pd.DataFrame({
            "userId": [1, 2],
            "movieId": [1, 2],
            "tag": [" Animation ", "FANTASY"],
            "timestamp": [946684800] * 2
        }),

        "links": pd.DataFrame({
            "movieId": [1, 2, 3],
            "imdbId": [114709, 113497, 1234567],
            "tmdbId": [862, 8844, None]
        })
    }

    for name, df in datasets.items():
        df.to_csv(tmp_path / f"{name}.csv", index=False)

    return tmp_path


# ============================================================
# 01. SUCCESSFUL PIPELINE EXECUTION
# ============================================================

def test_pipeline_returns_all_datasets(sample_dataset):
    """Verify that the pipeline returns all processed datasets."""

    result = run_pipeline(sample_dataset)

    assert set(result.keys()) == {
        "movies", "ratings", "tags", "links"
    }


def test_pipeline_returns_dataframes(sample_dataset):
    """Verify that all outputs are pandas DataFrames."""

    result = run_pipeline(sample_dataset)

    assert all(
        isinstance(df, pd.DataFrame)
        for df in result.values()
    )


def test_pipeline_preserves_record_counts(sample_dataset):
    """Verify that no records are lost during processing."""

    result = run_pipeline(sample_dataset)

    assert len(result["movies"]) == 3
    assert len(result["ratings"]) == 3
    assert len(result["tags"]) == 2
    assert len(result["links"]) == 3


def test_pipeline_produces_expected_shapes(sample_dataset):
    """Verify that processed datasets have the expected dimensions."""

    result = run_pipeline(sample_dataset)

    assert result["movies"].shape == (3, 5)
    assert result["ratings"].shape == (3, 4)
    assert result["tags"].shape == (2, 5)
    assert result["links"].shape == (3, 3)


# ============================================================
# 02. DATA TRANSFORMATION
# ============================================================

def test_pipeline_transforms_movies(sample_dataset):
    """Verify movie title and release year transformations."""

    result = run_pipeline(sample_dataset)

    movies = result["movies"]

    assert movies.loc[0, "title"] == "Toy Story"
    assert movies.loc[0, "release_year"] == 1995
    assert movies.loc[0, "original_title"] == "Toy Story (1995)"


def test_pipeline_transforms_ratings(sample_dataset):
    """Verify rating preservation and timestamp conversion."""

    result = run_pipeline(sample_dataset)

    ratings = result["ratings"]

    assert ratings["rating"].tolist() == [4.5, 3.0, 5.0]

    assert ratings.loc[0, "rated_at"] == pd.Timestamp(
        "2000-01-01 00:00:00", tz="UTC"
    )


def test_pipeline_transforms_tags(sample_dataset):
    """Verify tag normalization and original text preservation."""

    result = run_pipeline(sample_dataset)

    tags = result["tags"]

    assert tags["tag"].tolist() == [
        "animation",
        "fantasy"
    ]

    assert tags["original_tag"].tolist() == [
        " Animation ",
        "FANTASY"
    ]


def test_pipeline_transforms_links(sample_dataset):
    """Verify external identifier transformations."""

    result = run_pipeline(sample_dataset)

    links = result["links"]

    assert links.loc[0, "imdb_id"] == "tt0114709"
    assert links.loc[0, "tmdb_id"] == 862
    assert str(links["tmdb_id"].dtype) == "Int64"


def test_pipeline_preserves_optional_missing_values(
    sample_dataset
):
    """Verify that optional missing metadata is preserved."""

    result = run_pipeline(sample_dataset)

    assert pd.isna(
        result["movies"].loc[2, "release_year"]
    )

    assert pd.isna(
        result["movies"].loc[2, "genres"]
    )

    assert pd.isna(
        result["links"].loc[2, "tmdb_id"]
    )


# ============================================================
# 03. ERROR HANDLING
# ============================================================

@pytest.mark.parametrize(
    "filename",
    ["movies.csv", "ratings.csv", "tags.csv", "links.csv"]
)
def test_pipeline_rejects_missing_files(
    sample_dataset, filename
):
    """Verify that missing source files stop the pipeline."""

    (sample_dataset / filename).unlink()

    with pytest.raises(FileNotFoundError, match=filename):
        run_pipeline(sample_dataset)


def test_pipeline_rejects_invalid_ratings(sample_dataset):
    """Verify that invalid ratings stop the pipeline."""

    path = sample_dataset / "ratings.csv"

    ratings = pd.read_csv(path)

    ratings.loc[0, "rating"] = 10.0

    ratings.to_csv(path, index=False)

    with pytest.raises(
        ValueError, match="invalid rating values"
    ):
        run_pipeline(sample_dataset)


def test_pipeline_rejects_duplicate_movie_ids(
    sample_dataset
):
    """Verify that duplicate primary keys are rejected."""

    path = sample_dataset / "movies.csv"

    movies = pd.read_csv(path)

    movies = pd.concat(
        [movies, movies.iloc[[0]]],
        ignore_index=True
    )

    movies.to_csv(path, index=False)

    with pytest.raises(
        ValueError, match="duplicate primary keys"
    ):
        run_pipeline(sample_dataset)


def test_pipeline_rejects_invalid_movie_references(
    sample_dataset
):
    """Verify that orphan records are rejected."""

    path = sample_dataset / "ratings.csv"

    ratings = pd.read_csv(path)

    ratings.loc[0, "movieId"] = 999999

    ratings.to_csv(path, index=False)

    with pytest.raises(
        ValueError, match="invalid movie references"
    ):
        run_pipeline(sample_dataset)


def test_pipeline_rejects_invalid_tmdb_ids(sample_dataset):
    """Verify that invalid TMDB identifiers are rejected."""

    path = sample_dataset / "links.csv"

    links = pd.read_csv(path)

    links.loc[0, "tmdbId"] = -862

    links.to_csv(path, index=False)

    with pytest.raises(
        ValueError, match="invalid TMDB identifiers"
    ):
        run_pipeline(sample_dataset)


# ============================================================
# 04. DATA SAFETY AND REPRODUCIBILITY
# ============================================================

def test_pipeline_preserves_source_files(sample_dataset):
    """Verify that the original CSV files remain unchanged."""

    original_files = {
        path.name: path.read_bytes()
        for path in sample_dataset.glob("*.csv")
    }

    run_pipeline(sample_dataset)

    for filename, original_content in original_files.items():

        current_content = (
            sample_dataset / filename
        ).read_bytes()

        assert current_content == original_content


def test_pipeline_is_reproducible(sample_dataset):
    """Verify that identical inputs produce identical outputs."""

    first_result = run_pipeline(sample_dataset)

    second_result = run_pipeline(sample_dataset)

    for name in first_result:

        pd.testing.assert_frame_equal(
            first_result[name],
            second_result[name]
        )
