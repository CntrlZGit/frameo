
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Export processed MovieLens datasets to CSV files."""

from pathlib import Path

import pandas as pd


EXPORT_FILES = {
    "movies": "movies_clean.csv",
    "ratings": "ratings_clean.csv",
    "tags": "tags_clean.csv",
    "links": "links_clean.csv",
}


def export_processed_data(
    datasets: dict[str, pd.DataFrame],
    output_dir: str | Path
) -> dict[str, Path]:
    """Export processed datasets and return their file paths."""

    output_dir = Path(output_dir)

    # Validate required datasets before exporting
    for name in EXPORT_FILES:
        if name not in datasets:
            raise ValueError(f"Missing dataset for export: {name}")

    # Create the output directory if necessary
    output_dir.mkdir(parents=True, exist_ok=True)

    exported_files = {}

    # Export each dataset to a CSV file
    for name, filename in EXPORT_FILES.items():

        file_path = output_dir / filename

        datasets[name].to_csv(
            file_path,
            index=False,
            encoding="utf-8"
        )

        exported_files[name] = file_path

    return exported_files
