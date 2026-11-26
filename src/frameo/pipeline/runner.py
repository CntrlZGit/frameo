
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Orchestrate the MovieLens data processing pipeline."""

from pathlib import Path

import pandas as pd

from frameo.pipeline.ingestion import load_movielens
from frameo.pipeline.cleaning import (
    clean_movies,
    clean_ratings,
    clean_tags,
    clean_links,
)
from frameo.pipeline.validation import validate_all


def run_pipeline(
    data_dir: str | Path
) -> dict[str, pd.DataFrame]:
    """Load, transform and validate all MovieLens datasets."""

    # Load raw datasets
    raw_data = load_movielens(data_dir)

    # Apply data cleaning transformations
    processed_data = {
        "movies": clean_movies(raw_data["movies"]),
        "ratings": clean_ratings(raw_data["ratings"]),
        "tags": clean_tags(raw_data["tags"]),
        "links": clean_links(raw_data["links"]),
    }

    # Execute all data quality validations
    validate_all(raw_data, processed_data)

    return processed_data
