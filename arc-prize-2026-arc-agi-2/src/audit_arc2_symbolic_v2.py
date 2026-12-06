"""Audit the public 44-primitive symbolic synthesizer v2."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261102"
    / "arc-prize-2026-symbolic-synthesizer-v2"
    / "arc-prize-2026-symbolic-synthesizer-v2.py"
)
EXPECTED_SHA256 = (
    "d07beef46c6b2420e8659e4f7790360f5743c3381226a2c0f6e63959c7e2632c"
)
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
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_SYMBOLIC_V2_AUDIT_20261102.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _worker(payload: dict[str, Any]) -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location(
        f"symbolic_v2_worker_{payload['ordinal']}",
        SOURCE,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load symbolic v2")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    synth = module.ARCSymbolicSynthesizer(
        beam_width=int(payload["beam_width"]),
        enable_depth3=bool(payload["enable_depth3"]),
    )
    task = payload["task"]
    train_pairs = [
        (
            np.asarray(pair["input"], dtype=int),
            np.asarray(pair["output"], dtype=int),
        )
        for pair in task["train"]
    ]
    started = time.monotonic()
    outputs = []
    try:
        for test_case in task["test"]:
            predictions, programs = synth.solve_task(
                train_pairs,
                np.asarray(test_case["input"], dtype=int),
            )
            outputs.append(
                {
                    "predictions": [
                        np.asarray(grid, dtype=int).tolist()
                        for grid in predictions[:2]
                    ],
                    "programs": str(programs),
                }
            )
        error = None
    except Exception as exc:
        outputs = []
        error = f"{type(exc).__name__}: {exc}"
    return {
        "ordinal": int(payload["ordinal"]),
        "outputs": outputs,
        "elapsed_seconds": time.monotonic() - started,
        "error": error,
    }


def _run(
    challenges: dict,
    *,
    workers: int,
    beam_width: int,
    enable_depth3: bool,
) -> tuple[list[dict], dict]:
    payloads = [
        {
            "ordinal": ordinal,
            "task": task,
            "beam_width": beam_width,
            "enable_depth3": enable_depth3,
        }
        for ordinal, (_, task) in enumerate(sorted(challenges.items()))
    ]
    started = time.time()
    records = []
    with ProcessPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = [
            executor.submit(_worker, payload)
            for payload in payloads
        ]
        for future in as_completed(futures):
            records.append(future.result())
    records.sort(key=lambda row: row["ordinal"])
    return records, {
        "tasks": len(records),
        "errors": sum(row["error"] is not None for row in records),
        "task_seconds": sum(row["elapsed_seconds"] for row in records),
        "elapsed_wall_seconds": time.time() - started,
        "settings": {
            "workers": workers,
            "beam_width": beam_width,
            "enable_depth3": enable_depth3,
        },
    }


def _load_rules():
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
    return union


def _eq(left, right) -> bool:
    try:
        return np.array_equal(
            np.asarray(left, dtype=int),
            np.asarray(right, dtype=int),
        )
    except Exception:
        return False


def _is_exact_program(description: str) -> bool:
    return (
        "transduction(" not in description
        and "fallback(" not in description
    )


def _score(
    challenges: dict,
    solutions: dict,
    records: list[dict],
    union,
) -> dict:
    rows = []
    for (task_id, task), record in zip(
        sorted(challenges.items()),
        records,
    ):
        for index, (test_case, output) in enumerate(
            zip(task["test"], record["outputs"])
        ):
            truth = solutions[task_id][index]
            predictions = output["predictions"]
            exact_attempts = [
                _eq(prediction, truth) for prediction in predictions
            ]
            exact_program = _is_exact_program(output["programs"])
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
            for prediction in predictions:
                groups.setdefault(
                    json.dumps(prediction, separators=(",", ":")),
                    {"grid": prediction, "reasons": []},
                )["reasons"].append("symbolic_v2")
            combined_unique = len(groups) == 1
            combined_exact = (
                combined_unique
                and _eq(next(iter(groups.values()))["grid"], truth)
            )
            rows.append(
                {
                    "key": f"{task_id}_{index}",
                    "exact_attempts": exact_attempts,
                    "exact_program": exact_program,
                    "prediction_groups": len({
                        json.dumps(grid, separators=(",", ":"))
                        for grid in predictions
                    }),
                    "programs": output["programs"],
                    "base_unique": len(base_predictions) > 0
                    and len({
                        json.dumps(grid, separators=(",", ":"))
                        for grid in base_predictions.values()
                    }) == 1,
                    "combined_unique": combined_unique,
                    "combined_exact": combined_exact,
                }
            )
    return {
        "outputs": len(rows),
        "exact_any_outputs": sum(
            any(row["exact_attempts"]) for row in rows
        ),
        "exact_program_outputs": sum(
            row["exact_program"] for row in rows
        ),
        "exact_program_and_exact_any": sum(
            row["exact_program"] and any(row["exact_attempts"])
            for row in rows
        ),
        "combined_unique_outputs": sum(
            row["combined_unique"] for row in rows
        ),
        "combined_exact_outputs": sum(
            row["combined_exact"] for row in rows
        ),
        "wrong_combined_unique_outputs": sorted(
            row["key"]
            for row in rows
            if row["combined_unique"] and not row["combined_exact"]
        ),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--beam-width", type=int, default=10)
    parser.add_argument("--depth3", action="store_true")
    parser.add_argument(
        "--suite",
        choices=("test", "training", "both"),
        default="test",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    actual_sha256 = _sha(SOURCE)
    if actual_sha256 != EXPECTED_SHA256:
        raise RuntimeError(
            f"symbolic synthesizer changed: {actual_sha256}"
        )
    training_challenges = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text()
    )
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    training_solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    union = _load_rules()
    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "public_source": {
            "kernel": "vigneshalugunulla/arc-prize-2026-symbolic-synthesizer-v2",
            "source_sha256": actual_sha256,
            "claim_boundary": (
                "Search uses demonstrations and test inputs only; labels "
                "score generated outputs after generation."
            ),
        },
    }
    if args.suite in ("test", "both"):
        records, receipt = _run(
            test_challenges,
            workers=args.workers,
            beam_width=args.beam_width,
            enable_depth3=args.depth3,
        )
        report["test_search"] = receipt
        report["test"] = _score(
            test_challenges,
            training_solutions,
            records,
            union,
        )
    if args.suite in ("training", "both"):
        records, receipt = _run(
            training_challenges,
            workers=args.workers,
            beam_width=args.beam_width,
            enable_depth3=args.depth3,
        )
        report["training_search"] = receipt
        report["training"] = _score(
            training_challenges,
            training_solutions,
            records,
            union,
        )
    report["checks"] = {
        "test_exact_program_precision_100": (
            "test" not in report
            or (
                report["test"]["exact_program_outputs"]
                == report["test"]["exact_program_and_exact_any"]
            )
        ),
        "test_no_wrong_combined_unique": (
            "test" not in report
            or not report["test"]["wrong_combined_unique_outputs"]
        ),
        "training_exact_program_precision_100": (
            "training" not in report
            or (
                report["training"]["exact_program_outputs"]
                == report["training"]["exact_program_and_exact_any"]
            )
        ),
        "training_no_wrong_combined_unique": (
            "training" not in report
            or not report["training"]["wrong_combined_unique_outputs"]
        ),
    }
    report["promising"] = all(report["checks"].values())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "promising": report["promising"],
                "checks": report["checks"],
                "test": {
                    key: report["test"][key]
                    for key in (
                        "exact_any_outputs",
                        "exact_program_outputs",
                        "exact_program_and_exact_any",
                        "combined_exact_outputs",
                        "wrong_combined_unique_outputs",
                    )
                } if "test" in report else None,
                "training": {
                    key: report["training"][key]
                    for key in (
                        "exact_any_outputs",
                        "exact_program_outputs",
                        "exact_program_and_exact_any",
                        "combined_exact_outputs",
                        "wrong_combined_unique_outputs",
                    )
                } if "training" in report else None,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
