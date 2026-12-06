"""Demonstration-exact rule predictions for lossless duplicate-slot filling."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research" / "public_refresh_20261101" / "trm_source_cd"
sys.path.insert(0, str(SOURCE))

from merge_agreement import exact_predictions, valid_grid


Grid = list[list[int]]
PLACEHOLDER = [[0]]


def unique_exact_rule_prediction(
    task: dict[str, Any],
    test_input: Grid,
) -> tuple[Grid | None, list[str], int]:
    """Return one unambiguous exact rule prediction, reasons and group count."""
    groups: dict[str, dict[str, Any]] = {}
    for reason, grid in exact_predictions(task, test_input).items():
        if reason.startswith("near2:") or not valid_grid(grid):
            continue
        key = json.dumps(grid, separators=(",", ":"))
        group = groups.setdefault(key, {"grid": grid, "reasons": []})
        group["reasons"].append(reason)
    if len(groups) != 1:
        return None, [], len(groups)
    group = next(iter(groups.values()))
    return group["grid"], sorted(group["reasons"]), 1


def apply_safe_rules(
    queries: dict[str, Any],
    submission: dict[str, Any],
    *,
    task_ids: set[str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fill only duplicate, vacant or placeholder attempts with exact rules."""
    updated = deepcopy(submission)
    selected = set(updated) if task_ids is None else set(task_ids)
    diagnostics: dict[str, Any] = {}
    for task_id in sorted(selected):
        if task_id not in queries:
            continue
        task = queries[task_id]
        if len(updated.get(task_id, [])) != len(task["test"]):
            diagnostics[task_id] = {"status": "output_count_mismatch"}
            continue
        for index, test_case in enumerate(task["test"]):
            key = f"{task_id}:{index}"
            row = updated[task_id][index]
            attempt1 = row["attempt_1"]
            attempt2 = row["attempt_2"]
            eligible = (
                attempt1 == attempt2
                or attempt1 == PLACEHOLDER
                or attempt2 == PLACEHOLDER
            )
            if not eligible:
                continue
            try:
                prediction, reasons, groups = unique_exact_rule_prediction(
                    task,
                    test_case["input"],
                )
            except Exception as exc:
                diagnostics[key] = {
                    "status": "rule_error",
                    "error": f"{type(exc).__name__}: {exc}"[:240],
                }
                continue
            if prediction is None:
                if groups:
                    diagnostics[key] = {
                        "status": "ambiguous",
                        "prediction_groups": groups,
                    }
                continue
            if prediction in (attempt1, attempt2):
                diagnostics[key] = {
                    "status": "already_present",
                    "reasons": reasons,
                }
                continue
            row["attempt_2"] = prediction
            diagnostics[key] = {
                "status": "promoted_to_attempt_2",
                "reasons": reasons,
            }

    promoted = sorted(
        key
        for key, info in diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    )
    summary = {
        "activated": promoted,
        "activated_count": len(promoted),
        "rule_errors": sorted(
            key
            for key, info in diagnostics.items()
            if info.get("status") == "rule_error"
        ),
        "ambiguous": sorted(
            key
            for key, info in diagnostics.items()
            if info.get("status") == "ambiguous"
        ),
        "attempt_1_unchanged": all(
            updated[task_id][index]["attempt_1"]
            == submission[task_id][index]["attempt_1"]
            for task_id in selected
            if task_id in updated and task_id in submission
            for index in range(
                min(len(updated[task_id]), len(submission[task_id]))
            )
        ),
    }
    return updated, summary


def submission_from_rules_only(
    challenges: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a diagnostic all-duplicate submission to measure rule coverage."""
    submission = {}
    for task_id, task in challenges.items():
        submission[task_id] = [
            {"attempt_1": test_case["input"], "attempt_2": test_case["input"]}
            for test_case in task["test"]
        ]
    return apply_safe_rules(challenges, submission)
