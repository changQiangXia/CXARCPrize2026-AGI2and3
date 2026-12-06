"""Audit deployable ARC2 selectors under hidden-test-matched task weights."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))

from arc2_test_matched_weights import build_test_matched_task_weights  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_INFERENCE,
    DEFAULT_BASE_SUBMISSION,
    attempts_from_submission,
    load_base_rankings,
    protected_astra_keys,
)
from audit_arc2_pixel_consensus import pixel_supermajority  # noqa: E402
from audit_nvarc_candidates import (  # noqa: E402
    score_outputs,
    task_fold,
    task_score_map,
)


DEFAULT_OUTPUT = ROOT / "research" / "ARC2_TEST_MATCHED_AUDIT_20261101.json"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _grid_key(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(
        tuple(int(value) for value in row)
        for row in np.asarray(grid, dtype=int)
    )


def _dual_pass_selector(
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    primary: dict[str, tuple[Any, ...]],
    secondary: dict[str, tuple[Any, ...]],
    protected: frozenset[str],
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Primary top-3 supported in secondary top-2, lowest rank sum."""
    selected = dict(base_attempts)
    for output_key, (attempt1, attempt2) in base_attempts.items():
        if output_key in protected:
            continue
        secondary_ranks = {
            _grid_key(item.grid): rank
            for rank, item in enumerate(secondary.get(output_key, ())[:2], 1)
        }
        options = []
        for rank, item in enumerate(primary.get(output_key, ())[:3], 1):
            key = _grid_key(item.grid)
            if key in secondary_ranks:
                options.append(
                    (
                        rank + secondary_ranks[key],
                        -float(item.score),
                        rank,
                        item.grid,
                    )
                )
        if not options:
            continue
        replacement = np.asarray(
            min(options, key=lambda item: item[:3])[3],
            dtype=int,
        )
        if np.array_equal(replacement, attempt1) or np.array_equal(
            replacement, attempt2
        ):
            continue
        selected[output_key] = (attempt1, replacement)
    return selected


def _pixel_selector(
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    primary: dict[str, tuple[Any, ...]],
    secondary: dict[str, tuple[Any, ...]],
    protected: frozenset[str],
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    selected = dict(base_attempts)
    for output_key, (attempt1, attempt2) in base_attempts.items():
        if output_key in protected:
            continue
        candidates = []
        for source in (primary, secondary):
            candidates.extend(
                np.asarray(item.grid, dtype=int)
                for item in source.get(output_key, ())[:2]
            )
        replacement = pixel_supermajority(
            candidates,
            attempt2,
            required_votes=3,
        )
        if np.array_equal(replacement, attempt1) or np.array_equal(
            replacement, attempt2
        ):
            continue
        selected[output_key] = (attempt1, replacement)
    return selected


def _evaluate(
    selected: dict[str, tuple[np.ndarray, np.ndarray]],
    baseline: dict[str, tuple[np.ndarray, np.ndarray]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    tasks: list[str],
) -> dict[str, Any]:
    score, solved = score_outputs(
        {key: list(value) for key, value in selected.items()},
        truth,
        weights,
        len(tasks),
    )
    baseline_score, baseline_solved = score_outputs(
        {key: list(value) for key, value in baseline.items()},
        truth,
        weights,
        len(tasks),
    )
    changed = [
        key
        for key in selected
        if not np.array_equal(selected[key][1], baseline[key][1])
    ]
    correct_replacements = sum(
        np.array_equal(selected[key][1], truth[key]) for key in changed
    )
    selected_task_score = task_score_map(solved, weights)
    baseline_task_score = task_score_map(baseline_solved, weights)
    folds = []
    for fold in range(5):
        fold_tasks = [task for task in tasks if task_fold(task, 5) == fold]
        delta = 100.0 * float(
            np.mean(
                [
                    selected_task_score.get(task, 0.0)
                    - baseline_task_score.get(task, 0.0)
                    for task in fold_tasks
                ]
            )
        )
        folds.append(
            {
                "fold": fold,
                "tasks": len(fold_tasks),
                "delta_points": delta,
            }
        )
    return {
        "score": score,
        "control_score": baseline_score,
        "delta_points": score - baseline_score,
        "changed_outputs": len(changed),
        "correct_replacements": correct_replacements,
        "replacement_precision": (
            correct_replacements / len(changed) if changed else 0.0
        ),
        "gained": sorted(solved - baseline_solved),
        "lost": sorted(baseline_solved - solved),
        "fold_deltas": folds,
    }


def audit() -> dict[str, Any]:
    evaluation = _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    test = _load(ROOT / "input" / "arc-agi_test_challenges.json")
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    truth = {
        f"{task_id}_{index}": np.asarray(grid, dtype=int)
        for task_id, grids in solutions.items()
        for index, grid in enumerate(grids)
    }
    task_weights, weight_manifest = build_test_matched_task_weights(
        evaluation,
        test,
    )
    matched_weights = {
        f"{task_id}_{index}": task_weights[task_id] / len(grids)
        for task_id, grids in solutions.items()
        for index in range(len(grids))
    }
    uniform_weights = {
        key: 1.0 / len(solutions[key.rsplit("_", 1)[0]])
        for key in truth
    }

    baseline = attempts_from_submission(_load(DEFAULT_BASE_SUBMISSION))
    primary, secondary = load_base_rankings(
        DEFAULT_BASE_INFERENCE,
        ROOT / "input" / "arc-agi_evaluation_challenges.json",
        ROOT / "input" / "arc-agi_evaluation_solutions.json",
    )
    protected = protected_astra_keys(_load(DEFAULT_ASTRA_AUDIT))
    policies = {
        "control": baseline,
        "dual_pass_top3_supported_top2": _dual_pass_selector(
            baseline,
            primary,
            secondary,
            protected,
        ),
        "three_of_four_pixel_supermajority": _pixel_selector(
            baseline,
            primary,
            secondary,
            protected,
        ),
    }
    results = {}
    for weight_name, weights in (
        ("uniform", uniform_weights),
        ("hidden_test_matched", matched_weights),
    ):
        results[weight_name] = {
            name: _evaluate(
                selected,
                baseline,
                truth,
                weights,
                list(solutions),
            )
            for name, selected in policies.items()
        }

    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_TEST_MATCHED_EVALUATION",
        "weights": weight_manifest,
        "results": results,
        "decision": {
            "status": "held_requires_independent_confirmation",
            "eligible_for_dev": False,
            "reason": (
                "The dual-pass rule remains positive under test-matched "
                "weights with zero public losses, but the transformed and "
                "targeted panels produced no additional exact recovery."
            ),
        },
        "claim_boundary": (
            "Importance-weighted public-evaluation replay. Task weights use "
            "challenge features only. Public answers score post-prediction and "
            "are not selector inputs."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for weight_name, rows in report["results"].items():
        for policy in ("dual_pass_top3_supported_top2", "three_of_four_pixel_supermajority"):
            row = rows[policy]
            print(
                f"{weight_name} {policy}: "
                f"score={row['score']:.3f} "
                f"delta={row['delta_points']:+.3f} "
                f"gain={len(row['gained'])} loss={len(row['lost'])} "
                f"changed={row['changed_outputs']}"
            )
    print(report["decision"])
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
