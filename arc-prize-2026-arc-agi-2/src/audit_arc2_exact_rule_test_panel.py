"""Audit duplicate-slot and aggressive exact-rule overlays on test-shaped tasks."""

from __future__ import annotations

import argparse
from copy import deepcopy
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(
    0,
    str(
        ROOT
        / "kaggle_kernels"
        / "candidate_nvarc_adaptive"
        / "local_work"
    ),
)

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402
from src.arc2_exact_rule_duplicate_fill import (  # noqa: E402
    overlay_duplicate_attempts,
)


RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_rules():
    spec = importlib.util.spec_from_file_location(
        "arc2_test_panel_rules",
        RULE_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load exact rule source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved = set()
    for task_id, outputs in solutions.items():
        for index, truth in enumerate(outputs):
            target = np.asarray(truth)
            row = submission[task_id][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task_id}_{index}")
    score = 100.0 * float(
        np.mean(
            [
                sum(
                    key.startswith(f"{task_id}_")
                    for key in solved
                )
                / len(outputs)
                for task_id, outputs in solutions.items()
            ]
        )
    )
    return score, solved


def _unique_rule_grid(rules, task: dict, test_input):
    predictions = rules.exact_predictions(task, test_input)
    if not predictions:
        return None, predictions
    groups = {}
    for reason, grid in predictions.items():
        key = json.dumps(grid, separators=(",", ":"))
        groups.setdefault(key, {"grid": grid, "reasons": []})[
            "reasons"
        ].append(reason)
    if len(groups) != 1:
        return None, predictions
    return next(iter(groups.values()))["grid"], predictions


def _aggressive_overlay(
    challenges: dict,
    submission: dict,
    rules,
) -> tuple[dict, dict]:
    updated = deepcopy(submission)
    diagnostics = {}
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            grid, predictions = _unique_rule_grid(
                rules,
                task,
                test_case["input"],
            )
            if grid is None or not rules.valid_grid(grid):
                continue
            row = updated[task_id][index]
            if grid == row["attempt_1"]:
                continue
            row["attempt_2"] = grid
            diagnostics[f"{task_id}:{index}"] = {
                "status": "attempt2_replaced",
                "reason_count": len(predictions),
            }
    return updated, diagnostics


def audit(panel: Path, run_root: Path, pass_name: str = "A") -> dict:
    challenges = _load(panel / "challenges.json")
    solutions = _load(panel / "solutions.json")
    data = ArcDataset.from_file(
        panel / "challenges.json"
    ).load_replies(panel / "solutions.json")
    multi = data.split_multi_replies()
    expected = set(multi.keys)
    decoder = ArcDecoder(multi, 2)
    decoder.load_decoded_results(str(run_root / f"{pass_name}_outputs"))
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in expected
    }
    control = data.get_submission(decoder.run_selection_algo())
    rules = _load_rules()
    safe, safe_diagnostics = overlay_duplicate_attempts(
        challenges,
        control,
        rules,
        time_budget_seconds=180,
    )
    aggressive, aggressive_diagnostics = _aggressive_overlay(
        challenges,
        control,
        rules,
    )
    control_score, control_solved = _score(control, solutions)
    safe_score, safe_solved = _score(safe, solutions)
    aggressive_score, aggressive_solved = _score(
        aggressive,
        solutions,
    )
    duplicate_outputs = [
        f"{task_id}_{index}"
        for task_id, task in challenges.items()
        for index in range(len(task["test"]))
        if control[task_id][index]["attempt_1"]
        == control[task_id][index]["attempt_2"]
    ]
    rule_active_outputs = []
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            grid, predictions = _unique_rule_grid(
                rules,
                task,
                test_case["input"],
            )
            if grid is not None and rules.valid_grid(grid):
                rule_active_outputs.append(f"{task_id}_{index}")
    telemetry_path = run_root / f"{pass_name}_telemetry.jsonl"
    telemetry = [
        json.loads(line)
        for line in telemetry_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ] if telemetry_path.is_file() else []
    completed_tasks = sorted({row["task"] for row in telemetry})
    timeouts = sorted(
        row["task"] for row in telemetry if row.get("hit_cap")
    )
    checks = {
        "all_tasks_terminal": completed_tasks == sorted(challenges),
        "no_timeout": not timeouts,
        "all_outputs_present": all(
            len(control[task_id]) == len(task["test"])
            for task_id, task in challenges.items()
        ),
        "attempt1_frozen_safe": all(
            safe[task_id][index]["attempt_1"]
            == control[task_id][index]["attempt_1"]
            for task_id, task in challenges.items()
            for index in range(len(task["test"]))
        ),
        "attempt1_frozen_aggressive": all(
            aggressive[task_id][index]["attempt_1"]
            == control[task_id][index]["attempt_1"]
            for task_id, task in challenges.items()
            for index in range(len(task["test"]))
        ),
        "safe_no_losses": not (
            control_solved - safe_solved
        ),
        "training_solutions_match_test_tasks": all(
            len(solutions[task_id]) == len(task["test"])
            for task_id, task in challenges.items()
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_EXACT_RULE_TEST_PANEL16",
        "panel": str(panel),
        "run_root": str(run_root),
        "pass_name": pass_name,
        "scope": {
            "tasks": len(challenges),
            "outputs": sum(
                len(task["test"]) for task in challenges.values()
            ),
        },
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
            "duplicate_outputs": duplicate_outputs,
            "duplicate_count": len(duplicate_outputs),
        },
        "safe_duplicate_fill": {
            "score": safe_score,
            "delta_points": safe_score - control_score,
            "gains": sorted(safe_solved - control_solved),
            "losses": sorted(control_solved - safe_solved),
            "changed_outputs": sorted(
                key
                for key, info in safe_diagnostics.items()
                if info.get("status") == "filled_duplicate_slot"
            ),
        },
        "aggressive_rule_overlay": {
            "score": aggressive_score,
            "delta_points": aggressive_score - control_score,
            "gains": sorted(aggressive_solved - control_solved),
            "losses": sorted(control_solved - aggressive_solved),
            "changed_outputs": sorted(aggressive_diagnostics),
        },
        "rule_active_outputs": sorted(rule_active_outputs),
        "safe_diagnostics": safe_diagnostics,
        "aggressive_diagnostics": aggressive_diagnostics,
        "telemetry": {
            "completed_tasks": completed_tasks,
            "timeouts": timeouts,
            "elapsed_seconds": sum(
                float(row.get("elapsed", 0.0))
                for row in telemetry
            ),
        },
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Test-shaped tasks are content-identical to public training "
            "tasks. Labels are used only after decoding for scoring. The "
            "safe overlay changes only duplicate attempt slots."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--pass-name", default="A")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(
        args.panel.resolve(),
        args.run_root.resolve(),
        args.pass_name,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
