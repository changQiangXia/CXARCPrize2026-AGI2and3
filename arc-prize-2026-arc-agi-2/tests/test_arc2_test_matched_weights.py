from __future__ import annotations

import math

from src.arc2_test_matched_weights import (
    FEATURE_NAMES,
    build_test_matched_task_weights,
    task_features,
)


def _task(size: int, test_count: int = 1) -> dict:
    grid = [[0] * size for _ in range(size)]
    grid[0][0] = 1
    output = [[1] * size for _ in range(size)]
    return {
        "train": [{"input": grid, "output": output}],
        "test": [{"input": grid} for _ in range(test_count)],
    }


def test_features_are_finite_and_named() -> None:
    values = task_features(_task(5, 2))
    assert len(values) == len(FEATURE_NAMES)
    assert all(math.isfinite(value) for value in values)


def test_target_domain_gets_more_weight_for_underrepresented_size() -> None:
    evaluation = {
        "e60": _task(20),
        "e70": _task(22),
        "e80": _task(24),
    }
    test = {
        "t1": _task(3),
        "t2": _task(4),
        "t3": _task(5),
        "t4": _task(6),
    }
    weights, manifest = build_test_matched_task_weights(evaluation, test)
    assert set(weights) == set(evaluation)
    assert math.isclose(sum(weights.values()), len(evaluation))
    assert weights["e60"] > weights["e80"]
    assert manifest["uses_evaluation_answers"] is False
    assert manifest["uses_test_answers"] is False
    assert 1.0 <= manifest["effective_sample_size"] <= len(evaluation)
