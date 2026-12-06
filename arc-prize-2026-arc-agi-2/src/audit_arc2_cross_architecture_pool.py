"""Audit conservative cross-pool selection for the ARC2 public evaluation set.

The incumbent submission and the two independent NVARC seed archives come from
different candidate runs. This script changes only ``attempt_2`` and keeps
``attempt_1`` fixed. It performs no model inference, training, Kaggle API
request, kernel push, or competition submission.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

import arc_decoder as D  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402
from audit_nvarc_candidates import (  # noqa: E402
    grouped_candidates,
    load_candidates,
    output_weights,
    paired_bootstrap,
    score_outputs,
    task_fold,
    task_score_map,
)

DEFAULT_BASE_SUBMISSION = ROOT / "research" / "submission_local_astra.json"
DEFAULT_BASE_INFERENCE = LOCAL_WORK / "full_eval_passA"
DEFAULT_ASTRA_AUDIT = ROOT / "research" / "ARC2_ASTRA_LOCAL_AUDIT.json"
DEFAULT_SEED0 = (
    ROOT
    / "research"
    / "vendor"
    / "nvarc-harness"
    / "runs"
    / "s0"
    / "cands_seed0.tar"
)
DEFAULT_SEED1 = (
    ROOT
    / "research"
    / "vendor"
    / "nvarc-harness"
    / "runs"
    / "s1"
    / "cands_seed1.tar"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_CROSS_ARCHITECTURE_POOL_20261031.json"
)


@dataclass(frozen=True)
class RankedGrid:
    grid: np.ndarray
    score: float


@dataclass(frozen=True)
class SeedPool:
    ranked: tuple[RankedGrid, ...]
    occurrence_counts: dict[tuple, int]
    best_ranks: dict[tuple, int]


@dataclass(frozen=True)
class PolicySpec:
    name: str
    mode: str
    source_seeds: tuple[int, ...] = ()
    support_seed: int | None = None
    min_occurrences: int = 0
    top_k: int = 1
    require_secondary_top_k: int | None = None
    max_confidence_quantile: float | None = None
    protect_astra: bool = True


POLICIES = (
    PolicySpec(
        "naive_seed0_top1_unprotected",
        "directional",
        source_seeds=(0,),
        protect_astra=False,
    ),
    PolicySpec(
        "unique_seed0_top1",
        "directional",
        source_seeds=(0,),
    ),
    PolicySpec(
        "unique_seed1_top1",
        "directional",
        source_seeds=(1,),
    ),
    PolicySpec(
        "directional_support_seed0_to_seed1",
        "directional",
        source_seeds=(0,),
        support_seed=1,
        min_occurrences=1,
    ),
    PolicySpec(
        "directional_support_seed1_to_seed0",
        "directional",
        source_seeds=(1,),
        support_seed=0,
        min_occurrences=1,
    ),
    PolicySpec(
        "symmetric_support",
        "symmetric_support",
        source_seeds=(0, 1),
        min_occurrences=1,
    ),
    PolicySpec(
        "symmetric_support_min2",
        "symmetric_support",
        source_seeds=(0, 1),
        min_occurrences=2,
    ),
    PolicySpec(
        "dual_top1_agreement",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=1,
    ),
    PolicySpec(
        "dual_top1_consensus_secondary_top2",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=1,
        require_secondary_top_k=2,
    ),
    PolicySpec(
        "dual_top2_consensus",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=2,
    ),
    PolicySpec(
        "dual_top2_consensus_secondary_top2",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=2,
        require_secondary_top_k=2,
    ),
    PolicySpec(
        "dual_top3_consensus_secondary_top2",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=3,
        require_secondary_top_k=2,
    ),
    PolicySpec(
        "dual_top4_consensus_secondary_top2",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=4,
        require_secondary_top_k=2,
    ),
    PolicySpec(
        "dual_top2_consensus_secondary_top2_low50",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=2,
        require_secondary_top_k=2,
        max_confidence_quantile=0.5,
    ),
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _grid_key(grid: np.ndarray) -> tuple:
    return D.hashable(np.asarray(grid))


def load_base_rankings(
    inference_dir: Path,
    challenges_path: Path,
    solutions_path: Path,
) -> tuple[
    dict[str, tuple[RankedGrid, ...]],
    dict[str, tuple[RankedGrid, ...]],
]:
    data = ArcDataset.from_file(challenges_path).load_replies(solutions_path)
    decoder = D.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(inference_dir))
    primary, secondary = decoder.split_passes(decoder.decoded_results)
    return (
        {
            key: tuple(
                RankedGrid(np.asarray(grid), float(score))
                for score, grid in D.ranked_kgmon(samples)
            )
            for key, samples in primary.items()
        },
        {
            key: tuple(
                RankedGrid(np.asarray(grid), float(score))
                for score, grid in D.ranked_kgmon(samples)
            )
            for key, samples in secondary.items()
        },
    )


def load_seed_pool(path: Path, run: str) -> dict[str, SeedPool]:
    candidates = load_candidates(path, run)
    pools: dict[str, SeedPool] = {}
    for output_key, samples in candidates.items():
        groups = sorted(
            grouped_candidates(samples).values(),
            key=lambda group: (-group.kgmon, _grid_key(group.grid)),
        )
        ranked = tuple(
            RankedGrid(np.asarray(group.grid), float(group.kgmon))
            for group in groups
        )
        occurrence_counts = Counter(
            _grid_key(sample["solution"]) for sample in samples.values()
        )
        best_ranks = {
            _grid_key(item.grid): rank
            for rank, item in enumerate(ranked, start=1)
        }
        pools[output_key] = SeedPool(
            ranked=ranked,
            occurrence_counts=dict(occurrence_counts),
            best_ranks=best_ranks,
        )
    return pools


def attempts_from_submission(
    submission: dict,
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    return {
        f"{task}_{index}": (
            np.asarray(output["attempt_1"]),
            np.asarray(output["attempt_2"]),
        )
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def protected_astra_keys(report: dict) -> frozenset[str]:
    keys = set()
    for raw_key in report.get("promoted_keys", []):
        task, index = raw_key.split(":")
        keys.add(f"{task}_{index}")
    return frozenset(keys)


def _confidence_threshold(
    primary: dict[str, tuple[RankedGrid, ...]],
    quantile: float,
) -> float:
    confidences = [
        ranked[0].score
        for ranked in primary.values()
        if ranked
    ]
    if not confidences:
        return -math.inf
    return float(np.quantile(confidences, quantile))


def _is_unique(
    grid: np.ndarray,
    attempt1: np.ndarray,
    attempt2: np.ndarray,
) -> bool:
    return not (
        np.array_equal(grid, attempt1)
        or np.array_equal(grid, attempt2)
    )


def _directional_options(
    source_seed: int,
    target_seed: int,
    pools: dict[int, dict[str, SeedPool]],
    output_key: str,
    min_occurrences: int,
) -> list[dict]:
    source = pools[source_seed].get(output_key)
    target = pools[target_seed].get(output_key)
    if source is None or target is None or not source.ranked:
        return []
    option = source.ranked[0]
    key = _grid_key(option.grid)
    occurrences = target.occurrence_counts.get(key, 0)
    if occurrences < min_occurrences:
        return []
    return [
        {
            "grid": option.grid,
            "source_seed": source_seed,
            "source_rank": 1,
            "source_score": option.score,
            "target_seed": target_seed,
            "target_occurrences": occurrences,
            "target_best_rank": target.best_ranks.get(key),
            "rank_sum": 1 + target.best_ranks.get(key, 10**6),
        }
    ]


def _dual_top_k_options(
    seed0: SeedPool,
    seed1: SeedPool,
    top_k: int,
) -> list[dict]:
    first = seed0.ranked[:top_k]
    second = seed1.ranked[:top_k]
    second_by_key = {_grid_key(item.grid): item for item in second}
    options = []
    for rank0, item in enumerate(first, start=1):
        other = second_by_key.get(_grid_key(item.grid))
        if other is None:
            continue
        rank1 = seed1.best_ranks[_grid_key(item.grid)]
        options.append(
            {
                "grid": item.grid,
                "source_seed": 0,
                "source_rank": rank0,
                "source_score": item.score,
                "target_seed": 1,
                "target_occurrences": seed1.occurrence_counts[
                    _grid_key(item.grid)
                ],
                "target_best_rank": rank1,
                "rank_sum": rank0 + rank1,
            }
        )
    return options


def _option_sort_key(option: dict) -> tuple:
    return (
        option["rank_sum"],
        -option["target_occurrences"],
        -option["source_score"],
        option["source_seed"],
        _grid_key(option["grid"]),
    )


def _choose_option(
    spec: PolicySpec,
    output_key: str,
    primary: dict[str, tuple[RankedGrid, ...]],
    secondary: dict[str, tuple[RankedGrid, ...]],
    pools: dict[int, dict[str, SeedPool]],
) -> tuple[dict | None, str]:
    primary_ranked = primary.get(output_key, ())
    if spec.max_confidence_quantile is not None:
        threshold = _confidence_threshold(
            primary, spec.max_confidence_quantile
        )
        if not primary_ranked or primary_ranked[0].score > threshold:
            return None, "confidence_gate"

    if spec.mode == "directional":
        source = pools[spec.source_seeds[0]].get(output_key)
        if source is None or not source.ranked:
            return None, "missing_source_pool"
        if spec.support_seed is None:
            item = source.ranked[0]
            options = [
                {
                    "grid": item.grid,
                    "source_seed": spec.source_seeds[0],
                    "source_rank": 1,
                    "source_score": item.score,
                    "target_seed": -1,
                    "target_occurrences": 0,
                    "target_best_rank": None,
                    "rank_sum": 1,
                }
            ]
        else:
            options = _directional_options(
                spec.source_seeds[0],
                spec.support_seed,
                pools,
                output_key,
                spec.min_occurrences,
            )
    elif spec.mode == "symmetric_support":
        options = []
        for source in spec.source_seeds:
            target = 1 - source
            options.extend(
                _directional_options(
                    source,
                    target,
                    pools,
                    output_key,
                    spec.min_occurrences,
                )
            )
    elif spec.mode == "dual_top_k":
        seed0 = pools[0].get(output_key)
        seed1 = pools[1].get(output_key)
        if seed0 is None or seed1 is None:
            return None, "missing_seed_pool"
        options = _dual_top_k_options(seed0, seed1, spec.top_k)
        if spec.require_secondary_top_k is not None:
            secondary_limit = spec.require_secondary_top_k
            secondary_keys = {
                _grid_key(item.grid)
                for item in secondary.get(output_key, ())[:secondary_limit]
            }
            options = [
                option
                for option in options
                if _grid_key(option["grid"]) in secondary_keys
            ]
    else:
        raise ValueError(f"unknown policy mode: {spec.mode}")

    if not options:
        return None, "no_supported_candidate"
    unique_options = {}
    for option in options:
        key = _grid_key(option["grid"])
        previous = unique_options.get(key)
        if previous is None or _option_sort_key(option) < _option_sort_key(
            previous
        ):
            unique_options[key] = option
    chosen = min(unique_options.values(), key=_option_sort_key)
    return chosen, "supported"


def select_policy(
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    primary: dict[str, tuple[RankedGrid, ...]],
    secondary: dict[str, tuple[RankedGrid, ...]],
    pools: dict[int, dict[str, SeedPool]],
    spec: PolicySpec,
    protected_keys: frozenset[str],
) -> tuple[
    dict[str, tuple[np.ndarray, np.ndarray]],
    list[dict],
]:
    selected = dict(base_attempts)
    decisions = []
    for output_key in sorted(base_attempts):
        attempt1, attempt2 = base_attempts[output_key]
        if spec.protect_astra and output_key in protected_keys:
            continue
        option, reason = _choose_option(
            spec,
            output_key,
            primary,
            secondary,
            pools,
        )
        if option is None:
            continue
        replacement = option["grid"]
        if not _is_unique(replacement, attempt1, attempt2):
            decisions.append(
                {
                    "output_key": output_key,
                    "status": "duplicate_incumbent",
                    "source_seed": option["source_seed"],
                    "target_occurrences": option["target_occurrences"],
                    "target_best_rank": option["target_best_rank"],
                }
            )
            continue
        selected[output_key] = (attempt1, np.asarray(replacement))
        decisions.append(
            {
                "output_key": output_key,
                "status": "replaced_attempt_2",
                "reason": reason,
                "source_seed": option["source_seed"],
                "source_rank": option["source_rank"],
                "source_score": option["source_score"],
                "target_seed": option["target_seed"],
                "target_occurrences": option["target_occurrences"],
                "target_best_rank": option["target_best_rank"],
            }
        )
    return selected, decisions


def _task_fold_deltas(
    selected_solved: set[str],
    baseline_solved: set[str],
    weights: dict[str, float],
    tasks: Iterable[str],
    folds: int = 5,
) -> list[dict]:
    selected_scores = task_score_map(selected_solved, weights)
    baseline_scores = task_score_map(baseline_solved, weights)
    rows = []
    for fold in range(folds):
        fold_tasks = [
            task for task in tasks if task_fold(task, folds) == fold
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


def _nested_top_k_selection(
    solved_by_top_k: dict[int, set[str]],
    baseline_solved: set[str],
    weights: dict[str, float],
    tasks: Iterable[str],
    folds: int = 5,
) -> dict:
    task_ids = sorted(tasks)
    solved_scores = {
        k: task_score_map(solved, weights)
        for k, solved in solved_by_top_k.items()
    }
    baseline_scores = task_score_map(baseline_solved, weights)
    heldout_scores: dict[str, float] = {}
    rows = []
    for fold in range(folds):
        train_tasks = [
            task for task in task_ids if task_fold(task, folds) != fold
        ]
        heldout_tasks = [
            task for task in task_ids if task_fold(task, folds) == fold
        ]
        candidates = []
        for top_k, scores in solved_scores.items():
            train_delta = 100.0 * float(
                np.mean(
                    [
                        scores.get(task, 0.0)
                        - baseline_scores.get(task, 0.0)
                        for task in train_tasks
                    ]
                )
            )
            candidates.append((train_delta, -top_k, top_k))
        _, _, selected_top_k = max(candidates)
        heldout_delta = 100.0 * float(
            np.mean(
                [
                    solved_scores[selected_top_k].get(task, 0.0)
                    - baseline_scores.get(task, 0.0)
                    for task in heldout_tasks
                ]
            )
        )
        heldout_scores.update(
            {
                task: solved_scores[selected_top_k].get(task, 0.0)
                for task in heldout_tasks
            }
        )
        rows.append(
            {
                "fold": fold,
                "selected_top_k": selected_top_k,
                "heldout_delta_points": heldout_delta,
                "heldout_tasks": len(heldout_tasks),
            }
        )
    baseline_oof = 100.0 * float(
        np.mean(
            [
                baseline_scores.get(task, 0.0)
                for task in task_ids
            ]
        )
    )
    oof = 100.0 * float(np.mean(list(heldout_scores.values())))
    return {
        "folds": rows,
        "nested_oof_score": oof,
        "baseline_score": baseline_oof,
        "nested_delta_points": oof - baseline_oof,
    }


def _valid_attempt(grid: np.ndarray) -> bool:
    return (
        grid.ndim == 2
        and 0 < grid.shape[0] <= 30
        and 0 < grid.shape[1] <= 30
        and np.issubdtype(grid.dtype, np.integer)
        and np.all((grid >= 0) & (grid <= 9))
    )


def _submission_shape_checks(
    selected: dict[str, tuple[np.ndarray, np.ndarray]],
    expected_keys: set[str],
) -> dict:
    return {
        "output_set_preserved": set(selected) == expected_keys,
        "two_attempts_per_output": all(
            len(attempts) == 2 for attempts in selected.values()
        ),
        "valid_grids": all(
            _valid_attempt(grid)
            for attempts in selected.values()
            for grid in attempts
        ),
    }


def audit(
    base_submission_path: Path = DEFAULT_BASE_SUBMISSION,
    base_inference_dir: Path = DEFAULT_BASE_INFERENCE,
    astra_audit_path: Path = DEFAULT_ASTRA_AUDIT,
    seed0_path: Path = DEFAULT_SEED0,
    seed1_path: Path = DEFAULT_SEED1,
    input_dir: Path = ROOT / "input",
    bootstrap_iterations: int = 20_000,
) -> dict:
    challenges_path = input_dir / "arc-agi_evaluation_challenges.json"
    solutions_path = input_dir / "arc-agi_evaluation_solutions.json"
    challenges = _read_json(challenges_path)
    solutions = _read_json(solutions_path)
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    base_submission = _read_json(base_submission_path)
    base_attempts = attempts_from_submission(base_submission)
    if set(base_attempts) != set(truth):
        raise RuntimeError("base submission output set differs from truth")

    primary, secondary = load_base_rankings(
        base_inference_dir,
        challenges_path,
        solutions_path,
    )
    pools = {
        0: load_seed_pool(seed0_path, "seed0"),
        1: load_seed_pool(seed1_path, "seed1"),
    }
    protected = protected_astra_keys(_read_json(astra_audit_path))

    baseline_score, baseline_solved = score_outputs(
        {
            key: list(attempts)
            for key, attempts in base_attempts.items()
        },
        truth,
        weights,
        len(solutions),
    )

    oracle_rows = {}
    for seed, pool in pools.items():
        pool_solved = {
            key
            for key, samples in pool.items()
            if any(
                np.array_equal(item.grid, truth[key])
                for item in samples.ranked
            )
        }
        oracle_solved = baseline_solved | pool_solved
        oracle_rows[f"seed{seed}"] = {
            "covered_outputs": len(pool),
            "candidate_oracle_outputs": len(pool_solved),
            "union_oracle_outputs": len(oracle_solved),
            "union_oracle_score": (
                100.0
                * sum(weights[key] for key in oracle_solved)
                / len(solutions)
            ),
            "oracle_gain_over_control": sorted(
                oracle_solved - baseline_solved
            ),
        }
    union_oracle = baseline_solved | {
        key
        for pool in pools.values()
        for key, samples in pool.items()
        if any(
            np.array_equal(item.grid, truth[key])
            for item in samples.ranked
        )
    }

    strategy_rows = [
        {
            "name": "control",
            "score": baseline_score,
            "solved_outputs": len(baseline_solved),
            "solved": sorted(baseline_solved),
            "gained": [],
            "lost": [],
            "changed_outputs": [],
            "replacement_precision": None,
            "paired_baseline": None,
            "fold_deltas": [
                {
                    "fold": fold,
                    "tasks": sum(
                        task_fold(task, 5) == fold
                        for task in solutions
                    ),
                    "delta_points": 0.0,
                    "tasks_gained": 0,
                    "tasks_lost": 0,
                }
                for fold in range(5)
            ],
            "shape_checks": _submission_shape_checks(
                base_attempts, set(truth)
            ),
        }
    ]

    for spec in POLICIES:
        selected, decisions = select_policy(
            base_attempts,
            primary,
            secondary,
            pools,
            spec,
            protected,
        )
        score, solved = score_outputs(
            {
                key: list(attempts)
                for key, attempts in selected.items()
            },
            truth,
            weights,
            len(solutions),
        )
        changed = [
            row
            for row in decisions
            if row["status"] == "replaced_attempt_2"
        ]
        diagnostic_rows = []
        for row in changed:
            key = row["output_key"]
            attempt1, attempt2 = base_attempts[key]
            replacement = selected[key][1]
            diagnostic_rows.append(
                {
                    **row,
                    "attempt_1_correct": bool(
                        np.array_equal(attempt1, truth[key])
                    ),
                    "attempt_2_correct": bool(
                        np.array_equal(attempt2, truth[key])
                    ),
                    "replacement_correct": bool(
                        np.array_equal(replacement, truth[key])
                    ),
                }
            )
        correct_replacements = sum(
            row["replacement_correct"] for row in diagnostic_rows
        )
        strategy_rows.append(
            {
                "name": spec.name,
                "score": score,
                "delta_points": score - baseline_score,
                "solved_outputs": len(solved),
                "solved": sorted(solved),
                "gained": sorted(solved - baseline_solved),
                "lost": sorted(baseline_solved - solved),
                "changed_outputs": len(changed),
                "correct_replacements": correct_replacements,
                "replacement_precision": (
                    correct_replacements / len(changed)
                    if changed
                    else 0.0
                ),
                "decisions": diagnostic_rows,
                "duplicate_incumbent": [
                    row["output_key"]
                    for row in decisions
                    if row["status"] == "duplicate_incumbent"
                ],
                "paired_baseline": paired_bootstrap(
                    solved,
                    baseline_solved,
                    weights,
                    len(solutions),
                    iterations=bootstrap_iterations,
                ),
                "fold_deltas": _task_fold_deltas(
                    solved,
                    baseline_solved,
                    weights,
                    solutions,
                ),
                "shape_checks": _submission_shape_checks(
                    selected, set(truth)
                ),
            }
        )

    by_name = {row["name"]: row for row in strategy_rows}
    nested_top_k = _nested_top_k_selection(
        {
            top_k: set(
                by_name[
                    f"dual_top{top_k}_consensus_secondary_top2"
                ]["solved"]
            )
            for top_k in (1, 2, 3, 4)
        },
        baseline_solved,
        weights,
        solutions,
    )
    strict = by_name["dual_top1_agreement"]
    broad = by_name["symmetric_support"]
    guarded = by_name["dual_top3_consensus_secondary_top2"]
    confirmed = [
        row
        for row in strategy_rows
        if row["name"] != "control"
        and row["delta_points"] >= 2.5
        and not row["lost"]
        and row["paired_baseline"][
            "bootstrap_95_ci_points"
        ][0]
        > 0
        and row["replacement_precision"] >= 0.25
    ]
    checks = {
        "base_output_count_172": len(base_attempts) == 172,
        "base_score_reproduced": math.isclose(
            baseline_score,
            27.777777777777775,
            rel_tol=0.0,
            abs_tol=1e-9,
        ),
        "two_seed_pools_loaded": set(pools) == {0, 1},
        "astra_promotions_protected": "0934a4d8_0" in protected,
        "strict_rule_has_no_loss": not strict["lost"],
        "broad_rule_has_no_loss": not broad["lost"],
        "guarded_rule_has_no_loss": not guarded["lost"],
        "nested_top_k_delta_positive": (
            nested_top_k["nested_delta_points"] > 0
        ),
        "all_shape_checks_pass": all(
            all(row["shape_checks"].values())
            for row in strategy_rows
        ),
        "mde_gate_has_candidate": bool(confirmed),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_CROSS_ARCHITECTURE_POOL",
        "inputs": {
            "base_submission": str(base_submission_path.resolve()),
            "base_inference_dir": str(base_inference_dir.resolve()),
            "astra_audit": str(astra_audit_path.resolve()),
            "seed0": str(seed0_path.resolve()),
            "seed1": str(seed1_path.resolve()),
        },
        "task_count": len(challenges),
        "output_count": len(truth),
        "protected_astra_outputs": sorted(protected),
        "control": {
            "score": baseline_score,
            "solved_outputs": len(baseline_solved),
            "solved": sorted(baseline_solved),
        },
        "oracle": {
            "per_seed": oracle_rows,
            "union_outputs": len(union_oracle),
            "union_score": (
                100.0
                * sum(weights[key] for key in union_oracle)
                / len(solutions)
            ),
            "union_gain_outputs": sorted(
                union_oracle - baseline_solved
            ),
        },
        "strategies": strategy_rows,
        "nested_top_k_selection": nested_top_k,
        "checks": checks,
        "decision": {
            "strictest_rule": {
                "name": strict["name"],
                "delta_points": strict["delta_points"],
                "gained": strict["gained"],
                "changed_outputs": strict["changed_outputs"],
            },
            "broad_rule": {
                "name": broad["name"],
                "delta_points": broad["delta_points"],
                "gained": broad["gained"],
                "changed_outputs": broad["changed_outputs"],
                "replacement_precision": broad["replacement_precision"],
            },
            "guarded_rule": {
                "name": guarded["name"],
                "delta_points": guarded["delta_points"],
                "gained": guarded["gained"],
                "changed_outputs": guarded["changed_outputs"],
                "replacement_precision": guarded["replacement_precision"],
            },
            "eligible_for_dev": bool(confirmed),
            "status": (
                "eligible_for_user_review"
                if confirmed
                else "held_no_dev_request"
            ),
        },
        "claim_boundary": (
            "Retrospective public-evaluation audit. The cross-pool "
            "complementarity was observed before this confirmation pass, "
            "so its headline remains subject to selection optimism. Hidden "
            "transfer is unproven."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--base-submission",
        type=Path,
        default=DEFAULT_BASE_SUBMISSION,
    )
    parser.add_argument(
        "--base-inference-dir",
        type=Path,
        default=DEFAULT_BASE_INFERENCE,
    )
    parser.add_argument(
        "--astra-audit",
        type=Path,
        default=DEFAULT_ASTRA_AUDIT,
    )
    parser.add_argument("--seed0", type=Path, default=DEFAULT_SEED0)
    parser.add_argument("--seed1", type=Path, default=DEFAULT_SEED1)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--bootstrap-iterations", type=int, default=20_000)
    args = parser.parse_args()

    report = audit(
        base_submission_path=args.base_submission,
        base_inference_dir=args.base_inference_dir,
        astra_audit_path=args.astra_audit,
        seed0_path=args.seed0,
        seed1_path=args.seed1,
        input_dir=args.input_dir,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for row in report["strategies"]:
        paired = row["paired_baseline"]
        changed_count = (
            len(row["changed_outputs"])
            if isinstance(row["changed_outputs"], list)
            else row["changed_outputs"]
        )
        interval = (
            "control"
            if paired is None
            else (
                f"[{paired['bootstrap_95_ci_points'][0]:+.3f}, "
                f"{paired['bootstrap_95_ci_points'][1]:+.3f}]"
            )
        )
        print(
            f"{row['name']:49s} "
            f"score={row['score']:7.3f} "
            f"delta={row.get('delta_points', 0.0):+7.3f} "
            f"changed={changed_count:3d} "
            f"gain={len(row['gained']):2d} "
            f"loss={len(row['lost']):2d} "
            f"CI={interval}"
        )
    print(
        f"oracle_union={report['oracle']['union_score']:.3f} "
        f"gain={len(report['oracle']['union_gain_outputs'])}"
    )
    print(
        f"decision={report['decision']['status']} "
        f"eligible_for_dev={report['decision']['eligible_for_dev']}"
    )
    print("wrote", args.output)
    if not all(report["checks"].values()):
        # The MDE gate is allowed to fail; this command verifies the audit, not
        # that a promising candidate necessarily exists.
        audit_only_checks = {
            key: value
            for key, value in report["checks"].items()
            if key != "mde_gate_has_candidate"
        }
        if not all(audit_only_checks.values()):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
