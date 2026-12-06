"""Task-disjoint audit of a small cross-pool ARC2 reranker.

This is a selector audit only. It performs no GPU inference, training of the
competition model, Kaggle request, kernel push, or submission.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_INFERENCE,
    DEFAULT_BASE_SUBMISSION,
    DEFAULT_SEED0,
    DEFAULT_SEED1,
    _grid_key,
    _read_json,
    attempts_from_submission,
    load_base_rankings,
    load_seed_pool,
    output_weights,
    paired_bootstrap,
    protected_astra_keys,
    score_outputs,
)

DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_CROSS_POOL_RERANKER_20261031.json"
)
SOURCE_NAMES = ("pass_a", "pass_b", "seed0", "seed1")


def salted_task_fold(task: str, salt: str, folds: int = 5) -> int:
    digest = hashlib.sha256(f"{salt}|{task}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % folds


def _ranked_source(
    source: str,
    output_key: str,
    primary,
    secondary,
    seed_pools,
) -> list[tuple[int, float, np.ndarray]]:
    if source == "pass_a":
        ranked = primary.get(output_key, ())
    elif source == "pass_b":
        ranked = secondary.get(output_key, ())
    else:
        pool = seed_pools[0 if source == "seed0" else 1].get(output_key)
        ranked = pool.ranked if pool is not None else ()
    return [
        (rank, float(item.score), np.asarray(item.grid))
        for rank, item in enumerate(ranked, start=1)
    ]


def _candidate_features(
    *,
    output_key: str,
    candidate: dict,
    attempt1: np.ndarray,
    attempt2: np.ndarray,
    primary,
    secondary,
    seed_pools,
) -> dict[str, float]:
    ranks = candidate["ranks"]
    deltas = candidate["deltas"]
    occurrences = candidate["occurrences"]
    primary_ranked = primary.get(output_key, ())
    secondary_ranked = secondary.get(output_key, ())
    features = {
        f"rank_{source}": float(ranks.get(source, 51))
        for source in SOURCE_NAMES
    }
    features.update(
        {
            f"present_{source}": float(source in ranks)
            for source in SOURCE_NAMES
        }
    )
    features.update(
        {
            f"reciprocal_rank_{source}": (
                1.0 / ranks[source] if source in ranks else 0.0
            )
            for source in SOURCE_NAMES
        }
    )
    features.update(
        {
            f"score_delta_{source}": float(
                deltas.get(source, -51.0)
            )
            for source in SOURCE_NAMES
        }
    )
    features.update(
        {
            f"support_{source}": math.log1p(
                occurrences.get(source, 0)
            )
            for source in ("seed0", "seed1")
        }
    )
    features.update(
        {
            "top1_votes": float(
                sum(rank == 1 for rank in ranks.values())
            ),
            "top2_votes": float(
                sum(rank <= 2 for rank in ranks.values())
            ),
            "reciprocal_rank_sum": float(
                sum(1.0 / rank for rank in ranks.values())
            ),
            "best_rank": float(
                min(ranks.values()) if ranks else 51
            ),
            "rank_sum": float(sum(ranks.values())),
            "source_coverage": float(len(ranks)),
            "is_attempt1": float(
                np.array_equal(candidate["grid"], attempt1)
            ),
            "is_attempt2": float(
                np.array_equal(candidate["grid"], attempt2)
            ),
            "same_attempt1_shape": float(
                candidate["grid"].shape == attempt1.shape
            ),
            "pass_a_candidate_count": float(
                len(primary_ranked)
            ),
            "pass_b_candidate_count": float(
                len(secondary_ranked)
            ),
            "pass_a_b_top1_agree": float(
                bool(primary_ranked)
                and bool(secondary_ranked)
                and np.array_equal(
                    primary_ranked[0].grid,
                    secondary_ranked[0].grid,
                )
            ),
        }
    )
    return features


def build_candidate_rows(
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    truth: dict[str, np.ndarray],
    primary,
    secondary,
    seed_pools,
    *,
    top_per_source: int = 10,
) -> dict[str, list[dict]]:
    """Build the candidate universe with answer-free features.

    Ground truth contributes only the training label; it is not present in the
    feature dictionary used by the model.
    """
    rows_by_output: dict[str, list[dict]] = defaultdict(list)
    for output_key, (attempt1, attempt2) in base_attempts.items():
        candidates: dict[tuple, dict] = {}
        for source in SOURCE_NAMES:
            ranked = _ranked_source(
                source,
                output_key,
                primary,
                secondary,
                seed_pools,
            )
            top_score = ranked[0][1] if ranked else 0.0
            for rank, score, grid in ranked[:top_per_source]:
                key = _grid_key(grid)
                entry = candidates.setdefault(
                    key,
                    {
                        "grid": grid,
                        "ranks": {},
                        "deltas": {},
                        "occurrences": {},
                    },
                )
                entry["ranks"][source] = rank
                entry["deltas"][source] = score - top_score

        for seed, source in ((0, "seed0"), (1, "seed1")):
            pool = seed_pools[seed].get(output_key)
            if pool is None:
                continue
            for key, count in pool.occurrence_counts.items():
                if key in candidates:
                    candidates[key]["occurrences"][source] = count

        for grid in (attempt1, attempt2):
            key = _grid_key(grid)
            candidates.setdefault(
                key,
                {
                    "grid": np.asarray(grid),
                    "ranks": {},
                    "deltas": {},
                    "occurrences": {},
                },
            )

        for candidate in candidates.values():
            candidate["features"] = _candidate_features(
                output_key=output_key,
                candidate=candidate,
                attempt1=attempt1,
                attempt2=attempt2,
                primary=primary,
                secondary=secondary,
                seed_pools=seed_pools,
            )
            candidate["label"] = int(
                np.array_equal(candidate["grid"], truth[output_key])
            )
            rows_by_output[output_key].append(candidate)
    return dict(rows_by_output)


def _mode_accepts(mode: str, row: dict) -> bool:
    features = row["features"]
    if mode == "open":
        return True
    if mode == "any_seed_top2":
        return (
            features["rank_seed0"] <= 2
            or features["rank_seed1"] <= 2
        )
    if mode == "both_seed_top2":
        return (
            features["rank_seed0"] <= 2
            and features["rank_seed1"] <= 2
        )
    raise ValueError(f"unknown mode: {mode}")


def cross_fit_probabilities(
    rows_by_output: dict[str, list[dict]],
    *,
    salt: str,
    c_value: float,
    folds: int = 5,
    random_state: int = 20261031,
) -> dict[tuple[str, tuple], float]:
    probabilities: dict[tuple[str, tuple], float] = {}
    for fold in range(folds):
        train = [
            row
            for output_key, rows in rows_by_output.items()
            if salted_task_fold(
                output_key.rsplit("_", 1)[0],
                salt,
                folds,
            )
            != fold
            for row in rows
        ]
        test = [
            (output_key, row)
            for output_key, rows in rows_by_output.items()
            if salted_task_fold(
                output_key.rsplit("_", 1)[0],
                salt,
                folds,
            )
            == fold
            for row in rows
        ]
        if not train or not test:
            continue
        feature_names = sorted(train[0]["features"])
        x_train = np.asarray(
            [
                [row["features"][name] for name in feature_names]
                for row in train
            ]
        )
        y_train = np.asarray([row["label"] for row in train])
        model = make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=c_value,
                class_weight="balanced",
                max_iter=4000,
                random_state=random_state,
            ),
        )
        model.fit(x_train, y_train)
        x_test = np.asarray(
            [
                [row["features"][name] for name in feature_names]
                for _, row in test
            ]
        )
        predicted = model.predict_proba(x_test)[:, 1]
        for (output_key, row), probability in zip(
            test,
            predicted,
            strict=True,
        ):
            probabilities[
                (output_key, _grid_key(row["grid"]))
            ] = float(probability)
    return probabilities


def select_with_probabilities(
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    rows_by_output: dict[str, list[dict]],
    probabilities: dict[tuple[str, tuple], float],
    protected_keys: frozenset[str],
    *,
    mode: str,
) -> tuple[
    dict[str, tuple[np.ndarray, np.ndarray]],
    list[str],
]:
    selected = {}
    changed = []
    for output_key, (attempt1, attempt2) in base_attempts.items():
        if output_key in protected_keys:
            selected[output_key] = (attempt1, attempt2)
            continue
        options = [
            (
                probabilities[
                    (output_key, _grid_key(row["grid"]))
                ],
                row,
            )
            for row in rows_by_output[output_key]
            if not np.array_equal(row["grid"], attempt1)
            and _mode_accepts(mode, row)
        ]
        options.sort(
            key=lambda item: (
                -item[0],
                -item[1]["features"]["source_coverage"],
                _grid_key(item[1]["grid"]),
            )
        )
        if not options:
            selected[output_key] = (attempt1, attempt2)
            continue
        replacement = np.asarray(options[0][1]["grid"])
        selected[output_key] = (attempt1, replacement)
        if not np.array_equal(replacement, attempt2):
            changed.append(output_key)
    return selected, changed


def evaluate_partition(
    *,
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    rows_by_output: dict[str, list[dict]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    protected_keys: frozenset[str],
    salt: str,
    c_value: float,
    mode: str,
) -> dict:
    task_count = len(
        {key.rsplit("_", 1)[0] for key in truth}
    )
    probabilities = cross_fit_probabilities(
        rows_by_output,
        salt=salt,
        c_value=c_value,
    )
    selected, changed = select_with_probabilities(
        base_attempts,
        rows_by_output,
        probabilities,
        protected_keys,
        mode=mode,
    )
    baseline_score, baseline_solved = score_outputs(
        {
            key: list(attempts)
            for key, attempts in base_attempts.items()
        },
        truth,
        weights,
        task_count,
    )
    score, solved = score_outputs(
        {
            key: list(attempts)
            for key, attempts in selected.items()
        },
        truth,
        weights,
        task_count,
    )
    correct_replacements = sum(
        np.array_equal(selected[key][1], truth[key])
        and not np.array_equal(base_attempts[key][1], truth[key])
        for key in changed
    )
    return {
        "salt": salt,
        "score": score,
        "delta_points": score - baseline_score,
        "changed_outputs": len(changed),
        "correct_replacements": correct_replacements,
        "replacement_precision": (
            correct_replacements / len(changed) if changed else 0.0
        ),
        "gained": sorted(solved - baseline_solved),
        "lost": sorted(baseline_solved - solved),
        "solved": sorted(solved),
        "selected": selected,
    }


def summarize_partitions(partitions: list[dict]) -> dict:
    deltas = np.asarray(
        [row["delta_points"] for row in partitions]
    )
    losses = [len(row["lost"]) for row in partitions]
    gains = [len(row["gained"]) for row in partitions]
    precisions = [
        row["replacement_precision"] for row in partitions
    ]
    changed = [row["changed_outputs"] for row in partitions]
    return {
        "partitions": len(partitions),
        "mean_delta_points": float(np.mean(deltas)),
        "median_delta_points": float(np.median(deltas)),
        "min_delta_points": float(np.min(deltas)),
        "max_delta_points": float(np.max(deltas)),
        "deltas": [float(value) for value in deltas],
        "gains": gains,
        "losses": losses,
        "replacement_precision": precisions,
        "changed_outputs": changed,
        "mean_replacement_precision": float(np.mean(precisions)),
        "max_loss_outputs": int(max(losses)),
        "all_partitions_positive": bool(np.all(deltas > 0)),
    }


def audit(
    *,
    base_submission_path: Path = DEFAULT_BASE_SUBMISSION,
    base_inference_dir: Path = DEFAULT_BASE_INFERENCE,
    astra_audit_path: Path = DEFAULT_ASTRA_AUDIT,
    seed0_path: Path = DEFAULT_SEED0,
    seed1_path: Path = DEFAULT_SEED1,
    input_dir: Path = ROOT / "input",
    repetitions: int = 10,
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
    primary, secondary = load_base_rankings(
        base_inference_dir,
        input_dir / "arc-agi_evaluation_challenges.json",
        input_dir / "arc-agi_evaluation_solutions.json",
    )
    seed_pools = {
        0: load_seed_pool(seed0_path, "seed0"),
        1: load_seed_pool(seed1_path, "seed1"),
    }
    protected = protected_astra_keys(
        _read_json(astra_audit_path)
    )
    rows_by_output = build_candidate_rows(
        base_attempts,
        truth,
        primary,
        secondary,
        seed_pools,
    )

    grid = []
    for c_value in (0.01, 0.03, 0.1):
        for mode in ("open", "any_seed_top2", "both_seed_top2"):
            partitions = [
                evaluate_partition(
                    base_attempts=base_attempts,
                    rows_by_output=rows_by_output,
                    truth=truth,
                    weights=weights,
                    protected_keys=protected,
                    salt=f"cross-pool-{repetition}",
                    c_value=c_value,
                    mode=mode,
                )
                for repetition in range(repetitions)
            ]
            summary = summarize_partitions(partitions)
            grid.append(
                {
                    "c_value": c_value,
                    "mode": mode,
                    **summary,
                }
            )

    primary_key = {
        "c_value": 0.01,
        "mode": "open",
    }
    primary_row = next(
        row
        for row in grid
        if row["c_value"] == primary_key["c_value"]
        and row["mode"] == primary_key["mode"]
    )
    canonical = evaluate_partition(
        base_attempts=base_attempts,
        rows_by_output=rows_by_output,
        truth=truth,
        weights=weights,
        protected_keys=protected,
        salt="cross-pool-canonical",
        c_value=primary_key["c_value"],
        mode=primary_key["mode"],
    )
    _, solved_control = score_outputs(
        {
            key: list(attempts)
            for key, attempts in base_attempts.items()
        },
        truth,
        weights,
        len(truth),
    )
    canonical_bootstrap = paired_bootstrap(
        set(canonical["solved"]),
        solved_control,
        weights,
        len(solutions),
        iterations=bootstrap_iterations,
    )

    checks = {
        "candidate_rows_present": all(
            rows_by_output[key] for key in base_attempts
        ),
        "attempts_cover_all_outputs": set(base_attempts) == set(
            truth
        ),
        "astra_promotions_protected": "0934a4d8_0" in protected,
        "primary_mean_delta_meets_mde": (
            primary_row["mean_delta_points"] >= 2.5
        ),
        "primary_all_partitions_positive": primary_row[
            "all_partitions_positive"
        ],
        "primary_max_loss_at_most_one": (
            primary_row["max_loss_outputs"] <= 1
        ),
        "primary_precision_at_least_10pct": (
            primary_row["mean_replacement_precision"] >= 0.10
        ),
        "canonical_bootstrap_lower_positive": (
            canonical_bootstrap["bootstrap_95_ci_points"][0] > 0
        ),
        "independent_panel_confirmed": False,
    }
    eligible = all(
        value
        for key, value in checks.items()
        if key != "independent_panel_confirmed"
    ) and checks["independent_panel_confirmed"]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_CROSS_POOL_RERANKER",
        "inputs": {
            "base_submission": str(base_submission_path.resolve()),
            "base_inference_dir": str(base_inference_dir.resolve()),
            "astra_audit": str(astra_audit_path.resolve()),
            "seed0": str(seed0_path.resolve()),
            "seed1": str(seed1_path.resolve()),
        },
        "candidate_rows": sum(
            len(rows) for rows in rows_by_output.values()
        ),
        "positive_rows": sum(
            row["label"]
            for rows in rows_by_output.values()
            for row in rows
        ),
        "grid": grid,
        "canonical": {
            key: value
            for key, value in canonical.items()
            if key != "selected"
        },
        "canonical_bootstrap": canonical_bootstrap,
        "checks": checks,
        "decision": {
            "eligible_for_dev": eligible,
            "status": (
                "held_requires_independent_panel"
                if not eligible
                else "eligible_for_user_review"
            ),
            "reason": (
                "No transformed or otherwise held-out task panel has "
                "confirmed the selector."
                if not checks["independent_panel_confirmed"]
                else "All preregistered gates passed."
            ),
        },
        "claim_boundary": (
            "Task-disjoint public-evaluation OOF selector audit. The "
            "candidate pool and margin were observed before this audit. "
            "Results are not hidden-score evidence."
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
    parser.add_argument("--repetitions", type=int, default=10)
    parser.add_argument("--bootstrap-iterations", type=int, default=20_000)
    args = parser.parse_args()
    report = audit(
        base_submission_path=args.base_submission,
        base_inference_dir=args.base_inference_dir,
        astra_audit_path=args.astra_audit,
        seed0_path=args.seed0,
        seed1_path=args.seed1,
        input_dir=args.input_dir,
        repetitions=args.repetitions,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for row in report["grid"]:
        print(
            f"C={row['c_value']:.2f} mode={row['mode']:<15s} "
            f"mean={row['mean_delta_points']:+.3f} "
            f"min={row['min_delta_points']:+.3f} "
            f"max_loss={row['max_loss_outputs']} "
            f"precision={row['mean_replacement_precision']:.3f}"
        )
    print(
        "canonical "
        f"delta={report['canonical']['delta_points']:+.3f} "
        f"CI={report['canonical_bootstrap']['bootstrap_95_ci_points']}"
    )
    print("decision=", report["decision"])
    print("wrote", args.output)


if __name__ == "__main__":
    main()
