"""Audit the strict simple-program portfolio across all available splits."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.arc2_simple_program_expert import Abstain, predict_candidates


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "input"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_SIMPLE_PROGRAM_COVERAGE_20261031.json"
)
SPLITS = {
    "training": (
        INPUT / "arc-agi_training_challenges.json",
        INPUT / "arc-agi_training_solutions.json",
    ),
    "evaluation": (
        INPUT / "arc-agi_evaluation_challenges.json",
        INPUT / "arc-agi_evaluation_solutions.json",
    ),
    "provided_test": (
        INPUT / "arc-agi_test_challenges.json",
        INPUT / "arc-agi_training_solutions.json",
    ),
}


def _audit_split(
    challenge_path: Path,
    solution_path: Path,
) -> dict:
    challenges = json.loads(challenge_path.read_text(encoding="utf-8"))
    solutions = json.loads(solution_path.read_text(encoding="utf-8"))
    applicable = []
    exact = []
    misses = []
    reasons = {}
    for task_id, task in challenges.items():
        try:
            predictions = predict_candidates(task)
        except Abstain as exc:
            reasons[str(exc)] = reasons.get(str(exc), 0) + 1
            continue
        applicable.append(task_id)
        expected = solutions[task_id]
        if len(predictions) == len(expected) and all(
            np.array_equal(prediction, np.asarray(answer))
            for prediction, answer in zip(
                predictions,
                expected,
                strict=True,
            )
        ):
            exact.append(task_id)
        else:
            misses.append(task_id)
    return {
        "tasks": len(challenges),
        "test_outputs": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "applicable_count": len(applicable),
        "applicable": applicable,
        "exact_count": len(exact),
        "exact": exact,
        "misses": misses,
        "abstain_reasons": reasons,
    }


def audit() -> dict:
    splits = {
        name: _audit_split(challenges, solutions)
        for name, (challenges, solutions) in SPLITS.items()
    }
    checks = {
        "training_zero_misses": not splits["training"]["misses"],
        "evaluation_zero_misses": not splits["evaluation"]["misses"],
        "provided_test_zero_misses": not splits["provided_test"]["misses"],
        "provided_test_positive_coverage": (
            splits["provided_test"]["applicable_count"] > 0
        ),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_SIMPLE_PROGRAM_COVERAGE",
        "splits": splits,
        "checks": checks,
        "decision": (
            "advance_to_local_ttt_integration"
            if all(checks.values())
            else "reject_simple_program_portfolio"
        ),
        "claim_boundary": (
            "All provided test IDs are present in the public training split; "
            "this audit measures local schema-test coverage and known-task "
            "correctness, not the private rerun distribution. No dev "
            "authorization is created."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["decision"] == "reject_simple_program_portfolio":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

