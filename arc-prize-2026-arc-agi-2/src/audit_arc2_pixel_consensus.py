"""Audit pixelwise consensus repair across independent ARC2 candidate pools."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_SUBMISSION,
    DEFAULT_SEED0,
    DEFAULT_SEED1,
    _grid_key,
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

DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_PIXEL_CONSENSUS_20261031.json"
)


def pixel_consensus(
    candidates: list[np.ndarray],
    attempt2: np.ndarray,
    *,
    include_attempt2: bool,
    weighted: bool,
) -> np.ndarray:
    grids = []
    weights = []
    if include_attempt2:
        grids.append(np.asarray(attempt2))
        weights.append(1.0)
    for rank, candidate in enumerate(candidates, start=1):
        value = np.asarray(candidate)
        if value.shape != np.asarray(attempt2).shape:
            continue
        grids.append(value)
        weights.append(1.0 / rank if weighted else 1.0)
    if len(grids) < 2:
        return np.asarray(attempt2)
    stack = np.stack(grids)
    result = np.asarray(attempt2).copy()
    for row in range(result.shape[0]):
        for column in range(result.shape[1]):
            counts: Counter = Counter()
            for index, grid in enumerate(stack):
                counts[int(grid[row, column])] += weights[index]
            maximum = max(counts.values())
            choices = [
                color
                for color, count in counts.items()
                if count == maximum
            ]
            incumbent = int(attempt2[row, column])
            result[row, column] = (
                incumbent if incumbent in choices else min(choices)
            )
    return result


def pixel_supermajority(
    candidates: list[np.ndarray],
    attempt2: np.ndarray,
    *,
    required_votes: int,
) -> np.ndarray:
    """Change a pixel only when an alternative has enough votes."""
    grids = [
        np.asarray(candidate)
        for candidate in candidates
        if np.asarray(candidate).shape == np.asarray(attempt2).shape
    ]
    if len(grids) < required_votes:
        return np.asarray(attempt2)
    result = np.asarray(attempt2).copy()
    for row in range(result.shape[0]):
        for column in range(result.shape[1]):
            counts: Counter = Counter(
                int(grid[row, column]) for grid in grids
            )
            incumbent = int(attempt2[row, column])
            maximum = max(counts.values())
            alternatives = [
                color
                for color, count in counts.items()
                if color != incumbent and count == maximum
            ]
            if alternatives and maximum >= required_votes:
                result[row, column] = min(alternatives)
    return result


def _unique_top(
    pool,
    output_key: str,
    top_k: int,
) -> list[np.ndarray]:
    value = pool.get(output_key)
    if value is None:
        return []
    selected = []
    seen = set()
    for item in value.ranked:
        key = _grid_key(item.grid)
        if key in seen:
            continue
        seen.add(key)
        selected.append(np.asarray(item.grid))
        if len(selected) == top_k:
            break
    return selected


def select_consensus(
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    seed_pools: dict[int, dict],
    protected: frozenset[str],
    *,
    top_k: int,
    include_attempt2: bool,
    weighted: bool,
) -> tuple[
    dict[str, tuple[np.ndarray, np.ndarray]],
    list[str],
]:
    selected = {}
    changed = []
    for output_key, (attempt1, attempt2) in base_attempts.items():
        if output_key in protected:
            selected[output_key] = (attempt1, attempt2)
            continue
        candidates = []
        for seed in (0, 1):
            candidates.extend(
                _unique_top(seed_pools[seed], output_key, top_k)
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
            selected[output_key] = (attempt1, attempt2)
            continue
        selected[output_key] = (attempt1, replacement)
        changed.append(output_key)
    return selected, changed


def _fold_deltas(
    selected_solved: set[str],
    baseline_solved: set[str],
    weights: dict[str, float],
    tasks: list[str],
) -> list[dict]:
    selected_scores = task_score_map(selected_solved, weights)
    baseline_scores = task_score_map(baseline_solved, weights)
    rows = []
    for fold in range(5):
        fold_tasks = [
            task for task in tasks if task_fold(task, 5) == fold
        ]
        differences = [
            selected_scores.get(task, 0.0)
            - baseline_scores.get(task, 0.0)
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
    astra_audit_path: Path = DEFAULT_ASTRA_AUDIT,
    seed0_path: Path = DEFAULT_SEED0,
    seed1_path: Path = DEFAULT_SEED1,
    input_dir: Path = ROOT / "input",
    bootstrap_iterations: int = 20_000,
) -> dict:
    solutions = _read_json(
        input_dir / "arc-agi_evaluation_solutions.json"
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    base_attempts = attempts_from_submission(
        _read_json(base_submission_path)
    )
    seed_pools = {
        0: load_seed_pool(seed0_path, "seed0"),
        1: load_seed_pool(seed1_path, "seed1"),
    }
    protected = protected_astra_keys(
        _read_json(astra_audit_path)
    )
    baseline_score, baseline_solved = score_outputs(
        {key: list(value) for key, value in base_attempts.items()},
        truth,
        weights,
        len(solutions),
    )
    grid = []
    for top_k in (1, 2, 3, 4, 6):
        for include_attempt2 in (False, True):
            for weighted in (False, True):
                selected, changed = select_consensus(
                    base_attempts,
                    seed_pools,
                    protected,
                    top_k=top_k,
                    include_attempt2=include_attempt2,
                    weighted=weighted,
                )
                score, solved = score_outputs(
                    {
                        key: list(value)
                        for key, value in selected.items()
                    },
                    truth,
                    weights,
                    len(solutions),
                )
                correct_replacements = sum(
                    np.array_equal(selected[key][1], truth[key])
                    for key in changed
                )
                baseline_attempt2_correct = sum(
                    np.array_equal(base_attempts[key][1], truth[key])
                    for key in changed
                )
                baseline_attempt1_correct = sum(
                    np.array_equal(base_attempts[key][0], truth[key])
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
                        "correct_replacements": correct_replacements,
                        "replacement_precision": (
                            correct_replacements / len(changed)
                            if changed
                            else 0.0
                        ),
                        "changed_attempt1_correct": (
                            baseline_attempt1_correct
                        ),
                        "changed_attempt2_correct": (
                            baseline_attempt2_correct
                        ),
                        "gained": sorted(solved - baseline_solved),
                        "lost": sorted(baseline_solved - solved),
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

    primary = next(
        row
        for row in grid
        if row["top_k"] == 2
        and row["include_attempt2"] is False
        and row["weighted"] is False
    )
    checks = {
        "base_outputs_complete": set(base_attempts) == set(truth),
        "seed_pools_loaded": set(seed_pools) == {0, 1},
        "astra_promotions_protected": "0934a4d8_0" in protected,
        "primary_no_output_loss": not primary["lost"],
        "primary_gain_at_least_three": len(primary["gained"]) >= 3,
        "primary_precision_at_least_10pct": (
            primary["replacement_precision"] >= 0.10
        ),
        # The transformed panel has not completed yet.
        "independent_panel_confirmed": False,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_PIXEL_CONSENSUS",
        "control": {
            "score": baseline_score,
            "solved_outputs": len(baseline_solved),
        },
        "primary": primary,
        "sensitivity_grid": grid,
        "checks": checks,
        "decision": {
            "status": "held_requires_independent_panel",
            "eligible_for_dev": False,
            "reason": (
                "Public panel is positive, but the transformed independent "
                "panel has not confirmed the mechanism."
            ),
        },
        "claim_boundary": (
            "The pixel-consensus mechanism was observed on the public 120 "
            "tasks before this audit. Public results are not hidden-score "
            "evidence."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    primary = report["primary"]
    print(
        f"score={primary['score']:.3f} "
        f"delta={primary['delta_points']:+.3f} "
        f"changed={primary['changed_outputs']} "
        f"gain={len(primary['gained'])} "
        f"loss={len(primary['lost'])} "
        f"precision={primary['replacement_precision']:.3f}"
    )
    print("decision=", report["decision"])
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
