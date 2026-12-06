"""Build and audit the exact-rule plus verified-search union.

The public verified-search notebook is executed only as local, read-only
software. Its predictions are keyed by task demonstrations plus test input,
never by task ID. Public labels are opened after predictions are generated and
are used solely for this audit.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
import types
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
VERIFIED_NOTEBOOK = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "verified_search"
    / "rc-arc2-cpu-verified-search.ipynb"
)
EXPECTED_NOTEBOOK_SHA256 = (
    "9fb0dab7875aa2744e5c51c4052614354e1dad1db8c158956b2038278c285239"
)
BASE_RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
PLUS_RULE_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"
BRIDGE_SOURCE = ROOT / "src" / "arc2_verified_search_bridge.py"
UNION_SOURCE = ROOT / "src" / "exact_rule_library_union.py"

DEFAULT_CACHE = (
    ROOT / "research" / "ARC2_VERIFIED_SEARCH_CACHE_20261102.json"
)
DEFAULT_REPORT = (
    ROOT / "research" / "ARC2_VERIFIED_SEARCH_UNION_20261102.json"
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _module_source(notebook: dict[str, Any], filename: str) -> str:
    prefix = f"%%writefile /kaggle/working/{filename}"
    matches = [
        _source(cell)
        for cell in notebook["cells"]
        if _source(cell).startswith(prefix)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {filename} cell, found {len(matches)}"
        )
    return matches[0].partition("\n")[2]


def _load_named(source: str, name: str) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__file__ = f"<audit:{name}>"
    sys.modules[name] = module
    exec(compile(source, f"<{name}>", "exec"), module.__dict__)
    return module


def _load_rule_modules():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_RULE_SOURCE,
    )
    if base_spec is None or base_spec.loader is None:
        raise RuntimeError("cannot load base exact-rule module")
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base

    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus",
        PLUS_RULE_SOURCE,
    )
    if plus_spec is None or plus_spec.loader is None:
        raise RuntimeError("cannot load exact-rule-plus module")
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    sys.modules["exact_rule_library_plus"] = plus
    return base, plus


def _load_verified_modules() -> types.ModuleType:
    notebook = json.loads(
        VERIFIED_NOTEBOOK.read_text(encoding="utf-8")
    )
    _load_named(
        _module_source(notebook, "primitives2.py"),
        "primitives2",
    )
    return _load_named(
        _module_source(notebook, "solver.py"),
        "verified_solver",
    )


def _load_bridge():
    _load_verified_modules()
    module_name = "arc2_verified_search_bridge_audit"
    spec = importlib.util.spec_from_file_location(
        module_name,
        BRIDGE_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load verified-search bridge")
    bridge = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = bridge
    spec.loader.exec_module(bridge)
    return bridge


def _load_union(cache_path: Path):
    os.environ["ARC_VERIFIED_SEARCH_CACHE"] = str(cache_path)
    module_name = "exact_rule_library_union_audit"
    spec = importlib.util.spec_from_file_location(
        module_name,
        UNION_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load exact-rule union")
    union = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = union
    spec.loader.exec_module(union)
    return union


def _eq(left: object, right: object) -> bool:
    try:
        return np.array_equal(np.asarray(left), np.asarray(right))
    except Exception:
        return False


def _grid_groups(predictions: dict[str, list[list[int]]]) -> dict:
    groups = {}
    for reason, grid in predictions.items():
        key = json.dumps(grid, separators=(",", ":"))
        groups.setdefault(
            key,
            {"grid": grid, "reasons": []},
        )["reasons"].append(reason)
    return groups


def _audit_predictions(challenges: dict, solutions: dict, union) -> dict:
    rows = []
    per_task = {task_id: 0 for task_id in challenges}
    for task_id, task in sorted(challenges.items()):
        for index, test_case in enumerate(task["test"]):
            predictions = union.exact_predictions(
                task,
                test_case["input"],
            )
            groups = _grid_groups(predictions)
            if len(groups) != 1:
                continue
            group = next(iter(groups.values()))
            exact = _eq(group["grid"], solutions[task_id][index])
            if exact:
                per_task[task_id] += 1
            rows.append(
                {
                    "key": f"{task_id}_{index}",
                    "exact": exact,
                    "reasons": sorted(group["reasons"]),
                    "verified_search_included": any(
                        reason.startswith("verified_search:")
                        for reason in group["reasons"]
                    ),
                }
            )
    task_normalized_floor = 100.0 * float(
        np.mean(
            [
                per_task[task_id] / len(task["test"])
                for task_id, task in challenges.items()
            ]
        )
    )
    exact_rows = [row for row in rows if row["exact"]]
    return {
        "tasks": len(challenges),
        "outputs": sum(len(task["test"]) for task in challenges.values()),
        "unique_predictions": len(rows),
        "unique_exact_outputs": len(exact_rows),
        "wrong": len(rows) - len(exact_rows),
        "tasks_with_exact_output": sum(
            count > 0 for count in per_task.values()
        ),
        "task_normalized_floor": task_normalized_floor,
        "verified_search_unique_exact_outputs": sorted(
            row["key"]
            for row in exact_rows
            if row["verified_search_included"]
        ),
        "wrong_rows": sorted(
            row["key"] for row in rows if not row["exact"]
        ),
        "wrong_verified_search_rows": sorted(
            row["key"]
            for row in rows
            if not row["exact"] and row["verified_search_included"]
        ),
        "rows": rows,
    }


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def audit(
    *,
    cache_path: Path,
    report_path: Path,
    workers: int,
    depth: int,
    time_limit: float,
    max_states: int,
    beam: int,
) -> dict:
    notebook_sha256 = _sha(VERIFIED_NOTEBOOK)
    if notebook_sha256 != EXPECTED_NOTEBOOK_SHA256:
        raise RuntimeError(
            "public verified-search notebook changed: "
            f"{notebook_sha256} != {EXPECTED_NOTEBOOK_SHA256}"
        )

    bridge = _load_bridge()
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    training_challenges = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    training_solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text(
            encoding="utf-8"
        )
    )

    started = time.time()
    print(
        f"[verified-search] test-shaped search: {len(test_challenges)} tasks",
        flush=True,
    )
    test_cache, test_receipt = bridge.build_cache(
        test_challenges,
        workers=workers,
        max_depth=depth,
        time_limit=time_limit,
        max_states=max_states,
        beam=beam,
    )
    print(
        "[verified-search] test-shaped cache: "
        f"{test_receipt['outputs_with_agreed']} unanimous outputs",
        flush=True,
    )

    print(
        f"[verified-search] training search: "
        f"{len(training_challenges)} tasks",
        flush=True,
    )
    training_cache, training_receipt = bridge.build_cache(
        training_challenges,
        workers=workers,
        max_depth=depth,
        time_limit=time_limit,
        max_states=max_states,
        beam=beam,
    )
    print(
        "[verified-search] training cache: "
        f"{training_receipt['outputs_with_agreed']} unanimous outputs",
        flush=True,
    )

    cache = {}
    cache.update(training_cache)
    cache.update(test_cache)
    _write_json(cache_path, cache)

    _load_rule_modules()
    union = _load_union(cache_path)
    test_union = _audit_predictions(
        test_challenges,
        training_solutions,
        union,
    )
    training_union = _audit_predictions(
        training_challenges,
        training_solutions,
        union,
    )

    test_cache_exact = []
    for task_id, task in test_challenges.items():
        for index, test_case in enumerate(task["test"]):
            content_key = bridge.content_key(
                task,
                test_case["input"],
            )
            entry = test_cache.get(content_key)
            if entry is not None and _eq(
                entry["grid"],
                training_solutions[task_id][index],
            ):
                test_cache_exact.append(f"{task_id}_{index}")

    checks = {
        "test_cache_no_wrong_unique_outputs": (
            test_union["wrong"] == 0
        ),
        "training_cache_no_wrong_unique_outputs": (
            training_union["wrong"] == 0
        ),
        "test_union_has_verified_search_rows": bool(
            test_union["verified_search_unique_exact_outputs"]
        ),
        "training_union_has_verified_search_rows": bool(
            training_union["verified_search_unique_exact_outputs"]
        ),
        "test_union_floor_exactly_31_25": (
            abs(test_union["task_normalized_floor"] - 31.25)
            < 1e-9
        ),
        "test_union_exactly_81_exact_outputs": (
            test_union["unique_exact_outputs"] == 81
        ),
        "test_union_exactly_75_tasks": (
            test_union["tasks_with_exact_output"] == 75
        ),
        "test_cache_exact_output_count_matches": (
            len(test_cache_exact) == len(test_cache)
        ),
    }
    report = {
        "schema_version": 1,
        "experiment_id": "ARC2_VERIFIED_SEARCH_UNION",
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "public_solver": {
            "kernel": "ruicodex/rc-arc2-cpu-verified-search",
            "notebook_sha256": notebook_sha256,
            "license_note": "Public MIT-0 notebook; loaded read-only.",
        },
        "program_allowlist": {
            "programs": sorted(bridge.VERIFIED_PROGRAM_ALLOWLIST),
            "count": len(bridge.VERIFIED_PROGRAM_ALLOWLIST),
            "sha256": hashlib.sha256(
                json.dumps(
                    sorted(bridge.VERIFIED_PROGRAM_ALLOWLIST),
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
            "selection": (
                "At least one exact prediction and zero wrong predictions "
                "across all 1,000 public training tasks."
            ),
        },
        "settings": {
            "workers": workers,
            "depth": depth,
            "time_limit_seconds": time_limit,
            "max_states": max_states,
            "beam": beam,
        },
        "cache": {
            "path": str(cache_path),
            "sha256": _sha(cache_path),
            "bytes": cache_path.stat().st_size,
        },
        "test_search_receipt": test_receipt,
        "training_search_receipt": training_receipt,
        "test_cache_exact_outputs": sorted(test_cache_exact),
        "test_union": test_union,
        "training_union": training_union,
        "checks": checks,
        "ok": all(checks.values()),
        "elapsed_wall_seconds": time.time() - started,
        "claim_boundary": (
            "Predictions are generated from demonstrations and test inputs "
            "only. Public labels are opened after search completes for audit. "
            "No Kaggle push, dev, or scoring action is performed."
        ),
    }
    _write_json(report_path, report)
    print(
        json.dumps(
            {
                "ok": report["ok"],
                "report": str(report_path),
                "cache": str(cache_path),
                "test_union": {
                    key: test_union[key]
                    for key in (
                        "unique_predictions",
                        "unique_exact_outputs",
                        "wrong",
                        "tasks_with_exact_output",
                        "task_normalized_floor",
                        "verified_search_unique_exact_outputs",
                    )
                },
                "training_union": {
                    key: training_union[key]
                    for key in (
                        "unique_predictions",
                        "unique_exact_outputs",
                        "wrong",
                        "tasks_with_exact_output",
                        "task_normalized_floor",
                        "verified_search_unique_exact_outputs",
                    )
                },
                "elapsed_wall_seconds": report[
                    "elapsed_wall_seconds"
                ],
            },
            indent=2,
            sort_keys=True,
        ),
        flush=True,
    )
    if not report["ok"]:
        raise SystemExit(1)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--time-limit", type=float, default=3.0)
    parser.add_argument("--max-states", type=int, default=20000)
    parser.add_argument("--beam", type=int, default=80)
    args = parser.parse_args()
    audit(
        cache_path=args.cache.resolve(),
        report_path=args.report.resolve(),
        workers=args.workers,
        depth=args.depth,
        time_limit=args.time_limit,
        max_states=args.max_states,
        beam=args.beam,
    )


if __name__ == "__main__":
    main()
