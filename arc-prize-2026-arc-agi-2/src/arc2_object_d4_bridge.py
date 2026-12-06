"""Parallel cache builder for object-level D4 exact programmes."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json

import numpy as np

import exact_rule_library_object_d4


def content_key(task: dict, test_input: list[list[int]]) -> str:
    payload = {
        "train": task["train"],
        "test_input": test_input,
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def solve_task(task: dict) -> dict:
    outputs = []
    for test_case in task["test"]:
        predictions = exact_rule_library_object_d4._object_d4_predictions(
            task,
            test_case["input"],
        )
        groups = {}
        for reason, grid in predictions.items():
            key = json.dumps(grid, separators=(",", ":"))
            groups.setdefault(
                key,
                {"grid": grid, "reasons": []},
            )["reasons"].append(reason)
        accepted = (
            next(iter(groups.values())) if len(groups) == 1 else None
        )
        outputs.append(
            {
                "content_key": content_key(
                    task,
                    test_case["input"],
                ),
                "grid": accepted["grid"] if accepted else None,
                "reasons": accepted["reasons"] if accepted else [],
                "distinct_outputs": len(groups),
            }
        )
    return {"outputs": outputs}


def _worker(task: dict) -> dict:
    return solve_task(task)


def build_cache(
    tasks: dict[str, dict],
    *,
    workers: int = 8,
) -> tuple[dict, dict]:
    ordered = [task for _, task in sorted(tasks.items())]
    with ProcessPoolExecutor(max_workers=max(1, workers)) as executor:
        records = list(executor.map(_worker, ordered))
    cache = {}
    raw_unique = 0
    for record in records:
        for output in record["outputs"]:
            if output["grid"] is None:
                continue
            raw_unique += 1
            if exact_rule_library_object_d4.valid_grid(output["grid"]):
                cache[output["content_key"]] = {
                    "grid": output["grid"],
                    "programs": output["reasons"],
                }
    receipt = {
        "tasks": len(tasks),
        "outputs_with_object_d4": raw_unique,
        "cache_entries": len(cache),
        "settings": {"workers": workers},
    }
    return cache, receipt
