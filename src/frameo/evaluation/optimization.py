
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Hyperparameter optimization for hybrid movie recommendations."""

import json
import math
import time
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from frameo.evaluation.split import (
    split_ratings,
    validate_split,
    get_split_stats,
)

from frameo.evaluation.evaluator import ModelEvaluator

from frameo.evaluation.metrics import (
    aggregate_ranking_metrics,
    catalog_coverage,
)

from frameo.recommendations.hybrid import (
    normalize_weights,
)


# ============================================================
# 01. DEFAULT CONFIGURATION
# ============================================================

DEFAULT_TEST_SIZE = 0.20
DEFAULT_VALIDATION_SIZE = 0.20

DEFAULT_RANDOM_STATE = 42
DEFAULT_MIN_TRAIN_RATINGS = 3

DEFAULT_WEIGHT_VALUES = (
    0.0,
    0.2,
    0.4,
    0.6,
    0.8,
    1.0,
)

DEFAULT_OPTIMIZATION_METRIC = "ndcg_at_k"

SUPPORTED_OPTIMIZATION_METRICS = {
    "precision_at_k",
    "recall_at_k",
    "ndcg_at_k",
    "hit_rate_at_k",
    "catalog_coverage",
    "eligible_catalog_coverage",
}


# ============================================================
# 02. THREE-WAY DATA SPLITTING
# ============================================================

def split_train_validation_test(
    ratings: pd.DataFrame,
    test_size: float = DEFAULT_TEST_SIZE,
    validation_size: float = DEFAULT_VALIDATION_SIZE,
    random_state: int = DEFAULT_RANDOM_STATE,
    min_train_ratings: int = DEFAULT_MIN_TRAIN_RATINGS,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create reproducible training, validation and test partitions."""

    for name, value in {
        "Test size": test_size,
        "Validation size": validation_size,
    }.items():

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or not 0 < value < 1
        ):
            raise ValueError(
                f"{name} must be strictly between 0 and 1."
            )

    if test_size + validation_size >= 1:
        raise ValueError(
            "Test and validation sizes must sum to less than 1."
        )

    if type(random_state) is not int or random_state < 0:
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

    # Reserve the outer test partition.
    development, test = split_ratings(
        ratings=ratings,
        test_size=test_size,
        random_state=random_state,
        min_train_ratings=min_train_ratings,
    )

    # Convert the validation fraction to a proportion
    # of the remaining development dataset.
    adjusted_validation_size = (
        validation_size / (1.0 - test_size)
    )

    train, validation = split_ratings(
        ratings=development,
        test_size=adjusted_validation_size,
        random_state=random_state + 1,
        min_train_ratings=min_train_ratings,
    )

    validate_three_way_split(
        original=ratings,
        train=train,
        validation=validation,
        test=test,
        min_train_ratings=min_train_ratings,
    )

    return train, validation, test


# ============================================================
# 03. THREE-WAY SPLIT VALIDATION
# ============================================================

def validate_three_way_split(
    original: pd.DataFrame,
    train: pd.DataFrame,
    validation: pd.DataFrame,
    test: pd.DataFrame,
    min_train_ratings: int = DEFAULT_MIN_TRAIN_RATINGS,
) -> None:
    """Verify isolation and completeness of all three partitions."""

    development = pd.concat(
        [train, validation],
        ignore_index=True,
    )

    validate_split(
        original=original,
        train=development,
        test=test,
        min_train_ratings=min_train_ratings,
    )

    validate_split(
        original=development,
        train=train,
        test=validation,
        min_train_ratings=min_train_ratings,
    )

    train_pairs = set(zip(
        train["user_id"],
        train["movie_id"],
    ))

    validation_pairs = set(zip(
        validation["user_id"],
        validation["movie_id"],
    ))

    test_pairs = set(zip(
        test["user_id"],
        test["movie_id"],
    ))

    if not train_pairs.isdisjoint(validation_pairs):
        raise ValueError(
            "Training and validation ratings overlap."
        )

    if not train_pairs.isdisjoint(test_pairs):
        raise ValueError(
            "Training and test ratings overlap."
        )

    if not validation_pairs.isdisjoint(test_pairs):
        raise ValueError(
            "Validation and test ratings overlap."
        )

    train_counts = train.groupby("user_id").size()

    evaluation_users = (
        set(validation["user_id"])
        | set(test["user_id"])
    )

    for user_id in evaluation_users:

        if train_counts.get(user_id, 0) < min_train_ratings:
            raise ValueError(
                f"User {user_id} has insufficient "
                "training ratings."
            )


# ============================================================
# 04. SPLIT STATISTICS
# ============================================================

def get_three_way_split_stats(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    test: pd.DataFrame,
) -> dict:
    """Return statistics for the three evaluation partitions."""

    total = len(train) + len(validation) + len(test)

    partitions = {
        "train": train,
        "validation": validation,
        "test": test,
    }

    stats = {
        "total_ratings": total,
    }

    pairs = {}

    for name, frame in partitions.items():

        stats[f"{name}_ratings"] = len(frame)

        stats[f"{name}_percent"] = (
            round(len(frame) / total * 100, 4)
            if total
            else 0.0
        )

        stats[f"{name}_users"] = int(
            frame["user_id"].nunique()
        )

        stats[f"{name}_movies"] = int(
            frame["movie_id"].nunique()
        )

        stats[f"{name}_average_rating"] = (
            round(float(frame["rating"].mean()), 4)
            if not frame.empty
            else None
        )

        pairs[name] = set(zip(
            frame["user_id"],
            frame["movie_id"],
        ))

    stats["train_validation_overlap"] = len(
        pairs["train"] & pairs["validation"]
    )

    stats["train_test_overlap"] = len(
        pairs["train"] & pairs["test"]
    )

    stats["validation_test_overlap"] = len(
        pairs["validation"] & pairs["test"]
    )

    return stats


# ============================================================
# 05. WEIGHT GRID GENERATION
# ============================================================

def generate_weight_grid(
    weight_values=DEFAULT_WEIGHT_VALUES,
    include_default: bool = True,
) -> list[dict]:
    """Generate unique weight combinations that sum to one."""

    if not isinstance(weight_values, (list, tuple)):

        raise ValueError(
            "Weight values must be a list or tuple."
        )

    if not weight_values:

        raise ValueError(
            "Weight values cannot be empty."
        )

    if type(include_default) is not bool:

        raise ValueError(
            "Include default must be a boolean."
        )

    for value in weight_values:

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError(
                "Weight values must be between 0 and 1."
            )

    values = sorted(set(weight_values))

    combinations = {}

    for collaborative, content, popularity in product(
        values,
        repeat=3,
    ):

        total = collaborative + content + popularity

        if not math.isclose(
            total,
            1.0,
            rel_tol=0.0,
            abs_tol=1e-9,
        ):
            continue

        weights = normalize_weights(
            collaborative,
            content,
            popularity,
        )

        key = tuple(
            round(weights[name], 10)
            for name in (
                "collaborative",
                "content",
                "popularity",
            )
        )

        combinations[key] = weights

    if include_default:

        combinations[(0.4, 0.4, 0.2)] = {
            "collaborative": 0.4,
            "content": 0.4,
            "popularity": 0.2,
        }

    if not combinations:

        raise ValueError(
            "No valid weight combinations were generated."
        )

    return [
        combinations[key]
        for key in sorted(combinations)
    ]


# ============================================================
# 06. HYBRID WEIGHT OPTIMIZER
# ============================================================

class HybridWeightOptimizer:
    """Optimize hybrid ranking weights using validation ratings."""

    def __init__(
        self,
        evaluator: ModelEvaluator,
        optimization_metric: str = (
            DEFAULT_OPTIMIZATION_METRIC
        ),
    ):
        """Initialize the optimizer with a validation evaluator."""

        if not isinstance(evaluator, ModelEvaluator):

            raise ValueError(
                "Evaluator must be a ModelEvaluator instance."
            )

        if (
            optimization_metric
            not in SUPPORTED_OPTIMIZATION_METRICS
        ):
            raise ValueError(
                f"Unsupported optimization metric: "
                f"{optimization_metric}"
            )

        self.evaluator = evaluator

        self.hybrid_model = evaluator.hybrid_model

        self.optimization_metric = optimization_metric

        self.results = []

        self.best_configuration = None

    # ========================================================
    # 07. CONFIGURATION VALIDATION
    # ========================================================

    def _validate_configurations(
        self,
        configurations,
    ) -> list[dict]:
        """Validate and normalize optimization configurations."""

        if not isinstance(configurations, (list, tuple)):

            raise ValueError(
                "Configurations must be a list or tuple."
            )

        if not configurations:

            raise ValueError(
                "Configurations cannot be empty."
            )

        required = {
            "collaborative",
            "content",
            "popularity",
        }

        normalized = {}

        for configuration in configurations:

            if not isinstance(configuration, dict):

                raise ValueError(
                    "Each configuration must be a dictionary."
                )

            if set(configuration) != required:

                raise ValueError(
                    "Each configuration must contain "
                    "collaborative, content and popularity weights."
                )

            weights = normalize_weights(
                configuration["collaborative"],
                configuration["content"],
                configuration["popularity"],
            )

            key = tuple(
                round(weights[name], 10)
                for name in (
                    "collaborative",
                    "content",
                    "popularity",
                )
            )

            normalized[key] = weights

        return list(normalized.values())

    # ========================================================
    # 08. SINGLE CONFIGURATION EVALUATION
    # ========================================================

    def evaluate_configuration(
        self,
        configuration: dict,
        progress_every: int = 0,
    ) -> dict:
        """Evaluate one weight configuration on validation data."""

        weights = self._validate_configurations(
            [configuration]
        )[0]

        original_weights = (
            self.hybrid_model.weights.copy()
        )

        started_at = time.perf_counter()

        try:

            # The underlying models remain fitted.
            # Only the hybrid combination weights change.
            self.hybrid_model.weights = weights.copy()

            metrics = self.evaluator.evaluate_ranking(
                model_name="hybrid",
                progress_every=progress_every,
            )

        finally:

            # Restore the original model configuration,
            # including when evaluation raises an exception.
            self.hybrid_model.weights = original_weights

        result = {
            "collaborative_weight": weights["collaborative"],

            "content_weight": weights["content"],

            "popularity_weight": weights["popularity"],
        }

        result.update(metrics)

        result["optimization_metric"] = (
            self.optimization_metric
        )

        result["optimization_score"] = metrics[
            self.optimization_metric
        ]

        result["configuration_execution_seconds"] = round(
            time.perf_counter() - started_at,
            4,
        )

        return result

    # ========================================================
    # 09. GRID SEARCH
    # ========================================================

    def grid_search(
        self,
        configurations=None,
        verbose: bool = True,
    ) -> pd.DataFrame:
        """Evaluate and rank all candidate weight configurations."""

        if type(verbose) is not bool:

            raise ValueError(
                "Verbose must be a boolean."
            )

        if configurations is None:

            configurations = generate_weight_grid()

        configurations = self._validate_configurations(
            configurations
        )

        self.results = []

        self.best_configuration = None

        total = len(configurations)

        for index, configuration in enumerate(
            configurations,
            start=1,
        ):

            if verbose:

                print(
                    f"[Grid Search] {index}/{total} | "
                    f"Collaborative: "
                    f"{configuration['collaborative']:.2f} | "
                    f"Content: "
                    f"{configuration['content']:.2f} | "
                    f"Popularity: "
                    f"{configuration['popularity']:.2f}",
                    flush=True,
                )

            result = self.evaluate_configuration(
                configuration
            )

            self.results.append(result)

            if verbose:

                score = result["optimization_score"]

                score_text = (
                    f"{score:.6f}"
                    if score is not None
                    else "Unavailable"
                )

                print(
                    f"  {self.optimization_metric}: "
                    f"{score_text} | "
                    f"Coverage: "
                    f"{result['catalog_coverage']:.4f}",
                    flush=True,
                )

        results = pd.DataFrame(self.results)

        # Prefer higher ranking accuracy, then broader
        # catalog coverage when optimization scores tie.
        results = results.sort_values(
            by=[
                "optimization_score",
                "catalog_coverage",
                "precision_at_k",
                "collaborative_weight",
                "content_weight",
                "popularity_weight",
            ],
            ascending=[
                False,
                False,
                False,
                True,
                True,
                True,
            ],
            na_position="last",
        ).reset_index(drop=True)

        results.insert(
            0,
            "rank",
            range(1, len(results) + 1),
        )

        if not results.empty:

            best = results.iloc[0]

            if pd.notna(best["optimization_score"]):

                self.best_configuration = {
                    "collaborative": float(
                        best["collaborative_weight"]
                    ),

                    "content": float(
                        best["content_weight"]
                    ),

                    "popularity": float(
                        best["popularity_weight"]
                    ),
                }

        self.results = results.to_dict(
            orient="records"
        )

        return results

    # ========================================================
    # 10. BEST CONFIGURATION
    # ========================================================

    def get_best_configuration(self) -> dict | None:
        """Return the best configuration found on validation data."""

        if self.best_configuration is None:

            return None

        return self.best_configuration.copy()

    # ========================================================
    # 11. RESULTS SUMMARY
    # ========================================================

    def get_summary(self) -> dict:
        """Return a summary of the optimization experiment."""

        best_result = (
            self.results[0].copy()
            if self.results
            else None
        )

        return {
            "optimization_metric": (
                self.optimization_metric
            ),

            "evaluated_configurations": len(
                self.results
            ),

            "best_configuration": (
                self.get_best_configuration()
            ),

            "best_result": best_result,

            "evaluation_configuration": (
                self.evaluator.get_evaluation_stats()
            ),
        }

    # ========================================================
    # 12. RESULTS EXPORT
    # ========================================================

    def export_results(
        self,
        output_dir: str | Path,
    ) -> dict[str, Path]:
        """Export optimization results as CSV and JSON."""

        if not self.results:

            raise ValueError(
                "No optimization results are available."
            )

        directory = Path(output_dir)

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        csv_path = directory / (
            "hybrid_optimization_results.csv"
        )

        json_path = directory / (
            "hybrid_optimization_summary.json"
        )

        if csv_path.exists() or json_path.exists():

            raise FileExistsError(
                "Optimization output files already exist."
            )

        results = pd.DataFrame(
            self.results
        )

        results.to_csv(
            csv_path,
            index=False,
            encoding="utf-8",
        )

        summary = self.get_summary()

        def clean_json(value):
            """Convert NumPy and missing values to JSON-safe types."""

            if isinstance(value, dict):

                return {
                    key: clean_json(item)
                    for key, item in value.items()
                }

            if isinstance(value, (list, tuple)):

                return [
                    clean_json(item)
                    for item in value
                ]

            if isinstance(value, np.generic):

                return clean_json(value.item())

            if (
                isinstance(value, float)
                and not math.isfinite(value)
            ):

                return None

            return value

        with json_path.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                clean_json(summary),
                file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False,
            )

        return {
            "csv": csv_path,
            "json": json_path,
        }
