"""Measure semantic-expert coverage on train/evaluation/test task sets."""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.arc2_horizontal_motion_expert import Abstain, predict_candidates


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "input"
ASTRA_WORK = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_semantic_pixel_astra"
    / "local_work"
)
if str(ASTRA_WORK) not in sys.path:
    sys.path.insert(0, str(ASTRA_WORK))
from astra_bridge import expert_guess  # noqa: E402
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_SEMANTIC_TEST_COVERAGE_20261031.json"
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
    "test": (
        INPUT / "arc-agi_test_challenges.json",
        None,
    ),
}


def _audit_split(
    challenge_path: Path,
    solution_path: Path | None,
) -> dict:
    challenges = json.loads(challenge_path.read_text(encoding="utf-8"))
    solutions = (
        json.loads(solution_path.read_text(encoding="utf-8"))
        if solution_path is not None
        else None
    )
    applicable = []
    exact = []
    misses = []
    errors = []
    reasons = Counter()
    for task_id, task in challenges.items():
        try:
            predictions = predict_candidates(task)
        except Abstain as exc:
            reasons[str(exc)] += 1
            continue
        except Exception as exc:
            errors.append(
                {
                    "task": task_id,
                    "error": type(exc).__name__,
                    "detail": str(exc),
                }
            )
            continue
        applicable.append(
            {
                "task": task_id,
                "predictions": len(predictions),
            }
        )
        if solutions is None:
            continue
        truth = solutions[task_id]
        if len(predictions) == len(truth) and all(
            np.array_equal(prediction, np.asarray(expected))
            for prediction, expected in zip(
                predictions,
                truth,
                strict=True,
            )
        ):
            exact.append(task_id)
        else:
            misses.append(task_id)
    return {
        "tasks": len(challenges),
        "applicable_count": len(applicable),
        "applicable": applicable,
        "solutions_available": solutions is not None,
        "exact_count": len(exact),
        "exact": exact,
        "misses": misses,
        "errors": errors,
        "abstain_reasons": dict(reasons),
    }


def audit() -> dict:
    splits = {
        name: _audit_split(challenges, solutions)
        for name, (challenges, solutions) in SPLITS.items()
    }
    test_challenges = json.loads(
        SPLITS["test"][0].read_text(encoding="utf-8")
    )
    astra_counts = Counter()
    astra_confident = []
    astra_errors = []
    for task_id, task in test_challenges.items():
        for index, test in enumerate(task["test"]):
            try:
                grid, info = expert_guess(
                    task["train"],
                    test["input"],
                )
            except Exception as exc:
                astra_errors.append(
                    {
                        "task": task_id,
                        "index": index,
                        "error": type(exc).__name__,
                        "detail": str(exc),
                    }
                )
                continue
            status = str(info.get("status", "missing"))
            astra_counts[status] += 1
            if grid is not None:
                astra_confident.append(
                    {
                        "task": task_id,
                        "index": index,
                        "info": info,
                    }
                )
    astra = {
        "tasks": len(test_challenges),
        "test_outputs": sum(
            len(task["test"]) for task in test_challenges.values()
        ),
        "status_counts": dict(astra_counts),
        "confident_count": len(astra_confident),
        "confident": astra_confident,
        "errors": astra_errors,
    }
    provided_test_coverage = (
        splits["test"]["applicable_count"]
        + astra["confident_count"]
    )
    training_challenges = json.loads(
        SPLITS["training"][0].read_text(encoding="utf-8")
    )
    overlap = sorted(set(test_challenges) & set(training_challenges))
    identical_examples = sum(
        test_challenges[task_id]["test"]
        == training_challenges[task_id]["test"]
        for task_id in overlap
    )
    checks = {
        "evaluation_trigger_present": (
            splits["evaluation"]["applicable_count"] > 0
        ),
        "evaluation_exact_demonstrated": (
            splits["evaluation"]["exact_count"] > 0
        ),
        "training_precision_no_miss": (
            not splits["training"]["misses"]
        ),
        "provided_test_coverage_positive": provided_test_coverage > 0,
        "no_execution_errors": not any(
            split["errors"] for split in splits.values()
        )
        and not astra_errors,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_SEMANTIC_TEST_COVERAGE",
        "expert": "horizontal_framed_object_motion",
        "splits": splits,
        "astra_expert": astra,
        "checks": checks,
        "decision": (
            "eligible_for_task_disjoint_panel"
            if checks["provided_test_coverage_positive"]
            else "reject_no_provided_test_coverage"
        ),
        "test_provenance": {
            "tasks_overlapping_training": len(overlap),
            "test_examples_identical_to_training": identical_examples,
            "interpretation": (
                "The local test file is a provided schema sample whose task "
                "IDs and test inputs are already present in the public "
                "training split. Coverage on it is not a proof of private "
                "rerun coverage."
            ),
        },
        "claim_boundary": (
            "Coverage-only audit on available challenge inputs. Provided-test "
            "truth is sourced from the public training solutions because all "
            "IDs overlap. This is not a private-rerun estimate. No dev "
            "authorization."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["checks"]["evaluation_exact_demonstrated"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
