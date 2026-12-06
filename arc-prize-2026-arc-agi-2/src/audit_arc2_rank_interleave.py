"""Audit score-interleaved and attempt-2-only ARC2 rerankers.

The public Junaid notebook interleaves probability-product ranking with
vote/NLL ranking. This audit asks whether that mechanism, or a conservative
attempt-2-only overlay, adds exact coverage over the incumbent without changing
attempt 1. It uses only cached candidate pools and public evaluation labels for
offline scoring.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))

import arc_decoder as decoder  # noqa: E402
from arc2_test_matched_weights import build_test_matched_task_weights  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_INFERENCE,
    DEFAULT_BASE_SUBMISSION,
    attempts_from_submission,
    protected_astra_keys,
)
from audit_nvarc_candidates import (  # noqa: E402
    grouped_candidates,
    load_candidates,
    score_outputs,
    task_fold,
    task_score_map,
)


DEFAULT_OUTPUT = ROOT / "research" / "ARC2_RANK_INTERLEAVE_AUDIT_20261101.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _grid_key(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(int(value) for value in row) for row in np.asarray(grid))


def _ranked_unique(
    samples: dict[str, dict],
    scorer: Callable[[Iterable[dict]], float],
) -> list[np.ndarray]:
    groups = grouped_candidates(samples)
    ordered = sorted(
        groups.values(),
        key=lambda group: (
            -float(scorer(group.guesses)),
            _grid_key(group.grid),
        ),
    )
    return [np.asarray(group.grid, dtype=int) for group in ordered]


def _interleave(
    first: Iterable[np.ndarray],
    second: Iterable[np.ndarray],
) -> list[np.ndarray]:
    result = []
    seen = set()
    for pair in zip(first, second):
        for grid in pair:
            key = _grid_key(grid)
            if key in seen:
                continue
            seen.add(key)
            result.append(np.asarray(grid, dtype=int))
    return result


def _first_distinct(
    ranked: Iterable[np.ndarray],
    attempt1: np.ndarray,
) -> np.ndarray | None:
    for grid in ranked:
        if not np.array_equal(grid, attempt1):
            return np.asarray(grid, dtype=int)
    return None


def _first_agreed(
    primary: Iterable[np.ndarray],
    secondary: Iterable[np.ndarray],
    attempt1: np.ndarray,
    *,
    primary_limit: int = 3,
    secondary_limit: int = 2,
) -> np.ndarray | None:
    secondary_ranks = {
        _grid_key(grid): rank
        for rank, grid in enumerate(list(secondary)[:secondary_limit], start=1)
    }
    options = []
    for rank, grid in enumerate(list(primary)[:primary_limit], start=1):
        key = _grid_key(grid)
        other_rank = secondary_ranks.get(key)
        if other_rank is None or np.array_equal(grid, attempt1):
            continue
        options.append((rank + other_rank, rank, other_rank, key, grid))
    if not options:
        return None
    return np.asarray(min(options, key=lambda item: item[:4])[4], dtype=int)


def build_rankings(
    candidate_root: Path,
) -> dict[str, dict[str, list[np.ndarray]]]:
    samples = load_candidates(candidate_root, "base")
    rankings = {}
    for output_key, pool in samples.items():
        probability = _ranked_unique(
            pool,
            decoder.getter_full_probmul_3,
        )
        votes = _ranked_unique(pool, decoder.getter_kgmon)
        rankings[output_key] = {
            "probability": probability,
            "votes": votes,
            "interleaved": _interleave(probability, votes),
        }
    return rankings


def construct_policies(
    baseline: dict[str, tuple[np.ndarray, np.ndarray]],
    rankings: dict[str, dict[str, list[np.ndarray]]],
    protected: frozenset[str],
) -> dict[str, dict[str, tuple[np.ndarray, np.ndarray]]]:
    policies = {
        "control": dict(baseline),
    }
    for ranker in ("probability", "votes", "interleaved"):
        two_attempt = {}
        attempt2_only = {}
        agreement2 = {}
        for output_key, (attempt1, attempt2) in baseline.items():
            ranked = rankings.get(output_key, {}).get(ranker, [])
            if output_key in protected or not ranked:
                two_attempt[output_key] = (attempt1, attempt2)
                attempt2_only[output_key] = (attempt1, attempt2)
                agreement2[output_key] = (attempt1, attempt2)
                continue

            two_attempt[output_key] = (
                np.asarray(ranked[0], dtype=int),
                np.asarray(
                    next(
                        (
                            grid
                            for grid in ranked[1:]
                            if not np.array_equal(grid, ranked[0])
                        ),
                        ranked[0],
                    ),
                    dtype=int,
                ),
            )
            replacement = _first_distinct(ranked, attempt1)
            attempt2_only[output_key] = (
                attempt1,
                replacement if replacement is not None else attempt2,
            )
            primary = rankings[output_key]["probability"]
            secondary = rankings[output_key]["votes"]
            agreed = _first_agreed(primary, secondary, attempt1)
            agreement2[output_key] = (
                attempt1,
                agreed if agreed is not None else attempt2,
            )

        policies[f"{ranker}_two_attempt"] = two_attempt
        policies[f"{ranker}_attempt2_only"] = attempt2_only
        if ranker == "probability":
            policies["probability_votes_agreement_attempt2"] = agreement2
    return policies


def _evaluate(
    selected: dict[str, tuple[np.ndarray, np.ndarray]],
    baseline: dict[str, tuple[np.ndarray, np.ndarray]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    tasks: list[str],
) -> dict:
    score, solved = score_outputs(
        {key: list(value) for key, value in selected.items()},
        truth,
        weights,
        len(tasks),
    )
    control_score, control_solved = score_outputs(
        {key: list(value) for key, value in baseline.items()},
        truth,
        weights,
        len(tasks),
    )
    changed = [
        key
        for key in selected
        if not np.array_equal(selected[key][0], baseline[key][0])
        or not np.array_equal(selected[key][1], baseline[key][1])
    ]
    replacement2 = [
        key
        for key in selected
        if np.array_equal(selected[key][0], baseline[key][0])
        and not np.array_equal(selected[key][1], baseline[key][1])
    ]
    correct2 = sum(
        np.array_equal(selected[key][1], truth[key])
        for key in replacement2
    )
    selected_tasks = task_score_map(solved, weights)
    control_tasks = task_score_map(control_solved, weights)
    folds = []
    for fold in range(5):
        fold_tasks = [task for task in tasks if task_fold(task, 5) == fold]
        folds.append(
            {
                "fold": fold,
                "tasks": len(fold_tasks),
                "delta_points": 100.0
                * float(
                    np.mean(
                        [
                            selected_tasks.get(task, 0.0)
                            - control_tasks.get(task, 0.0)
                            for task in fold_tasks
                        ]
                    )
                ),
            }
        )
    return {
        "score": score,
        "control_score": control_score,
        "delta_points": score - control_score,
        "gained": sorted(solved - control_solved),
        "lost": sorted(control_solved - solved),
        "changed_outputs": len(changed),
        "attempt1_changes": sum(
            not np.array_equal(selected[key][0], baseline[key][0])
            for key in selected
        ),
        "attempt2_replacements": len(replacement2),
        "correct_attempt2_replacements": correct2,
        "attempt2_replacement_precision": (
            correct2 / len(replacement2) if replacement2 else 0.0
        ),
        "fold_deltas": folds,
    }


def audit() -> dict:
    baseline_submission = _load(DEFAULT_BASE_SUBMISSION)
    baseline = attempts_from_submission(baseline_submission)
    protected = protected_astra_keys(_load(DEFAULT_ASTRA_AUDIT))
    evaluation = _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    test = _load(ROOT / "input" / "arc-agi_test_challenges.json")
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    truth = {
        f"{task}_{index}": np.asarray(grid, dtype=int)
        for task, grids in solutions.items()
        for index, grid in enumerate(grids)
    }
    uniform = {
        key: 1.0 / len(solutions[key.rsplit("_", 1)[0]])
        for key in truth
    }
    task_weights, weight_manifest = build_test_matched_task_weights(
        evaluation,
        test,
    )
    matched = {
        f"{task}_{index}": task_weights[task] / len(grids)
        for task, grids in solutions.items()
        for index in range(len(grids))
    }
    rankings = build_rankings(DEFAULT_BASE_INFERENCE)
    policies = construct_policies(baseline, rankings, protected)
    results = {
        weight_name: {
            name: _evaluate(selected, baseline, truth, weights, list(solutions))
            for name, selected in policies.items()
        }
        for weight_name, weights in (
            ("uniform", uniform),
            ("hidden_test_matched", matched),
        )
    }

    safe_candidates = []
    for name in policies:
        if name == "control":
            continue
        rows = [results[weight_name][name] for weight_name in results]
        if all(
            not row["lost"]
            and not row["attempt1_changes"]
            and row["delta_points"] > 0
            for row in rows
        ):
            safe_candidates.append(name)
    eligible = any(
        len(results["uniform"][name]["gained"]) >= 2
        and results["uniform"][name]["attempt2_replacement_precision"] >= 0.5
        for name in safe_candidates
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_RANK_INTERLEAVE_AUDIT",
        "candidate_root": str(DEFAULT_BASE_INFERENCE),
        "control_submission": str(DEFAULT_BASE_SUBMISSION),
        "protected_astra_keys": sorted(protected),
        "weights": weight_manifest,
        "results": results,
        "safe_candidates": safe_candidates,
        "decision": {
            "eligible_for_dev": eligible,
            "status": (
                "held_for_independent_confirmation"
                if eligible
                else "reject_or_shadow_only"
            ),
            "promotion_gate": (
                "positive and zero-loss under uniform and test-matched "
                "weights; attempt 1 unchanged; at least two public gains; "
                "attempt-2 replacement precision at least 0.5"
            ),
        },
        "claim_boundary": (
            "Cached public-evaluation candidate replay. Labels score frozen "
            "policies only and do not enter ranking. No remote action."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for weight_name, rows in report["results"].items():
        print(weight_name)
        for name, row in rows.items():
            print(
                f"  {name}: delta={row['delta_points']:+.3f} "
                f"gain={len(row['gained'])} loss={len(row['lost'])} "
                f"a1_changes={row['attempt1_changes']} "
                f"a2_precision={row['attempt2_replacement_precision']:.3f}"
            )
    print(json.dumps(report["decision"], sort_keys=True))
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
