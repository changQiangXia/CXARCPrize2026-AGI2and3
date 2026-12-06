from __future__ import annotations

import numpy as np

from src.audit_arc2_cross_architecture_pool import _grid_key
from src.audit_arc2_cross_pool_reranker import (
    salted_task_fold,
    select_with_probabilities,
    summarize_partitions,
)


def _row(grid: list[list[int]], **ranks: float) -> dict:
    features = {
        "rank_seed0": 51.0,
        "rank_seed1": 51.0,
        "source_coverage": 1.0,
    }
    features.update(ranks)
    return {
        "grid": np.asarray(grid),
        "features": features,
    }


def test_salted_task_fold_is_deterministic_and_complete() -> None:
    tasks = [f"task-{index}" for index in range(100)]
    first = {task: salted_task_fold(task, "salt-a") for task in tasks}
    second = {task: salted_task_fold(task, "salt-a") for task in tasks}
    assert first == second
    assert set(first.values()) == {0, 1, 2, 3, 4}
    assert first != {
        task: salted_task_fold(task, "salt-b") for task in tasks
    }


def test_probability_selector_keeps_attempt1_and_uses_highest_candidate() -> None:
    attempt1 = np.asarray([[1]])
    attempt2 = np.asarray([[2]])
    rows = {
        "a_0": [
            _row([[1]]),
            _row([[2]]),
            _row([[3]], rank_seed0=2.0),
            _row([[4]], rank_seed1=1.0),
        ]
    }
    probabilities = {
        ("a_0", _grid_key(np.asarray([[1]]))): 0.9,
        ("a_0", _grid_key(np.asarray([[2]]))): 0.2,
        ("a_0", _grid_key(np.asarray([[3]]))): 0.4,
        ("a_0", _grid_key(np.asarray([[4]]))): 0.7,
    }
    selected, changed = select_with_probabilities(
        {"a_0": (attempt1, attempt2)},
        rows,
        probabilities,
        frozenset(),
        mode="any_seed_top2",
    )
    assert np.array_equal(selected["a_0"][0], attempt1)
    assert np.array_equal(selected["a_0"][1], np.asarray([[4]]))
    assert changed == ["a_0"]


def test_probability_selector_respects_astra_protection() -> None:
    attempt1 = np.asarray([[1]])
    attempt2 = np.asarray([[2]])
    rows = {"a_0": [_row([[1]]), _row([[2]]), _row([[3]])]}
    probabilities = {
        ("a_0", _grid_key(np.asarray([[1]]))): 0.1,
        ("a_0", _grid_key(np.asarray([[2]]))): 0.1,
        ("a_0", _grid_key(np.asarray([[3]]))): 0.9,
    }
    selected, changed = select_with_probabilities(
        {"a_0": (attempt1, attempt2)},
        rows,
        probabilities,
        frozenset({"a_0"}),
        mode="open",
    )
    assert np.array_equal(selected["a_0"][1], attempt2)
    assert changed == []


def test_partition_summary_counts_robustness_signals() -> None:
    summary = summarize_partitions(
        [
            {
                "delta_points": 2.5,
                "gained": ["a"],
                "lost": [],
                "replacement_precision": 0.2,
                "changed_outputs": 5,
            },
            {
                "delta_points": 3.0,
                "gained": ["b", "c"],
                "lost": ["d"],
                "replacement_precision": 0.4,
                "changed_outputs": 5,
            },
        ]
    )
    assert summary["mean_delta_points"] == 2.75
    assert summary["max_loss_outputs"] == 1
    assert summary["all_partitions_positive"] is True
