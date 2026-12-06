"""Overlay unique demonstration-exact rule outputs into attempt 2.

This is the aggressive companion to the duplicate-only free option.  It never
changes attempt 1 and it applies only when every firing exact rule produces
the same grid.
"""

from __future__ import annotations

from copy import deepcopy
import json
import time
from typing import Any


def _prediction_groups(predictions: dict[str, list[list[int]]]) -> dict:
    groups: dict[str, dict[str, Any]] = {}
    for reason, grid in predictions.items():
        key = json.dumps(grid, separators=(",", ":"))
        group = groups.setdefault(key, {"grid": grid, "reasons": []})
        group["reasons"].append(reason)
    return groups


def overlay_unique_rules(
    tasks: dict[str, dict],
    submission: dict[str, list[dict]],
    rule_library: Any,
    *,
    time_budget_seconds: float = 180.0,
) -> tuple[dict[str, list[dict]], dict[str, dict]]:
    """Replace attempt 2 with a unique exact-rule grid, never attempt 1."""
    updated = deepcopy(submission)
    diagnostics: dict[str, dict] = {}
    started = time.monotonic()
    if set(tasks) != set(submission):
        raise ValueError("task IDs do not match submission")

    for task_id, task in tasks.items():
        rows = submission[task_id]
        if len(rows) != len(task["test"]):
            raise ValueError(f"wrong output count for {task_id}")
        for index, test_case in enumerate(task["test"]):
            key = f"{task_id}:{index}"
            if time.monotonic() - started >= time_budget_seconds:
                diagnostics[key] = {
                    "status": "time_budget_exhausted",
                }
                continue
            try:
                predictions = rule_library.exact_predictions(
                    task,
                    test_case["input"],
                )
            except Exception as exc:
                diagnostics[key] = {
                    "status": "error",
                    "reason": f"{type(exc).__name__}: {str(exc)[:160]}",
                }
                continue
            if not predictions:
                continue
            groups = _prediction_groups(predictions)
            if len(groups) != 1:
                diagnostics[key] = {
                    "status": "ambiguous",
                    "unique_predictions": len(groups),
                    "reason_count": len(predictions),
                }
                continue
            group = next(iter(groups.values()))
            grid = group["grid"]
            if not rule_library.valid_grid(grid):
                diagnostics[key] = {
                    "status": "invalid_grid",
                    "reasons": group["reasons"],
                }
                continue
            row = submission[task_id][index]
            if grid == row["attempt_1"]:
                diagnostics[key] = {
                    "status": "already_attempt_1",
                    "reasons": group["reasons"],
                }
                continue
            updated[task_id][index]["attempt_2"] = deepcopy(grid)
            diagnostics[key] = {
                "status": "attempt2_replaced",
                "reasons": group["reasons"],
            }
    return updated, diagnostics
