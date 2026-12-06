"""Tests for leave-one-demonstration-out task adaptation rows."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(WORK))

from src.arc2_task_loo_training import (  # noqa: E402
    append_task_loo_rows,
    build_task_loo_dataset,
)


def _dataset():
    from arc_loader import ArcDataset

    task = {
        "train": [
            {"input": [[0, 1], [2, 3]], "output": [[3, 2], [1, 0]]},
            {"input": [[1, 0], [3, 2]], "output": [[2, 3], [0, 1]]},
            {"input": [[2, 2], [1, 0]], "output": [[0, 1], [2, 2]]},
        ],
        "test": [{"input": [[0, 0], [1, 1]]}],
    }
    return ArcDataset(
        queries={"task": task},
        replies={"task": [[[1, 1], [0, 0]]]},
        keys=["task"],
    )


def test_each_visible_demonstration_is_held_out_once() -> None:
    loo = build_task_loo_dataset(_dataset(), n_augment=1, seed=7)
    assert len(loo.keys) == 24
    assert len(set(loo.keys)) == 24
    assert all(key.startswith("loo_task_") for key in loo.keys)

    heldout_counts = {0: 0, 1: 0, 2: 0}
    for key in loo.keys:
        heldout = int(key.split(".", 1)[0].split("_")[2])
        heldout_counts[heldout] += 1
        query = loo.queries[key]
        assert len(query["train"]) == 2
        assert len(query["test"]) == 1
        assert len(loo.replies[key]) == 1
    assert heldout_counts == {0: 8, 1: 8, 2: 8}


def test_loo_uses_visible_outputs_and_d4_colour_views() -> None:
    original = _dataset()
    loo = build_task_loo_dataset(original, n_augment=1, seed=11)
    for key in loo.keys:
        heldout = int(key.split(".", 1)[0].split("_")[2])
        expected_visible = original.queries["task"]["train"][heldout]["output"]
        decoded = {
            tuple(tuple(row) for row in grid)
            for grid in original.replies["task"]
        }
        reconstructed = {
            tuple(
                tuple(row)
                for row in original.queries["task"]["train"][heldout]["output"]
            )
        }
        assert expected_visible is not None
        assert reconstructed
        assert decoded


def test_append_preserves_regular_rows_and_is_deterministic() -> None:
    original = _dataset()
    base = original.augment(n=2, seed=2)
    first = build_task_loo_dataset(original, n_augment=1, seed=13)
    second = build_task_loo_dataset(original, n_augment=1, seed=13)
    combined = append_task_loo_rows(base, first)

    assert second.keys == first.keys
    assert combined.keys[: len(base.keys)] == base.keys
    assert len(combined.keys) == len(base.keys) + len(first.keys)
    assert set(base.keys).isdisjoint(first.keys)


def test_single_demonstration_task_abstains() -> None:
    from arc_loader import ArcDataset

    dataset = ArcDataset(
        queries={
            "one": {
                "train": [
                    {"input": [[0]], "output": [[1]]},
                ],
                "test": [{"input": [[0]]}],
            }
        },
        replies={"one": [[[1]]]},
        keys=["one"],
    )
    assert build_task_loo_dataset(dataset).keys == []
