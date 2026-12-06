"""Audit quantile sensitivity for NVARC cross-pass rank fusion.

The public two-seed archives provide a label-free way to compare ranking
policies: each candidate policy can be replayed before its local TTT
confirmation. This audit distinguishes a real confidence plateau from a single
overfit threshold and adds a task-disjoint nested selection check.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if __package__:
    from .audit_nvarc_candidates import (
        confidence_gated_rank_vote,
        exact_kgmon_rank,
        load_candidates,
        output_weights,
        score_outputs,
        task_fold,
        task_score_map,
    )
else:
    sys.path.insert(0, str(ROOT / "src"))
    from audit_nvarc_candidates import (  # noqa: E402
        confidence_gated_rank_vote,
        exact_kgmon_rank,
        load_candidates,
        output_weights,
        score_outputs,
        task_fold,
        task_score_map,
    )

DEFAULT_QUANTILES = (
    0.0,
    0.05,
    0.1,
    0.15,
    0.2,
    0.25,
    0.3,
    0.35,
    0.4,
    0.45,
    0.5,
    0.55,
    0.6,
    0.65,
    0.7,
    0.75,
    0.8,
    0.9,
    1.0,
)


def task_mean_score(
    solved: set[str],
    weights: dict[str, float],
    tasks: list[str],
) -> float:
    scores = task_score_map(solved, weights)
    return 100.0 * float(np.mean([scores.get(task, 0.0) for task in tasks]))


def nested_quantile_selection(
    selected_by_quantile: dict[float, set[str]],
    weights: dict[str, float],
    tasks: list[str],
    folds: int = 5,
) -> dict:
    """Select q on four folds, evaluate once on the fifth, and rotate."""
    task_folds = {task: task_fold(task, folds) for task in tasks}
    rows = []
    heldout_task_scores: dict[str, float] = {}
    for fold in range(folds):
        train_tasks = [
            task for task in tasks if task_folds[task] != fold
        ]
        heldout_tasks = [
            task for task in tasks if task_folds[task] == fold
        ]
        candidates = [
            (
                task_mean_score(solved, weights, train_tasks),
                -quantile,
                quantile,
            )
            for quantile, solved in selected_by_quantile.items()
        ]
        # Prefer the narrowest fusion gate when training-fold evidence ties.
        # This preserves primary-pass coverage instead of widening fusion
        # merely because a fold had no output sensitive to the threshold.
        _, _, selected_quantile = max(candidates)
        heldout_score = task_mean_score(
            selected_by_quantile[selected_quantile],
            weights,
            heldout_tasks,
        )
        heldout_by_task = task_score_map(
            selected_by_quantile[selected_quantile],
            weights,
        )
        heldout_task_scores.update(
            {
                task: heldout_by_task.get(task, 0.0)
                for task in heldout_tasks
            }
        )
        rows.append(
            {
                "fold": fold,
                "selected_quantile": selected_quantile,
                "train_score": task_mean_score(
                    selected_by_quantile[selected_quantile],
                    weights,
                    train_tasks,
                ),
                "heldout_score": heldout_score,
                "heldout_tasks": len(heldout_tasks),
            }
        )
    return {
        "folds": rows,
        "nested_oof_score": 100.0
        * float(np.mean(list(heldout_task_scores.values()))),
    }


def audit(
    run0_path: Path,
    run1_path: Path,
    quantiles: tuple[float, ...] = DEFAULT_QUANTILES,
) -> dict:
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    tasks = sorted(solutions)
    runs = {
        "run0": load_candidates(run0_path, "run0"),
        "run1": load_candidates(run1_path, "run1"),
    }
    baseline_selected = {
        key: exact_kgmon_rank(samples)
        for key, samples in runs["run0"].items()
    }
    baseline_score, baseline_solved = score_outputs(
        baseline_selected,
        truth,
        weights,
        len(tasks),
    )

    selected_by_quantile: dict[float, set[str]] = {}
    rows = []
    for quantile in quantiles:
        selected = confidence_gated_rank_vote(
            runs["run0"],
            runs["run1"],
            quantile,
        )
        score, solved = score_outputs(
            selected,
            truth,
            weights,
            len(tasks),
        )
        selected_by_quantile[quantile] = solved
        fold_scores = {}
        by_task = task_score_map(solved, weights)
        for fold in range(5):
            fold_tasks = [
                task for task in tasks if task_fold(task) == fold
            ]
            fold_scores[str(fold)] = 100.0 * float(
                np.mean([by_task.get(task, 0.0) for task in fold_tasks])
            )
        rows.append(
            {
                "quantile": quantile,
                "score": score,
                "delta_vs_run0": score - baseline_score,
                "gained": sorted(solved - baseline_solved),
                "lost": sorted(baseline_solved - solved),
                "fold_scores": fold_scores,
            }
        )

    nested = nested_quantile_selection(
        selected_by_quantile,
        weights,
        tasks,
    )
    best_score = max(row["score"] for row in rows)
    plateau = [
        row["quantile"]
        for row in rows
        if np.isclose(row["score"], best_score)
        and not row["lost"]
        and row["gained"]
    ]
    fixed_q04 = next(row for row in rows if row["quantile"] == 0.4)
    return {
        "inputs": {
            "run0": str(run0_path),
            "run1": str(run1_path),
        },
        "task_count": len(tasks),
        "output_count": len(truth),
        "baseline": {
            "score": baseline_score,
            "solved_outputs": len(baseline_solved),
        },
        "quantile_results": rows,
        "nested_selection": nested,
        "stable_no_loss_plateau": plateau,
        "fixed_q0.4": fixed_q04,
        "decision": (
            "keep"
            if fixed_q04["score"] == best_score
            and not fixed_q04["lost"]
            and fixed_q04["quantile"] in plateau
            else "reject_or_retune"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run0", type=Path, required=True)
    parser.add_argument("--run1", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.run0, args.run1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"baseline={report['baseline']['score']:.2f} "
        f"q0.4={report['fixed_q0.4']['score']:.2f} "
        f"plateau={report['stable_no_loss_plateau']} "
        f"nested_oof={report['nested_selection']['nested_oof_score']:.2f} "
        f"decision={report['decision']}"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
