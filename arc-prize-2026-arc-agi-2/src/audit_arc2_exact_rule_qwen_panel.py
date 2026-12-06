"""Audit safe and aggressive exact-rule merges on a Qwen candidate panel."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from arc2_exact_rule_safe_overlay import (  # noqa: E402
    apply_safe_rules,
    unique_exact_rule_prediction,
)
from audit_arc2_trm_panel import _candidate_pool  # noqa: E402


DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_EXACT_RULE_QWEN_PANEL_AUDIT_20261101.json"
)


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _exact_any(row: dict[str, Any], truth: Any) -> bool:
    target = np.asarray(truth, dtype=int)
    return any(
        np.array_equal(np.asarray(row[name], dtype=int), target)
        for name in ("attempt_1", "attempt_2")
    )


def _score(
    submission: dict[str, Any],
    solutions: dict[str, Any],
) -> tuple[float, set[str]]:
    units = 0.0
    solved = set()
    for task_id, truths in solutions.items():
        hits = 0
        for index, truth in enumerate(truths):
            if _exact_any(submission[task_id][index], truth):
                solved.add(f"{task_id}_{index}")
                hits += 1
        units += hits / len(truths)
    return 100.0 * units / len(solutions), solved


def _aggressive(
    baseline: dict[str, Any],
    challenges: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    updated = deepcopy(baseline)
    diagnostics = {}
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            prediction, reasons, groups = unique_exact_rule_prediction(
                task,
                test_case["input"],
            )
            if prediction is None:
                if groups:
                    diagnostics[f"{task_id}_{index}"] = {
                        "status": "ambiguous"
                    }
                continue
            row = updated[task_id][index]
            if prediction not in (row["attempt_1"], row["attempt_2"]):
                row["attempt_2"] = prediction
                diagnostics[f"{task_id}_{index}"] = {
                    "status": "replaced_attempt_2",
                    "reasons": reasons,
                }
            else:
                diagnostics[f"{task_id}_{index}"] = {
                    "status": "already_present",
                    "reasons": reasons,
                }
    return updated, diagnostics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=ROOT / "research" / "arc2_exact_rule_qwen_panel_20261101",
    )
    parser.add_argument(
        "--challenge",
        type=Path,
        default=ROOT / "input" / "arc-agi_training_challenges.json",
    )
    parser.add_argument(
        "--solutions",
        type=Path,
        default=ROOT / "input" / "arc-agi_training_solutions.json",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    all_challenges = _load(args.challenge)
    all_solutions = _load(args.solutions)
    baseline_all = _load(args.work_dir / "submission.json")
    task_ids = list(baseline_all)
    challenges = {task_id: all_challenges[task_id] for task_id in task_ids}
    solutions = {task_id: all_solutions[task_id] for task_id in task_ids}
    baseline = {task_id: baseline_all[task_id] for task_id in task_ids}
    safe, safe_summary = apply_safe_rules(challenges, baseline)
    aggressive, aggressive_diagnostics = _aggressive(baseline, challenges)

    control_score, control_solved = _score(baseline, solutions)
    safe_score, safe_solved = _score(safe, solutions)
    aggressive_score, aggressive_solved = _score(
        aggressive,
        solutions,
    )
    pool = _candidate_pool(
        args.work_dir / "inference_outputs",
        solutions,
    )
    oracle = []
    for task_id, truths in solutions.items():
        for index, truth in enumerate(truths):
            key = f"{task_id}_{index}"
            target = np.asarray(truth, dtype=int)
            if any(
                np.array_equal(candidate, target)
                for candidate in pool.get(key, [])
            ):
                oracle.append(key)

    rule_rows = {}
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            key = f"{task_id}_{index}"
            prediction, reasons, groups = unique_exact_rule_prediction(
                task,
                test_case["input"],
            )
            row = baseline[task_id][index]
            rule_rows[key] = {
                "prediction_groups": groups,
                "reasons": reasons,
                "baseline_attempts_equal": (
                    row["attempt_1"] == row["attempt_2"]
                ),
                "placeholder": (
                    row["attempt_1"] == [[0]]
                    or row["attempt_2"] == [[0]]
                ),
                "rule_prediction_correct": (
                    prediction is not None
                    and np.array_equal(
                        np.asarray(prediction, dtype=int),
                        np.asarray(solutions[task_id][index], dtype=int),
                    )
                ),
            }
    report = {
        "schema_version": 1,
        "tasks": task_ids,
        "outputs": len(rule_rows),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "qwen_candidate_oracle": sorted(oracle),
        "safe_overlay": {
            **safe_summary,
            "score": safe_score,
            "delta_points": safe_score - control_score,
            "gained": sorted(safe_solved - control_solved),
            "lost": sorted(control_solved - safe_solved),
        },
        "aggressive_overlay": {
            "diagnostics": aggressive_diagnostics,
            "score": aggressive_score,
            "delta_points": aggressive_score - control_score,
            "gained": sorted(aggressive_solved - control_solved),
            "lost": sorted(control_solved - aggressive_solved),
            "attempt_1_unchanged": all(
                aggressive[task_id][index]["attempt_1"]
                == baseline[task_id][index]["attempt_1"]
                for task_id in task_ids
                for index in range(len(baseline[task_id]))
            ),
        },
        "ruling": rule_rows,
        "decision": (
            "advance_safe_exact_rule_overlay"
            if safe_score > control_score
            and not (control_solved - safe_solved)
            else "reject_safe_exact_rule_overlay"
        ),
        "claim_boundary": (
            "Task-disjoint public-training panel selected by input size and "
            "rule-family diversity. Answers score predictions only after both "
            "merge policies are generated."
        ),
    }
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
