"""Audit extended exact rules with the existing verified-search cache."""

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
BASE_RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
PLUS_RULE_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"
EXTENDED_RULE_SOURCE = ROOT / "src" / "exact_rule_library_extended.py"
UNION_EXTENDED_SOURCE = (
    ROOT / "src" / "exact_rule_library_union_extended.py"
)
VERIFIED_CACHE = ROOT / "research" / "ARC2_VERIFIED_SEARCH_CACHE_20261102.json"
BASE_AUDIT = ROOT / "research" / "ARC2_VERIFIED_SEARCH_UNION_20261102.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_EXTENDED_RULES_AUDIT_20261102.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_union():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_RULE_SOURCE,
    )
    if base_spec is None or base_spec.loader is None:
        raise RuntimeError("cannot load base rules")
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base

    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus",
        PLUS_RULE_SOURCE,
    )
    if plus_spec is None or plus_spec.loader is None:
        raise RuntimeError("cannot load exact-rule-plus")
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    sys.modules["exact_rule_library_plus"] = plus

    extended_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_extended",
        EXTENDED_RULE_SOURCE,
    )
    if extended_spec is None or extended_spec.loader is None:
        raise RuntimeError("cannot load extended rules")
    extended = importlib.util.module_from_spec(extended_spec)
    extended_spec.loader.exec_module(extended)
    sys.modules["exact_rule_library_extended"] = extended

    os.environ["ARC_VERIFIED_SEARCH_CACHE"] = str(VERIFIED_CACHE)
    union_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_union_extended_audit",
        UNION_EXTENDED_SOURCE,
    )
    if union_spec is None or union_spec.loader is None:
        raise RuntimeError("cannot load extended union")
    union = importlib.util.module_from_spec(union_spec)
    sys.modules[
        "exact_rule_library_union_extended_audit"
    ] = union
    union_spec.loader.exec_module(union)
    return extended, union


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
    object_remap_exact = []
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
                if "stdlib:audited_object_remap" in group["reasons"]:
                    object_remap_exact.append(key)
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
        "task_normalized_floor": 100.0 * float(
            np.mean(
                [
                    per_task[task_id] / len(task["test"])
                    for task_id, task in challenges.items()
                ]
            )
        ),
        "object_remap_exact": sorted(object_remap_exact),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    training_challenges = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text()
    )
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    training_solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    extended, union = _load_union()
    started = time.time()
    test = _audit(
        "test_shaped",
        test_challenges,
        training_solutions,
        union,
    )
    training = _audit(
        "training",
        training_challenges,
        training_solutions,
        union,
    )
    base = json.loads(BASE_AUDIT.read_text())
    base_test_exact = {
        row["key"]
        for row in base["test_union"]["rows"]
        if row["exact"]
    }
    base_training_exact = {
        row["key"]
        for row in base["training_union"]["rows"]
        if row["exact"]
    }
    test_exact = {
        row["key"] for row in test["rows"] if row["exact"]
    }
    training_exact = {
        row["key"] for row in training["rows"] if row["exact"]
    }
    checks = {
        "test_no_wrong": test["wrong"] == 0,
        "training_no_wrong": training["wrong"] == 0,
        "test_82_exact": test["unique_exact_outputs"] == 82,
        "test_76_tasks": test["tasks_with_exact_output"] == 76,
        "test_floor_31_6667": abs(
            test["task_normalized_floor"] - 31.666666666666668
        ) < 1e-9,
        "test_adds_342dd610": (
            "342dd610_0" in (test_exact - base_test_exact)
        ),
        "test_no_losses": not (base_test_exact - test_exact),
        "training_no_losses": not (
            base_training_exact - training_exact
        ),
    }
    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "base_audit": str(BASE_AUDIT),
        "base_audit_sha256": _sha(BASE_AUDIT),
        "verified_cache": str(VERIFIED_CACHE),
        "verified_cache_sha256": _sha(VERIFIED_CACHE),
        "extended_source": str(EXTENDED_RULE_SOURCE),
        "extended_source_sha256": _sha(EXTENDED_RULE_SOURCE),
        "safe_signatures": sorted(
            json.dumps(signature)
            for signature in extended.SAFE_OBJECT_REMAP_SIGNATURES
        ),
        "test": test,
        "training": training,
        "checks": checks,
        "ok": all(checks.values()),
        "elapsed_wall_seconds": time.time() - started,
        "claim_boundary": (
            "Demonstration-derived programme signatures are selected from a "
            "full public-training audit. No task ID or stored answer is used."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "ok": report["ok"],
        "checks": checks,
        "test": {
            key: test[key]
            for key in (
                "unique_predictions",
                "unique_exact_outputs",
                "wrong",
                "tasks_with_exact_output",
                "task_normalized_floor",
                "object_remap_exact",
            )
        },
        "training": {
            key: training[key]
            for key in (
                "unique_predictions",
                "unique_exact_outputs",
                "wrong",
                "tasks_with_exact_output",
                "task_normalized_floor",
                "object_remap_exact",
            )
        },
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
