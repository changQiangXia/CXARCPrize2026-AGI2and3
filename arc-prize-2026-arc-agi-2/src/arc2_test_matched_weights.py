"""Construct label-free task weights matching public-eval to hidden-test shape.

The public evaluation split is substantially larger and has more multi-output
tasks than the scored test split. A regularized logistic domain classifier
estimates p(test | task features) / p(eval | task features), which is the
importance ratio used to reweight evaluation tasks.

Only challenge inputs, demonstration outputs, and test inputs are used. Hidden
test answers do not exist in this module.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


Task = dict[str, Any]
FEATURE_NAMES = (
    "log_max_train_input_area",
    "log_median_train_input_area",
    "log_mean_train_input_area",
    "log_mean_train_output_area",
    "log_train_pair_count",
    "log_test_input_count",
    "mean_distinct_colors",
    "mean_background_share",
    "mean_height_change",
    "mean_width_change",
    "log_median_input_height",
    "log_median_input_width",
)


def task_features(task: Task) -> list[float]:
    inputs = [np.asarray(pair["input"], dtype=int) for pair in task["train"]]
    outputs = [np.asarray(pair["output"], dtype=int) for pair in task["train"]]
    tests = task["test"]
    if not inputs or not outputs or not tests:
        raise ValueError("task requires train inputs, train outputs and test inputs")

    input_areas = np.asarray([grid.size for grid in inputs], dtype=float)
    output_areas = np.asarray([grid.size for grid in outputs], dtype=float)
    distinct_colors = []
    background_shares = []
    for grid in inputs + outputs:
        _, counts = np.unique(grid, return_counts=True)
        distinct_colors.append(len(counts))
        background_shares.append(float(counts.max() / grid.size))

    input_heights = np.asarray([grid.shape[0] for grid in inputs], dtype=float)
    input_widths = np.asarray([grid.shape[1] for grid in inputs], dtype=float)
    output_heights = np.asarray([grid.shape[0] for grid in outputs], dtype=float)
    output_widths = np.asarray([grid.shape[1] for grid in outputs], dtype=float)
    return [
        float(np.log1p(input_areas.max())),
        float(np.log1p(np.median(input_areas))),
        float(np.log1p(np.mean(input_areas))),
        float(np.log1p(np.mean(output_areas))),
        float(np.log1p(len(inputs))),
        float(np.log1p(len(tests))),
        float(np.mean(distinct_colors)),
        float(np.mean(background_shares)),
        float(np.mean(np.abs(np.log1p(input_heights) - np.log1p(output_heights)))),
        float(np.mean(np.abs(np.log1p(input_widths) - np.log1p(output_widths)))),
        float(np.log1p(np.median(input_heights))),
        float(np.log1p(np.median(input_widths))),
    ]


def build_test_matched_task_weights(
    evaluation: dict[str, Task],
    test: dict[str, Task],
    *,
    regularization: float = 0.01,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Return normalized task weights and a reproducibility manifest."""
    if not evaluation or not test:
        raise ValueError("both evaluation and test challenge sets are required")
    if regularization <= 0:
        raise ValueError("regularization must be positive")
    task_ids = list(evaluation)
    x_eval = np.asarray(
        [task_features(evaluation[task_id]) for task_id in task_ids],
        dtype=float,
    )
    x_test = np.asarray(
        [task_features(task) for task in test.values()],
        dtype=float,
    )
    x = np.vstack([x_eval, x_test])
    domain = np.concatenate(
        [
            np.zeros(len(x_eval), dtype=int),
            np.ones(len(x_test), dtype=int),
        ]
    )
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(
            C=regularization,
            class_weight="balanced",
            max_iter=5000,
            solver="lbfgs",
        ),
    )
    model.fit(x, domain)
    probability_test = model.predict_proba(x_eval)[:, 1]
    if np.any(probability_test <= 0.0) or np.any(probability_test >= 1.0):
        raise RuntimeError("domain probabilities saturated; density ratio is unstable")
    odds = probability_test / (1.0 - probability_test)
    odds *= len(task_ids) / odds.sum()
    weights = dict(zip(task_ids, map(float, odds)))
    effective_sample_size = float(
        sum(weights.values()) ** 2 / sum(value**2 for value in weights.values())
    )
    values = np.asarray(list(weights.values()), dtype=float)
    manifest = {
        "schema_version": 1,
        "method": "regularized_logistic_density_ratio",
        "regularization": regularization,
        "feature_names": list(FEATURE_NAMES),
        "evaluation_tasks": len(evaluation),
        "test_tasks": len(test),
        "weight_sum": float(values.sum()),
        "effective_sample_size": effective_sample_size,
        "weight_quantiles": {
            str(quantile): float(np.quantile(values, quantile))
            for quantile in (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)
        },
        "uses_evaluation_answers": False,
        "uses_test_answers": False,
    }
    return weights, manifest
