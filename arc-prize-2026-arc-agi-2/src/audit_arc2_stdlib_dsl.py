"""Audit the public stdlib ARC-AGI-2 DSL as a rule candidate generator."""

from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "research"
    / "public_refresh_20261102"
    / "arc-agi-2-solver-stdlib-cpu-offline-20261025"
    / "arc-agi-2-solver-stdlib-cpu-offline-20261025.ipynb"
)
EXPECTED_SHA256 = (
    "3e65e341b73b808bf58c4eaef3e251daefd43004f8625c6256b030b200460e6a"
)
PACKAGE_DIR = Path("/root/arc2_artifacts/public_stdlib_dsl_20261102")
BASE_RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
PLUS_RULE_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"
UNION_SOURCE = ROOT / "src" / "exact_rule_library_union.py"
VERIFIED_CACHE = ROOT / "research" / "ARC2_VERIFIED_SEARCH_CACHE_20261102.json"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_STDLIB_DSL_AUDIT_20261102.json"
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _extract_package(notebook_path: Path, output_dir: Path) -> dict[str, str]:
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for cell in notebook["cells"]:
        source = cell.get("source", "")
        source = "".join(source) if isinstance(source, list) else str(source)
        path_match = re.search(r'_PATH = "([^"]+)"', source)
        payload_match = re.search(r'b64decode\("([^"]+)"\)', source)
        if path_match is None or payload_match is None:
            continue
        relative = Path(path_match.group(1)).relative_to(
            "/kaggle/working/arcagi2"
        )
        target = output_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(payload_match.group(1)))
        paths[str(relative)] = _sha(target)
    required = {
        "__init__.py",
        "grids.py",
        "objects.py",
        "patterns.py",
        "dsl.py",
        "infer.py",
        "solver.py",
        "taskio.py",
    }
    if set(paths) != required:
        raise RuntimeError(
            f"stdlib package extraction mismatch: {sorted(paths)}"
        )
    return dict(sorted(paths.items()))


def _install_package(package_dir: Path) -> None:
    parent = str(package_dir.parent)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    importlib.invalidate_caches()
    for name in list(sys.modules):
        if name == "arcagi2" or name.startswith("arcagi2."):
            del sys.modules[name]


def _global_grid(grid: tuple) -> list[list[int]]:
    return [[int(value) for value in row] for row in grid]


def _worker(payload: dict[str, Any]) -> dict[str, Any]:
    package_dir = Path(payload["package_dir"])
    _install_package(package_dir)
    from arcagi2 import dsl, grids, solver

    task = payload["task"]
    pairs = [
        (
            grids.from_rows(pair["input"]),
            grids.from_rows(pair["output"]),
        )
        for pair in task["train"]
    ]
    started = time.monotonic()
    try:
        programs = solver.search_programs(
            pairs,
            budget_s=float(payload["budget_s"]),
            max_depth=int(payload["max_depth"]),
        )
    except Exception as exc:
        return {
            "ordinal": int(payload["ordinal"]),
            "outputs": [],
            "program_count": 0,
            "elapsed_seconds": time.monotonic() - started,
            "error": f"{type(exc).__name__}: {exc}",
        }

    outputs = []
    for index, test_case in enumerate(task["test"]):
        test_grid = grids.from_rows(test_case["input"])
        groups = {}
        for program in programs:
            try:
                predicted = dsl.apply_program(test_grid, program)
            except Exception:
                continue
            key = tuple(tuple(int(v) for v in row) for row in predicted)
            groups.setdefault(
                key,
                {
                    "grid": _global_grid(key),
                    "programs": [],
                },
            )["programs"].append(
                [list(signature) for signature in (
                    t.signature() for t in program
                )]
            )
        outputs.append(
            {
                "unique": len(groups) == 1,
                "distinct_outputs": len(groups),
                "grid": (
                    next(iter(groups.values()))["grid"]
                    if len(groups) == 1
                    else None
                ),
                "programs": (
                    next(iter(groups.values()))["programs"]
                    if len(groups) == 1
                    else []
                ),
            }
        )
    return {
        "ordinal": int(payload["ordinal"]),
        "outputs": outputs,
        "program_count": len(programs),
        "elapsed_seconds": time.monotonic() - started,
        "error": None,
    }


def _run_search(
    challenges: dict,
    *,
    package_dir: Path,
    workers: int,
    budget_s: float,
    max_depth: int,
) -> tuple[list[dict], dict]:
    payloads = [
        {
            "ordinal": ordinal,
            "task": task,
            "package_dir": str(package_dir),
            "budget_s": budget_s,
            "max_depth": max_depth,
        }
        for ordinal, (_, task) in enumerate(sorted(challenges.items()))
    ]
    records = []
    started = time.time()
    with ProcessPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = {
            executor.submit(_worker, payload): payload
            for payload in payloads
        }
        for future in as_completed(futures):
            records.append(future.result())
    records.sort(key=lambda row: row["ordinal"])
    receipt = {
        "tasks": len(records),
        "tasks_with_programs": sum(row["program_count"] > 0 for row in records),
        "errors": sum(row["error"] is not None for row in records),
        "outputs_with_unique_grid": sum(
            output["unique"]
            for row in records
            for output in row["outputs"]
        ),
        "task_seconds": sum(row["elapsed_seconds"] for row in records),
        "elapsed_wall_seconds": time.time() - started,
        "settings": {
            "workers": workers,
            "budget_s": budget_s,
            "max_depth": max_depth,
        },
    }
    return records, receipt


def _load_rule_modules():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_RULE_SOURCE,
    )
    if base_spec is None or base_spec.loader is None:
        raise RuntimeError("cannot load base rule library")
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

    os.environ["ARC_VERIFIED_SEARCH_CACHE"] = str(VERIFIED_CACHE)

    union_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_union_audit",
        UNION_SOURCE,
    )
    if union_spec is None or union_spec.loader is None:
        raise RuntimeError("cannot load exact-rule union")
    union = importlib.util.module_from_spec(union_spec)
    sys.modules["exact_rule_library_union_audit"] = union
    union_spec.loader.exec_module(union)
    return base, plus, union


def _grid_equals(left: list, right: list) -> bool:
    try:
        return np.array_equal(
            np.asarray(left, dtype=int),
            np.asarray(right, dtype=int),
        )
    except Exception:
        return False


def _score(
    challenges: dict,
    solutions: dict,
    records: list[dict],
    union,
) -> dict:
    rows = []
    per_task = {task_id: 0 for task_id in challenges}
    for (task_id, task), record in zip(
        sorted(challenges.items()),
        records,
    ):
        for index, (test_case, output) in enumerate(
            zip(task["test"], record["outputs"])
        ):
            key = f"{task_id}_{index}"
            truth = solutions[task_id][index]
            stdlib_exact = (
                output["unique"]
                and _grid_equals(output["grid"], truth)
            )
            base_predictions = union.exact_predictions(
                task,
                test_case["input"],
            )
            groups = {}
            for reason, grid in base_predictions.items():
                groups.setdefault(
                    json.dumps(grid, separators=(",", ":")),
                    {"grid": grid, "reasons": []},
                )["reasons"].append(reason)
            base_unique = len(groups) == 1
            if output["unique"]:
                groups.setdefault(
                    json.dumps(output["grid"], separators=(",", ":")),
                    {"grid": output["grid"], "reasons": []},
                )["reasons"].append("stdlib_dsl")
            combined_exact = False
            combined_unique = len(groups) == 1
            if combined_unique:
                combined_grid = next(iter(groups.values()))["grid"]
                combined_exact = _grid_equals(combined_grid, truth)
                if combined_exact:
                    per_task[task_id] += 1
            rows.append(
                {
                    "key": key,
                    "stdlib_unique": output["unique"],
                    "stdlib_exact": stdlib_exact,
                    "stdlib_programs": output["programs"],
                    "base_unique": base_unique,
                    "combined_unique": combined_unique,
                    "combined_exact": combined_exact,
                }
            )

    exact_keys = sorted(row["key"] for row in rows if row["combined_exact"])
    stdlib_exact_keys = sorted(
        row["key"] for row in rows if row["stdlib_exact"]
    )
    wrong_unique = sorted(
        row["key"]
        for row in rows
        if row["combined_unique"] and not row["combined_exact"]
    )
    floor = 100.0 * float(
        np.mean(
            [
                per_task[task_id] / len(task["test"])
                for task_id, task in challenges.items()
            ]
        )
    )
    return {
        "tasks": len(challenges),
        "outputs": len(rows),
        "stdlib_unique_outputs": sum(
            row["stdlib_unique"] for row in rows
        ),
        "stdlib_unique_exact_outputs": len(stdlib_exact_keys),
        "combined_unique_outputs": sum(
            row["combined_unique"] for row in rows
        ),
        "combined_exact_outputs": len(exact_keys),
        "combined_wrong_unique_outputs": wrong_unique,
        "tasks_with_exact_output": sum(
            count > 0 for count in per_task.values()
        ),
        "task_normalized_floor": floor,
        "stdlib_exact_keys": stdlib_exact_keys,
        "exact_keys": exact_keys,
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-s", type=float, default=1.0)
    parser.add_argument("--max-depth", type=int, default=2)
    parser.add_argument(
        "--suite",
        choices=("test", "training", "both"),
        default="both",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    notebook_sha256 = _sha(NOTEBOOK)
    if notebook_sha256 != EXPECTED_SHA256:
        raise RuntimeError(
            f"stdlib solver notebook changed: {notebook_sha256}"
        )
    package_dir = PACKAGE_DIR / "arcagi2"
    module_hashes = _extract_package(NOTEBOOK, package_dir)
    _install_package(package_dir)

    training_challenges = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text()
    )
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    training_solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    _, _, union = _load_rule_modules()

    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "public_source": {
            "kernel": "bakuyilang/arc-agi-2-solver-stdlib-cpu-offline-20261025",
            "notebook_sha256": notebook_sha256,
            "upstream": "https://github.com/Zhiyilang/arcagi2",
            "license": "MIT",
            "module_hashes": module_hashes,
        },
        "claim_boundary": (
            "Search uses demonstrations and test inputs only. Public labels "
            "score unique outputs after generation. No Kaggle action."
        ),
    }
    if args.suite in ("test", "both"):
        records, receipt = _run_search(
            test_challenges,
            package_dir=package_dir,
            workers=args.workers,
            budget_s=args.budget_s,
            max_depth=args.max_depth,
        )
        report["test_search"] = receipt
        report["test"] = _score(
            test_challenges,
            training_solutions,
            records,
            union,
        )
    if args.suite in ("training", "both"):
        records, receipt = _run_search(
            training_challenges,
            package_dir=package_dir,
            workers=args.workers,
            budget_s=args.budget_s,
            max_depth=args.max_depth,
        )
        report["training_search"] = receipt
        report["training"] = _score(
            training_challenges,
            training_solutions,
            records,
            union,
        )

    parser_checks = {}
    if "test" in report:
        parser_checks["test_no_wrong_combined_unique"] = (
            not report["test"]["combined_wrong_unique_outputs"]
        )
        parser_checks["test_adds_exact_output"] = (
            report["test"]["combined_exact_outputs"] > 81
        )
    if "training" in report:
        parser_checks["training_no_wrong_combined_unique"] = (
            not report["training"]["combined_wrong_unique_outputs"]
        )
        parser_checks["training_adds_exact_output"] = (
            report["training"]["combined_exact_outputs"] > 345
        )
    report["checks"] = parser_checks
    report["promising"] = all(parser_checks.values())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = {
        "output": str(args.output),
        "promising": report["promising"],
        "checks": parser_checks,
    }
    for suite in ("test", "training"):
        if suite in report:
            summary[suite] = {
                key: report[suite][key]
                for key in (
                    "stdlib_unique_outputs",
                    "stdlib_unique_exact_outputs",
                    "combined_unique_outputs",
                    "combined_exact_outputs",
                    "tasks_with_exact_output",
                    "task_normalized_floor",
                    "combined_wrong_unique_outputs",
                )
            }
            summary[suite]["search"] = report[f"{suite}_search"]
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
