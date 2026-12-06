"""Audit pixel consensus on the deployable local adaptive A+B candidate pool."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_SUBMISSION,
    _read_json,
    attempts_from_submission,
    output_weights,
    paired_bootstrap,
    protected_astra_keys,
    score_outputs,
    task_fold,
    task_score_map,
)
from audit_arc2_pixel_consensus import pixel_consensus  # noqa: E402

DEFAULT_INFERENCE = LOCAL_WORK / "full_eval_passA"
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC2_ADAPTIVE_AB_PIXEL_CONSENSUS_20261031.json"
)


def _fold_deltas(
    selected_solved: set[str],
    baseline_solved: set[str],
    weights: dict[str, float],
    tasks: list[str],
) -> list[dict]:
    selected = task_score_map(selected_solved, weights)
    baseline = task_score_map(baseline_solved, weights)
    rows = []
    for fold in range(5):
        fold_tasks = [
            task for task in tasks if task_fold(task, 5) == fold
        ]
        differences = [
            selected.get(task, 0.0) - baseline.get(task, 0.0)
            for task in fold_tasks
        ]
        rows.append(
            {
                "fold": fold,
                "tasks": len(fold_tasks),
                "delta_points": 100.0 * float(np.mean(differences)),
                "tasks_gained": sum(value > 0 for value in differences),
                "tasks_lost": sum(value < 0 for value in differences),
            }
        )
    return rows


def audit(
    *,
    base_submission_path: Path = DEFAULT_BASE_SUBMISSION,
    inference_dir: Path = DEFAULT_INFERENCE,
    astra_audit_path: Path = DEFAULT_ASTRA_AUDIT,
    input_dir: Path = ROOT / "input",
    bootstrap_iterations: int = 20_000,
) -> dict:
    from arc_decoder import ArcDecoder, score_kgmon
    from arc_loader import ArcDataset

    solutions = _read_json(
        input_dir / "arc-agi_evaluation_solutions.json"
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    base = attempts_from_submission(
        _read_json(base_submission_path)
    )
    protected = protected_astra_keys(
        _read_json(astra_audit_path)
    )
    data = ArcDataset.from_file(
        input_dir / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        input_dir / "arc-agi_evaluation_solutions.json"
    )
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(inference_dir))
    primary, secondary = decoder.split_passes(
        decoder.decoded_results
    )
    primary_ranked = {
        key: score_kgmon(samples)
        for key, samples in primary.items()
    }
    secondary_ranked = {
        key: score_kgmon(samples)
        for key, samples in secondary.items()
    }
    baseline_score, baseline_solved = score_outputs(
        {key: list(value) for key, value in base.items()},
        truth,
        weights,
        len(solutions),
    )

    grid = []
    for top_k in (1, 2, 3, 4, 6):
        for include_attempt2 in (False, True):
            for weighted in (False, True):
                selected = {}
                changed = []
                for key, (attempt1, attempt2) in base.items():
                    if key in protected:
                        selected[key] = (attempt1, attempt2)
                        continue
                    candidates = (
                        list(primary_ranked.get(key, ())[:top_k])
                        + list(
                            secondary_ranked.get(key, ())[:top_k]
                        )
                    )
                    replacement = pixel_consensus(
                        candidates,
                        attempt2,
                        include_attempt2=include_attempt2,
                        weighted=weighted,
                    )
                    if (
                        np.array_equal(replacement, attempt1)
                        or np.array_equal(replacement, attempt2)
                    ):
                        selected[key] = (attempt1, attempt2)
                        continue
                    selected[key] = (attempt1, replacement)
                    changed.append(key)
                score, solved = score_outputs(
                    {
                        key: list(value)
                        for key, value in selected.items()
                    },
                    truth,
                    weights,
                    len(solutions),
                )
                gained = sorted(solved - baseline_solved)
                lost = sorted(baseline_solved - solved)
                correct = sum(
                    np.array_equal(selected[key][1], truth[key])
                    for key in changed
                )
                grid.append(
                    {
                        "top_k": top_k,
                        "include_attempt2": include_attempt2,
                        "weighted": weighted,
                        "score": score,
                        "delta_points": score - baseline_score,
                        "changed_outputs": len(changed),
                        "correct_replacements": correct,
                        "replacement_precision": (
                            correct / len(changed) if changed else 0.0
                        ),
                        "gained": gained,
                        "lost": lost,
                        "bootstrap": paired_bootstrap(
                            solved,
                            baseline_solved,
                            weights,
                            len(solutions),
                            iterations=bootstrap_iterations,
                        ),
                        "fold_deltas": _fold_deltas(
                            solved,
                            baseline_solved,
                            weights,
                            sorted(solutions),
                        ),
                    }
                )
    primary_row = next(
        row
        for row in grid
        if row["top_k"] == 2
        and row["include_attempt2"] is False
        and row["weighted"] is False
    )
    checks = {
        "primary_candidate_coverage_present": len(primary) > 0,
        "secondary_candidate_coverage_present": len(secondary) > 0,
        "astra_promotions_protected": "0934a4d8_0" in protected,
        "primary_no_loss": not primary_row["lost"],
        "primary_gain_at_least_three": (
            len(primary_row["gained"]) >= 3
        ),
        "primary_positive_bootstrap": (
            primary_row["bootstrap"]["bootstrap_95_ci_points"][0] > 0
        ),
        "transformed_panel_confirmed": False,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_ADAPTIVE_AB_PIXEL_CONSENSUS",
        "inference_dir": str(inference_dir.resolve()),
        "control": {
            "score": baseline_score,
            "solved_outputs": len(baseline_solved),
        },
        "primary": primary_row,
        "sensitivity_grid": grid,
        "checks": checks,
        "decision": {
            "status": "held_requires_transformed_panel",
            "eligible_for_dev": False,
            "reason": (
                "The A+B mechanism is deployable and positive on the public "
                "panel, but no independent transformed confirmation exists."
            ),
        },
        "claim_boundary": (
            "CPU-only replay of locally generated adaptive Pass A and "
            "conditional Pass B candidates. Public truth is scoring-only."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    row = report["primary"]
    print(
        f"score={row['score']:.3f} delta={row['delta_points']:+.3f} "
        f"changed={row['changed_outputs']} gain={len(row['gained'])} "
        f"loss={len(row['lost'])}"
    )
    print("decision=", report["decision"])
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
