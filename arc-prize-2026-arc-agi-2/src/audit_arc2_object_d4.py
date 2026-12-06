"""Audit object-level D4/translate/recolour programmes."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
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
OBJECT_SOURCE = ROOT / "src" / "exact_rule_library_object_d4.py"
UNION_SOURCE = ROOT / "src" / "exact_rule_library_union_object_d4.py"
VERIFIED_CACHE = ROOT / "research" / "ARC2_VERIFIED_SEARCH_CACHE_20261102.json"
BASE_AUDIT = ROOT / "research" / "ARC2_EXTENDED_RULES_AUDIT_20261102.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_OBJECT_D4_AUDIT_20261102.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_union():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_SOURCE,
    )
    if base_spec is None or base_spec.loader is None:
        raise RuntimeError("cannot load base rules")
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base

    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus",
        PLUS_SOURCE,
    )
    if plus_spec is None or plus_spec.loader is None:
        raise RuntimeError("cannot load exact-rule-plus")
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    sys.modules["exact_rule_library_plus"] = plus

    object_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_object_d4",
        OBJECT_SOURCE,
    )
    if object_spec is None or object_spec.loader is None:
        raise RuntimeError("cannot load object-D4 rules")
    object_rules = importlib.util.module_from_spec(object_spec)
    object_spec.loader.exec_module(object_rules)
    sys.modules["exact_rule_library_object_d4"] = object_rules

    os.environ["ARC_VERIFIED_SEARCH_CACHE"] = str(VERIFIED_CACHE)
    union_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_union_object_d4",
        UNION_SOURCE,
    )
    if union_spec is None or union_spec.loader is None:
        raise RuntimeError("cannot load object-D4 union")
    union = importlib.util.module_from_spec(union_spec)
    sys.modules["exact_rule_library_union_object_d4"] = union
    union_spec.loader.exec_module(union)
    return object_rules, union


def _equals(left, right) -> bool:
    try:
        return np.array_equal(
            np.asarray(left, dtype=int),
            np.asarray(right, dtype=int),
        )
    except Exception:
        return False


def _audit(name: str, challenges: dict, solutions: dict, union) -> dict:
    rows = []
    per_task = {task_id: 0 for task_id in challenges}
    object_hits = []
    started = time.time()
    for task_id, task in sorted(challenges.items()):
        for index, test_case in enumerate(task["test"]):
            predictions = union.exact_predictions(
                task,
                test_case["input"],
            )
            groups = {}
            for reason, grid in predictions.items():
                groups.setdefault(
                    json.dumps(grid, separators=(",", ":")),
                    {"grid": grid, "reasons": []},
                )["reasons"].append(reason)
            if len(groups) != 1:
                continue
            group = next(iter(groups.values()))
            exact = _equals(group["grid"], solutions[task_id][index])
            key = f"{task_id}_{index}"
            if exact:
                per_task[task_id] += 1
            if any(reason.startswith("object_d4:") for reason in group["reasons"]):
                object_hits.append(
                    {
                        "key": key,
                        "exact": exact,
                        "reasons": sorted(group["reasons"]),
                    }
                )
            rows.append(
                {
                    "key": key,
                    "exact": exact,
                    "reasons": sorted(group["reasons"]),
                }
            )
    return {
        "name": name,
        "tasks": len(challenges),
        "outputs": sum(len(task["test"]) for task in challenges.values()),
        "unique_predictions": len(rows),
        "unique_exact_outputs": sum(row["exact"] for row in rows),
        "wrong": sum(not row["exact"] for row in rows),
        "wrong_rows": sorted(
            row["key"] for row in rows if not row["exact"]
        ),
        "tasks_with_exact_output": sum(
            value > 0 for value in per_task.values()
        ),
        "task_normalized_floor": 100.0 * float(np.mean([
            per_task[task_id] / len(task["test"])
            for task_id, task in challenges.items()
        ])),
        "object_d4_hits": object_hits,
        "elapsed_seconds": time.time() - started,
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--suite",
        choices=("test", "training", "both"),
        default="both",
    )
    args = parser.parse_args()
    training_challenges = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text()
    )
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    object_rules, union = _load_union()
    test = (
        _audit("test_shaped", test_challenges, solutions, union)
        if args.suite in ("test", "both")
        else None
    )
    training = (
        _audit("training", training_challenges, solutions, union)
        if args.suite in ("training", "both")
        else None
    )
    base = json.loads(BASE_AUDIT.read_text())
    base_test = {
        row["key"] for row in base["test"]["rows"] if row["exact"]
    }
    base_training = {
        row["key"] for row in base["training"]["rows"] if row["exact"]
    }
    test_exact = (
        {row["key"] for row in test["rows"] if row["exact"]}
        if test is not None
        else set()
    )
    training_exact = (
        {row["key"] for row in training["rows"] if row["exact"]}
        if training is not None
        else set()
    )
    checks = {}
    if test is not None:
        checks.update({
            "test_no_wrong": test["wrong"] == 0,
            "test_no_losses": not (base_test - test_exact),
            "test_adds_exact_output": bool(test_exact - base_test),
        })
    if training is not None:
        checks.update({
            "training_no_wrong": training["wrong"] == 0,
            "training_no_losses": not (
                base_training - training_exact
            ),
        })
    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "source": str(OBJECT_SOURCE),
        "source_sha256": _sha(OBJECT_SOURCE),
        "verified_cache_sha256": _sha(VERIFIED_CACHE),
        "base_audit_sha256": _sha(BASE_AUDIT),
        "test": test,
        "training": training,
        "gains_vs_current_test": (
            sorted(test_exact - base_test) if test is not None else []
        ),
        "losses_vs_current_test": (
            sorted(base_test - test_exact) if test is not None else []
        ),
        "gains_vs_current_training": sorted(
            training_exact - base_training
        ) if training is not None else [],
        "losses_vs_current_training": sorted(
            base_training - training_exact
        ) if training is not None else [],
        "checks": checks,
        "promising": all(checks.values()),
        "claim_boundary": (
            "Object transformations are inferred from demonstrations only. "
            "Labels score unique outputs after generation. No Kaggle action."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = {
        "output": str(args.output),
        "promising": report["promising"],
        "checks": checks,
        "gains_test": report["gains_vs_current_test"],
        "losses_test": report["losses_vs_current_test"],
    }
    if test is not None:
        summary["test"] = {
            key: test[key]
            for key in (
                "unique_exact_outputs",
                "wrong",
                "tasks_with_exact_output",
                "task_normalized_floor",
                "object_d4_hits",
            )
        }
    if training is not None:
        summary["training"] = {
            key: training[key]
            for key in (
                "unique_exact_outputs",
                "wrong",
                "tasks_with_exact_output",
                "task_normalized_floor",
                "object_d4_hits",
            )
        }
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
