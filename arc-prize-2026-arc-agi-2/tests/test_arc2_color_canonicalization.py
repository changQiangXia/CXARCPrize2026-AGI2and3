from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.arc2_color_canonicalization import (
    frequency_color_maps,
    remap_grid,
    transform_task,
    transform_tasks,
)


ROOT = Path(__file__).resolve().parents[1]


def _task() -> dict:
    return {
        "train": [
            {
                "input": [[0, 0, 4], [2, 0, 4]],
                "output": [[0, 0], [2, 4]],
            }
        ],
        "test": [{"input": [[0, 4, 4], [2, 0, 4]]}],
    }


def test_frequency_map_is_a_deterministic_permutation() -> None:
    forward, inverse = frequency_color_maps(_task())
    assert sorted(forward) == list(range(10))
    assert sorted(inverse) == list(range(10))
    assert all(inverse[forward[color]] == color for color in range(10))
    assert forward[0] == 0
    assert forward[4] == 1
    assert forward[2] == 2


def test_every_grid_round_trips_exactly_on_public_evaluation() -> None:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    for task in challenges.values():
        transformed, evidence = transform_task(task)
        forward = dict(enumerate(evidence["source_to_canonical"]))
        inverse = dict(enumerate(evidence["canonical_to_source"]))
        for source_pair, transformed_pair in zip(
            task["train"], transformed["train"]
        ):
            assert remap_grid(transformed_pair["input"], inverse) == source_pair[
                "input"
            ]
            assert remap_grid(transformed_pair["output"], inverse) == source_pair[
                "output"
            ]
            assert remap_grid(source_pair["input"], forward) == transformed_pair[
                "input"
            ]
        for source_pair, transformed_pair in zip(
            task["test"], transformed["test"]
        ):
            assert remap_grid(transformed_pair["input"], inverse) == source_pair[
                "input"
            ]


def test_subset_manifest_records_identity_and_reorder_counts() -> None:
    challenges = {
        "reordered": _task(),
        "identity": {
            "train": [
                {
                    "input": [[0, 0], [1, 1]],
                    "output": [[0, 1], [0, 1]],
                }
            ],
            "test": [{"input": [[0, 1], [0, 1]]}],
        },
    }
    transformed, manifest = transform_tasks(challenges, ["reordered", "identity"])
    assert set(transformed) == set(challenges)
    assert manifest["task_count"] == 2
    assert manifest["identity_tasks"] == 1
    assert manifest["reordered_tasks"] == 1


def test_remap_accepts_numpy_candidate() -> None:
    mapping = {color: color for color in range(10)}
    array = np.asarray([[1, 2], [3, 4]], dtype=int)
    assert remap_grid(array, mapping) == [[1, 2], [3, 4]]
