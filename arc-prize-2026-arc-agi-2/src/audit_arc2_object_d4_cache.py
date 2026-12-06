"""Parallel test/training audit for object-level D4 programmes."""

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
VERIFIED_UNION_SOURCE = ROOT / "src" / "exact_rule_library_union.py"
OBJECT_SOURCE = ROOT / "src" / "exact_rule_library_object_d4.py"
BRIDGE_SOURCE = ROOT / "src" / "arc2_object_d4_bridge.py"
UNION_SOURCE = (
    ROOT / "src" / "exact_rule_library_union_object_d4_cache.py"
)
VERIFIED_CACHE = ROOT / "research" / "ARC2_VERIFIED_SEARCH_CACHE_20261102.json"
BASE_AUDIT = ROOT / "research" / "ARC2_EXTENDED_RULES_AUDIT_20261102.json"
DEFAULT_CACHE = ROOT / "research" / "ARC2_OBJECT_D4_CACHE_20261102.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_OBJECT_D4_AUDIT_20261102.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _modules():
    _load("exact_rule_library", BASE_SOURCE)
    _load("exact_rule_library_plus", PLUS_SOURCE)
    _load("exact_rule_library_union", VERIFIED_UNION_SOURCE)
    _load("exact_rule_library_object_d4", OBJECT_SOURCE)
    bridge = _load("arc2_object_d4_bridge", BRIDGE_SOURCE)
    os.environ["ARC_VERIFIED_SEARCH_CACHE"] = str(VERIFIED_CACHE)
    union = _load(
        "exact_rule_library_union_object_d4_cache",
        UNION_SOURCE,
    )
    return bridge, union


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
            if any(
                reason.startswith("object_d4:")
                for reason in group["reasons"]
            ):
                object_hits.append({
                    "key": key,
                    "exact": exact,
                    "reasons": sorted(group["reasons"]),
                })
            rows.append({
                "key": key,
                "exact": exact,
                "reasons": sorted(group["reasons"]),
            })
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
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--suite",
        choices=("test", "training", "both"),
        default="test",
    )
    args = parser.parse_args()
    training = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text()
    )
    test = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    bridge, union = _modules()
    started = time.time()
    cache = {}
    receipts = {}
    test_audit = None
    training_audit = None
    if args.suite in ("test", "both"):
        part, receipt = bridge.build_cache(test, workers=args.workers)
        cache.update(part)
        receipts["test"] = receipt
    if args.suite in ("training", "both"):
        part, receipt = bridge.build_cache(training, workers=args.workers)
        cache.update(part)
        receipts["training"] = receipt
    args.cache.parent.mkdir(parents=True, exist_ok=True)
    args.cache.write_text(
        json.dumps(cache, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.environ["ARC_OBJECT_D4_CACHE"] = str(args.cache)
    union._CACHE = None
    union._CACHE_PATH = None
    if args.suite in ("test", "both"):
        test_audit = _audit("test_shaped", test, solutions, union)
    if args.suite in ("training", "both"):
        training_audit = _audit(
            "training",
            training,
            solutions,
            union,
        )
    base = json.loads(BASE_AUDIT.read_text())
    base_test = {
        row["key"] for row in base["test"]["rows"] if row["exact"]
    }
    base_training = {
        row["key"] for row in base["training"]["rows"] if row["exact"]
    }
    test_exact = (
        {row["key"] for row in test_audit["rows"] if row["exact"]}
        if test_audit is not None
        else set()
    )
    training_exact = (
        {
            row["key"]
            for row in training_audit["rows"]
            if row["exact"]
        }
        if training_audit is not None
        else set()
    )
    checks = {}
    if test_audit is not None:
        checks.update({
            "test_no_wrong": test_audit["wrong"] == 0,
            "test_no_losses": not (base_test - test_exact),
            "test_adds_exact_output": bool(test_exact - base_test),
        })
    if training_audit is not None:
        checks.update({
            "training_no_wrong": training_audit["wrong"] == 0,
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
        "object_source_sha256": _sha(OBJECT_SOURCE),
        "bridge_source_sha256": _sha(BRIDGE_SOURCE),
        "cache": str(args.cache),
        "cache_sha256": _sha(args.cache),
        "receipts": receipts,
        "test": test_audit,
        "training": training_audit,
        "gains_vs_current_test": (
            sorted(test_exact - base_test) if test_audit else []
        ),
        "losses_vs_current_test": (
            sorted(base_test - test_exact) if test_audit else []
        ),
        "gains_vs_current_training": (
            sorted(training_exact - base_training)
            if training_audit else []
        ),
        "losses_vs_current_training": (
            sorted(base_training - training_exact)
            if training_audit else []
        ),
        "checks": checks,
        "promising": all(checks.values()),
        "elapsed_wall_seconds": time.time() - started,
        "claim_boundary": (
            "Object programmes are inferred from demonstrations only. "
            "Labels score unique outputs after generation. No Kaggle action."
        ),
    }
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = {
        "output": str(args.output),
        "promising": report["promising"],
        "checks": checks,
        "receipts": receipts,
        "gains_test": report["gains_vs_current_test"],
        "losses_test": report["losses_vs_current_test"],
    }
    if test_audit:
        summary["test"] = {
            key: test_audit[key]
            for key in (
                "unique_exact_outputs",
                "wrong",
                "tasks_with_exact_output",
                "task_normalized_floor",
                "object_d4_hits",
            )
        }
    if training_audit:
        summary["training"] = {
            key: training_audit[key]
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
