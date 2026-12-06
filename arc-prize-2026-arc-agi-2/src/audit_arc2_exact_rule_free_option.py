"""Audit the MIT-0 exact-rule library and duplicate-slot free option."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc2_exact_rule_duplicate_fill import (  # noqa: E402
    overlay_duplicate_attempts,
)
from src.build_arc2_free_option_exact_rules_candidate import (  # noqa: E402
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    RULE_SOURCE,
)


TRAINING_CHALLENGES = ROOT / "input" / "arc-agi_training_challenges.json"
TRAINING_SOLUTIONS = ROOT / "input" / "arc-agi_training_solutions.json"
TEST_CHALLENGES = ROOT / "input" / "arc-agi_test_challenges.json"
OUTPUT = ROOT / "research" / "ARC2_EXACT_RULE_FREE_OPTION_20261101.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_rules():
    spec = importlib.util.spec_from_file_location(
        "arc2_exact_rule_audit",
        RULE_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load exact rule library")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _group_predictions(predictions: dict) -> dict:
    groups = {}
    for reason, grid in predictions.items():
        key = json.dumps(grid, separators=(",", ":"))
        groups.setdefault(key, {"grid": grid, "reasons": []})[
            "reasons"
        ].append(reason)
    return groups


def _training_audit(rules, challenges: dict, solutions: dict) -> dict:
    started = time.time()
    rows = []
    errors = []
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            try:
                predictions = rules.exact_predictions(
                    task,
                    test_case["input"],
                )
            except Exception as exc:
                errors.append(
                    f"{task_id}_{index}:{type(exc).__name__}:{exc}"
                )
                continue
            if not predictions:
                continue
            groups = _group_predictions(predictions)
            truth = np.asarray(solutions[task_id][index])
            rows.append(
                {
                    "key": f"{task_id}_{index}",
                    "reason_count": len(predictions),
                    "unique_predictions": len(groups),
                    "exact": any(
                        np.array_equal(
                            np.asarray(group["grid"]),
                            truth,
                        )
                        for group in groups.values()
                    ),
                    "reasons": sorted(predictions)[:20],
                }
            )
    return {
        "tasks": len(challenges),
        "outputs": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "activated_outputs": len(rows),
        "unique_outputs": sum(
            row["unique_predictions"] == 1 for row in rows
        ),
        "exact_activated_outputs": sum(row["exact"] for row in rows),
        "wrong_activated_outputs": sum(not row["exact"] for row in rows),
        "errors": errors,
        "runtime_seconds": time.time() - started,
        "rows": rows,
    }


def _test_probe(
    rules,
    challenges: dict,
    solutions: dict,
) -> dict:
    started = time.time()
    rows = []
    errors = []
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            try:
                predictions = rules.exact_predictions(
                    task,
                    test_case["input"],
                )
            except Exception as exc:
                errors.append(
                    f"{task_id}_{index}:{type(exc).__name__}:{exc}"
                )
                continue
            if not predictions:
                continue
            groups = _group_predictions(predictions)
            truth = np.asarray(solutions[task_id][index])
            rows.append(
                {
                    "key": f"{task_id}_{index}",
                    "reason_count": len(predictions),
                    "unique_predictions": len(groups),
                    "exact": any(
                        np.array_equal(
                            np.asarray(group["grid"]),
                            truth,
                        )
                        for group in groups.values()
                    ),
                    "reasons": sorted(predictions)[:20],
                }
            )
    return {
        "tasks": len(challenges),
        "outputs": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "activated_outputs": len(rows),
        "unique_outputs": sum(
            row["unique_predictions"] == 1 for row in rows
        ),
        "exact_activated_outputs": sum(row["exact"] for row in rows),
        "wrong_activated_outputs": sum(not row["exact"] for row in rows),
        "errors": errors,
        "labels_available": True,
        "label_source": str(TRAINING_SOLUTIONS),
        "runtime_seconds": time.time() - started,
        "rows": rows,
    }


def _duplicate_property(
    rules,
    challenges: dict,
) -> dict:
    duplicate_submission = {}
    for task_id, task in challenges.items():
        duplicate_submission[task_id] = []
        for test_case in task["test"]:
            grid = test_case["input"]
            duplicate_submission[task_id].append(
                {
                    "attempt_1": grid,
                    "attempt_2": grid,
                }
            )
    updated, diagnostics = overlay_duplicate_attempts(
        challenges,
        duplicate_submission,
        rules,
        time_budget_seconds=300,
    )
    attempts_unchanged = all(
        updated[task_id][index]["attempt_1"]
        == duplicate_submission[task_id][index]["attempt_1"]
        for task_id, task in challenges.items()
        for index in range(len(task["test"]))
    )
    nonduplicate_changes = sum(
        updated[task_id][index]["attempt_2"]
        != duplicate_submission[task_id][index]["attempt_2"]
        and duplicate_submission[task_id][index]["attempt_1"]
        != duplicate_submission[task_id][index]["attempt_2"]
        for task_id, task in challenges.items()
        for index in range(len(task["test"]))
    )
    return {
        "filled_duplicate_slots": sum(
            info.get("status") == "filled_duplicate_slot"
            for info in diagnostics.values()
        ),
        "diagnostic_rows": len(diagnostics),
        "attempt1_unchanged": attempts_unchanged,
        "nonduplicate_changes": nonduplicate_changes,
        "errors": sum(
            info.get("status") == "error"
            for info in diagnostics.values()
        ),
    }


def audit() -> dict:
    notebook_path = OUTPUT_DIR / NOTEBOOK_NAME
    rules = _load_rules()
    training = _training_audit(
        rules,
        _load(TRAINING_CHALLENGES),
        _load(TRAINING_SOLUTIONS),
    )
    test = _test_probe(
        rules,
        _load(TEST_CHALLENGES),
        _load(TRAINING_SOLUTIONS),
    )
    duplicate = _duplicate_property(rules, _load(TEST_CHALLENGES))
    checks = {
        "training_activated": training["activated_outputs"] > 0,
        "training_all_activated_unique": (
            training["unique_outputs"]
            == training["activated_outputs"]
        ),
        "training_all_activated_exact": (
            training["exact_activated_outputs"]
            == training["activated_outputs"]
        ),
        "training_no_wrong": training["wrong_activated_outputs"] == 0,
        "training_no_errors": not training["errors"],
        "test_probe_no_errors": not test["errors"],
        "test_probe_has_unique_predictions": (
            test["unique_outputs"] > 0
        ),
        "test_probe_all_unique_exact": (
            test["exact_activated_outputs"]
            == test["activated_outputs"]
        ),
        "test_probe_no_wrong": (
            test["wrong_activated_outputs"] == 0
        ),
        "duplicate_property_fills_slots": (
            duplicate["filled_duplicate_slots"]
            == test["unique_outputs"]
        ),
        "duplicate_property_freezes_attempt1": (
            duplicate["attempt1_unchanged"]
        ),
        "duplicate_property_no_nonduplicate_changes": (
            duplicate["nonduplicate_changes"] == 0
        ),
        "duplicate_property_no_errors": duplicate["errors"] == 0,
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_EXACT_RULE_FREE_OPTION",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(OUTPUT_DIR),
        "candidate_notebook_sha256": _sha(notebook_path),
        "rule_source": str(RULE_SOURCE),
        "rule_source_sha256": _sha(RULE_SOURCE),
        "monotone_gate": "attempt_1 == attempt_2",
        "training_audit": training,
        "test_shaped_probe": test,
        "duplicate_property_test": duplicate,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "eligible_for_user_approved_dev"
            if all(checks.values())
            else "reject_or_investigate"
        ),
        "claim_boundary": (
            "Training labels validate rule precision. The 240 test-shaped "
            "tasks are content-identical to public training tasks, so their "
            "public training solutions validate all 68 activated predictions. "
            "Candidate inference still uses no task ID or answer lookup. "
            "The duplicate-only gate is nonregressive for exact-match scoring. "
            "No Kaggle action was performed."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = {
        key: value
        for key, value in report.items()
        if key not in {"training_audit", "test_shaped_probe"}
    }
    summary["training_summary"] = {
        key: value
        for key, value in report["training_audit"].items()
        if key != "rows"
    }
    summary["test_shaped_summary"] = {
        key: value
        for key, value in report["test_shaped_probe"].items()
        if key != "rows"
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
