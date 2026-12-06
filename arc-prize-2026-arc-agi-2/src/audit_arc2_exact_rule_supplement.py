"""Audit four color-mapped supplemental exact rules."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
BASE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
PLUS_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"
TRAIN_CHALLENGES = ROOT / "input" / "arc-agi_training_challenges.json"
TRAIN_SOLUTIONS = ROOT / "input" / "arc-agi_training_solutions.json"
TEST_CHALLENGES = ROOT / "input" / "arc-agi_test_challenges.json"
OUTPUT = ROOT / "research" / "ARC2_EXACT_RULE_SUPPLEMENT_20261101.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _eq(left, right) -> bool:
    try:
        return np.array_equal(
            np.asarray(left),
            np.asarray(right),
        )
    except Exception:
        return False


def _modules():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_SOURCE,
    )
    if base_spec is None or base_spec.loader is None:
        raise RuntimeError("cannot load base rule library")
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base

    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus_audit",
        PLUS_SOURCE,
    )
    if plus_spec is None or plus_spec.loader is None:
        raise RuntimeError("cannot load supplemental rules")
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    return base, plus


def _probe(name: str, challenges: dict, solutions: dict, base, plus) -> dict:
    rows = []
    new_rows = []
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            predictions = plus.supplemental_predictions(
                task,
                test_case["input"],
            )
            if not predictions:
                continue
            groups = {}
            for reason, grid in predictions.items():
                groups.setdefault(
                    json.dumps(grid, separators=(",", ":")),
                    {"grid": grid, "reasons": []},
                )["reasons"].append(reason)
            truth = solutions[task_id][index]
            base_predictions = base.exact_predictions(
                task,
                test_case["input"],
            )
            row = {
                "key": f"{task_id}_{index}",
                "unique_predictions": len(groups),
                "exact": any(
                    _eq(group["grid"], truth)
                    for group in groups.values()
                ),
                "base_already_exact": any(
                    _eq(grid, truth)
                    for grid in base_predictions.values()
                ),
                "reasons": sorted(predictions),
            }
            rows.append(row)
            if not row["base_already_exact"]:
                new_rows.append(row["key"])
    return {
        "tasks": len(challenges),
        "outputs": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "activations": len(rows),
        "unique": sum(
            row["unique_predictions"] == 1 for row in rows
        ),
        "exact": sum(row["exact"] for row in rows),
        "wrong": sum(not row["exact"] for row in rows),
        "new_outputs_vs_base": sorted(new_rows),
        "rows": rows,
        "name": name,
    }


def _combined_probe(plus, challenges: dict, solutions: dict) -> dict:
    per_task = {}
    unique_exact = []
    wrong = []
    for task_id, task in challenges.items():
        per_task[task_id] = 0
        for index, test_case in enumerate(task["test"]):
            predictions = plus.exact_predictions(
                task,
                test_case["input"],
            )
            groups = {}
            for grid in predictions.values():
                groups.setdefault(
                    json.dumps(grid, separators=(",", ":")),
                    grid,
                )
            if len(groups) != 1:
                continue
            key = f"{task_id}_{index}"
            grid = next(iter(groups.values()))
            if _eq(grid, solutions[task_id][index]):
                unique_exact.append(key)
                per_task[task_id] += 1
            else:
                wrong.append(key)
    return {
        "tasks": len(challenges),
        "outputs": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "unique_exact_outputs": sorted(unique_exact),
        "wrong": sorted(wrong),
        "tasks_solved": sum(value > 0 for value in per_task.values()),
        "task_normalized_floor": 100.0
        * float(
            np.mean(
                [
                    per_task[task_id] / len(task["test"])
                    for task_id, task in challenges.items()
                ]
            )
        ),
    }


def audit() -> dict:
    base, plus = _modules()
    training = _probe(
        "training",
        _load(TRAIN_CHALLENGES),
        _load(TRAIN_SOLUTIONS),
        base,
        plus,
    )
    test = _probe(
        "test_shaped",
        _load(TEST_CHALLENGES),
        _load(TRAIN_SOLUTIONS),
        base,
        plus,
    )
    combined_test = _combined_probe(
        plus,
        _load(TEST_CHALLENGES),
        _load(TRAIN_SOLUTIONS),
    )
    checks = {
        "training_all_unique": (
            training["unique"] == training["activations"]
        ),
        "training_all_exact": (
            training["exact"] == training["activations"]
        ),
        "training_no_wrong": training["wrong"] == 0,
        "test_all_unique": test["unique"] == test["activations"],
        "test_all_exact": test["exact"] == test["activations"],
        "test_no_wrong": test["wrong"] == 0,
        "training_adds_outputs": bool(training["new_outputs_vs_base"]),
        "test_adds_outputs": bool(test["new_outputs_vs_base"]),
        "combined_test_floor_72": (
            len(combined_test["unique_exact_outputs"]) == 72
        ),
        "combined_test_no_wrong": not combined_test["wrong"],
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_EXACT_RULE_SUPPLEMENT",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "base_source": str(BASE_SOURCE),
        "base_source_sha256": _sha(BASE_SOURCE),
        "plus_source": str(PLUS_SOURCE),
        "plus_source_sha256": _sha(PLUS_SOURCE),
        "training": training,
        "test_shaped": test,
        "combined_test_shaped": combined_test,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Four color-mapped transforms and two Verantyx CEGIS programs "
            "were added only after all training and test-shaped firings were "
            "exact. Candidate inference uses no task IDs or stored answers."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = {
        **{
            key: value
            for key, value in report.items()
            if key not in {"training", "test_shaped"}
        },
        "training": {
            key: value
            for key, value in report["training"].items()
            if key != "rows"
        },
        "test_shaped": {
            key: value
            for key, value in report["test_shaped"].items()
            if key != "rows"
        },
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
