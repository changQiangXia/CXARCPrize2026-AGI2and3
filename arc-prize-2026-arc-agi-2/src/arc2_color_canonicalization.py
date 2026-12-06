"""Task-wide frequency-ranked color canonicalization for ARC-AGI-2.

The mapping is a permutation of all ten ARC colors. It is derived only from
demonstrations and test inputs, applied identically to every grid in a task,
and inverted after prediction. This keeps the transformation label-free for
the hidden test while preserving the exact output mapping.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from typing import Any, Iterable

import numpy as np


Grid = list[list[int]]
Task = dict[str, Any]


def _iter_grids(task: Task, *, include_outputs: bool = True) -> Iterable[Grid]:
    for pair in task["train"]:
        yield pair["input"]
        if include_outputs:
            yield pair["output"]
    for pair in task["test"]:
        if "input" in pair:
            yield pair["input"]
        if include_outputs and "output" in pair:
            yield pair["output"]


def frequency_color_maps(task: Task) -> tuple[dict[int, int], dict[int, int]]:
    """Return deterministic forward and inverse color permutations.

    Colors are ordered by descending frequency across all available grids in
    the task. Ties retain numeric color order. Counter.most_common() is not
    used because its tie order depends on encounter order.
    """
    counts: Counter[int] = Counter()
    for grid in _iter_grids(task):
        for row in grid:
            counts.update(int(value) for value in row)

    order = sorted(range(10), key=lambda color: (-counts[color], color))
    forward = {source: canonical for canonical, source in enumerate(order)}
    inverse = {canonical: source for source, canonical in forward.items()}
    if set(forward) != set(range(10)) or set(inverse) != set(range(10)):
        raise ValueError("color map must be a permutation of 0..9")
    return forward, inverse


def remap_grid(grid: Grid, mapping: dict[int, int]) -> Grid:
    array = np.asarray(grid)
    if array.ndim != 2 or array.size == 0:
        raise ValueError("ARC grid must be non-empty")
    remapped: Grid = []
    for row in array:
        converted = []
        for value in row:
            color = int(value)
            if color not in mapping:
                raise ValueError(f"color {color} is absent from permutation")
            converted.append(mapping[color])
        remapped.append(converted)
    return remapped


def transform_task(task: Task) -> tuple[Task, dict[str, Any]]:
    forward, inverse = frequency_color_maps(task)
    transformed = deepcopy(task)
    for pair in transformed["train"]:
        pair["input"] = remap_grid(pair["input"], forward)
        pair["output"] = remap_grid(pair["output"], forward)
    for pair in transformed["test"]:
        pair["input"] = remap_grid(pair["input"], forward)
        if "output" in pair:
            pair["output"] = remap_grid(pair["output"], forward)

    evidence = {
        "source_to_canonical": [forward[color] for color in range(10)],
        "canonical_to_source": [inverse[color] for color in range(10)],
        "identity": all(forward[color] == color for color in range(10)),
        "colors": sorted(int(value) for pair in task["train"] for grid in pair.values() for row in grid for value in row)
        + sorted(int(value) for pair in task["test"] for grid in [pair["input"]] for row in grid for value in row),
    }
    # The color list is evidence only; avoid duplicating every grid cell in
    # large task manifests.
    evidence["colors"] = sorted(set(evidence["colors"]))
    return transformed, evidence


def transform_tasks(
    challenges: dict[str, Task],
    task_ids: Iterable[str],
) -> tuple[dict[str, Task], dict[str, Any]]:
    selected = list(task_ids)
    if len(selected) != len(set(selected)):
        raise ValueError("task IDs must be unique")
    transformed: dict[str, Task] = {}
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "method": "task_wide_frequency_ranked_color_permutation",
        "task_count": len(selected),
        "tasks": {},
    }
    for task_id in selected:
        if task_id not in challenges:
            raise KeyError(f"unknown task ID: {task_id}")
        task, evidence = transform_task(challenges[task_id])
        transformed[task_id] = task
        manifest["tasks"][task_id] = {
            "source_to_canonical": evidence["source_to_canonical"],
            "canonical_to_source": evidence["canonical_to_source"],
            "identity": evidence["identity"],
            "colors_present": evidence["colors"],
        }
    manifest["identity_tasks"] = sum(
        int(item["identity"]) for item in manifest["tasks"].values()
    )
    manifest["reordered_tasks"] = len(selected) - manifest["identity_tasks"]
    return transformed, manifest
