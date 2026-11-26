
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Data ingestion module for the MovieLens dataset."""

from pathlib import Path

import pandas as pd


# Required MovieLens files
REQUIRED_FILES = {
    "movies": "movies.csv",
    "ratings": "ratings.csv",
    "tags": "tags.csv",
    "links": "links.csv",
}


def load_movielens(data_dir: str | Path) -> dict[str, pd.DataFrame]:
    """Load the required MovieLens CSV files."""

    data_dir = Path(data_dir)

    datasets = {}

    for name, filename in REQUIRED_FILES.items():
        file_path = data_dir / filename

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required dataset file not found: {file_path}"
            )

        datasets[name] = pd.read_csv(file_path)

    return datasets
