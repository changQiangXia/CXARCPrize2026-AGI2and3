"""Audit three-of-four pixel supermajority repairability for ARC2."""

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
    DEFAULT_SEED0,
    DEFAULT_SEED1,
    _read_json,
    attempts_from_submission,
    load_seed_pool,
    output_weights,
    paired_bootstrap,
    protected_astra_keys,
    score_outputs,
    task_fold,
    task_score_map,
)
from audit_arc2_pixel_consensus import (  # noqa: E402
    pixel_supermajority,
)

DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_PIXEL_SUPERMAJORITY_20261031.json"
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


def _top_votes(
    candidates: list[np.ndarray],
    attempt2: np.ndarray,
    *,
    required_votes: int = 3,
) -> np.ndarray:
    return pixel_supermajority(
        candidates,
        attempt2,
        required_votes=required_votes,
    )


def _evaluate(
    name: str,
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    source_rankings: list[dict[str, list[np.ndarray]]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    protected: frozenset[str],
) -> dict:
    selected = {}
    changed = []
    for key, (attempt1, attempt2) in base_attempts.items():
        if key in protected:
            selected[key] = (attempt1, attempt2)
            continue
        candidates = []
        for source in source_rankings:
            candidates.extend(source.get(key, [])[:2])
        replacement = _top_votes(candidates, attempt2)
        if (
            np.array_equal(replacement, attempt1)
            or np.array_equal(replacement, attempt2)
        ):
            selected[key] = (attempt1, attempt2)
            continue
        selected[key] = (attempt1, replacement)
        changed.append(key)
    score, solved = score_outputs(
        {key: list(value) for key, value in selected.items()},
        truth,
        weights,
        len({key.rsplit("_", 1)[0] for key in truth}),
    )
    baseline_score, baseline_solved = score_outputs(
        {key: list(value) for key, value in base_attempts.items()},
        truth,
        weights,
        len({key.rsplit("_", 1)[0] for key in truth}),
    )
    correct = sum(
        np.array_equal(selected[key][1], truth[key])
        for key in changed
    )
    return {
        "name": name,
        "control_score": baseline_score,
        "score": score,
        "delta_points": score - baseline_score,
        "changed_outputs": len(changed),
        "correct_replacements": correct,
        "replacement_precision": (
            correct / len(changed) if changed else 0.0
        ),
        "changed_attempt2_correct": sum(
            np.array_equal(base_attempts[key][1], truth[key])
            for key in changed
        ),
        "gained": sorted(solved - baseline_solved),
        "lost": sorted(baseline_solved - solved),
        "bootstrap": paired_bootstrap(
            solved,
            baseline_solved,
            weights,
            len({key.rsplit("_", 1)[0] for key in truth}),
            iterations=20_000,
        ),
        "fold_deltas": _fold_deltas(
            solved,
            baseline_solved,
            weights,
            sorted({key.rsplit("_", 1)[0] for key in truth}),
        ),
    }


def audit(
    *,
    base_submission_path: Path = DEFAULT_BASE_SUBMISSION,
    astra_audit_path: Path = DEFAULT_ASTRA_AUDIT,
    seed0_path: Path = DEFAULT_SEED0,
    seed1_path: Path = DEFAULT_SEED1,
    input_dir: Path = ROOT / "input",
    inference_dir: Path = LOCAL_WORK / "full_eval_passA",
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
    seed_pools = {
        0: load_seed_pool(seed0_path, "seed0"),
        1: load_seed_pool(seed1_path, "seed1"),
    }
    seed_rankings = []
    for seed in (0, 1):
        seed_rankings.append(
            {
                key: [np.asarray(item.grid) for item in pool.ranked]
                for key, pool in seed_pools[seed].items()
            }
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
    adaptive_rankings = [
        {
            key: [np.asarray(grid) for grid in score_kgmon(samples)]
            for key, samples in primary.items()
        },
        {
            key: [np.asarray(grid) for grid in score_kgmon(samples)]
            for key, samples in secondary.items()
        },
    ]
    full_seed = _evaluate(
        "full_seed_top2_x2",
        base,
        seed_rankings,
        truth,
        weights,
        protected,
    )
    adaptive_ab = _evaluate(
        "adaptive_pass_a_b_top2",
        base,
        adaptive_rankings,
        truth,
        weights,
        protected,
    )
    checks = {
        "full_seed_no_loss": not full_seed["lost"],
        "full_seed_gain_at_least_three": (
            len(full_seed["gained"]) >= 3
        ),
        "adaptive_no_loss": not adaptive_ab["lost"],
        "adaptive_gain_at_least_three": (
            len(adaptive_ab["gained"]) >= 3
        ),
        "adaptive_bootstrap_lower_positive": (
            adaptive_ab["bootstrap"]["bootstrap_95_ci_points"][0] > 0
        ),
        "transformed_panel_confirmed": False,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_PIXEL_SUPERMAJORITY",
        "rule": (
            "Use top-two KGMon candidates from each independent source and "
            "change a pixel only when at least three candidates support the "
            "same alternative color."
        ),
        "full_seed": full_seed,
        "adaptive_ab": adaptive_ab,
        "checks": checks,
        "decision": {
            "status": "held_requires_transformed_panel",
            "eligible_for_dev": False,
            "reason": (
                "Three-of-four agreement improves public robustness, but no "
                "transformed panel has confirmed it."
            ),
        },
        "claim_boundary": (
            "CPU-only public replay. The threshold was observed during "
            "sensitivity analysis and is not hidden-score evidence."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for name in ("full_seed", "adaptive_ab"):
        row = report[name]
        print(
            f"{name}: score={row['score']:.3f} "
            f"delta={row['delta_points']:+.3f} "
            f"changed={row['changed_outputs']} "
            f"gain={len(row['gained'])} loss={len(row['lost'])}"
        )
    print("decision=", report["decision"])
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
