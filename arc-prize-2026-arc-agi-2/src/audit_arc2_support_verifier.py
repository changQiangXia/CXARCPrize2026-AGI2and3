"""Task-disjoint audit of a small ARC2 support-verifier reranker.

The script is CPU-only. It never trains the competition model, calls Kaggle,
pushes a kernel, uploads a dataset, or submits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_INFERENCE,
    DEFAULT_BASE_SUBMISSION,
    _grid_key,
    _read_json,
    attempts_from_submission,
    load_base_rankings,
    output_weights,
    paired_bootstrap,
    protected_astra_keys,
    score_outputs,
)
from audit_arc2_pixel_consensus import (  # noqa: E402
    pixel_consensus,
    pixel_supermajority,
)

DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_SUPPORT_VERIFIER_RERANKER_20261031.json"
)
RULE_NAMES = (
    "source",
    "fallback_attempt2",
    "majority_top2",
    "weighted_top4",
    "supermajority_top2",
    "supermajority_top4",
)


def salted_task_fold(task: str, salt: str, folds: int = 5) -> int:
    digest = hashlib.sha256(f"{salt}|{task}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % folds


def _rank_and_delta(ranked, grid: np.ndarray) -> tuple[int, float]:
    if not ranked:
        return 51, -51.0
    top_score = float(ranked[0].score)
    for rank, item in enumerate(ranked, start=1):
        if np.array_equal(np.asarray(item.grid), grid):
            return rank, float(item.score) - top_score
    return 51, -51.0


def _components(mask: np.ndarray) -> list[int]:
    if not mask.any():
        return []
    seen = np.zeros_like(mask, dtype=bool)
    rows, columns = mask.shape
    sizes = []
    for start_row, start_column in zip(*np.where(mask)):
        if seen[start_row, start_column]:
            continue
        stack = [(int(start_row), int(start_column))]
        seen[start_row, start_column] = True
        size = 0
        while stack:
            row, column = stack.pop()
            size += 1
            for delta_row, delta_column in (
                (-1, 0),
                (1, 0),
                (0, -1),
                (0, 1),
            ):
                next_row = row + delta_row
                next_column = column + delta_column
                if (
                    0 <= next_row < rows
                    and 0 <= next_column < columns
                    and mask[next_row, next_column]
                    and not seen[next_row, next_column]
                ):
                    seen[next_row, next_column] = True
                    stack.append((next_row, next_column))
        sizes.append(size)
    return sizes


def _histogram_distance(
    first: np.ndarray,
    second: np.ndarray,
) -> float:
    if first.shape != second.shape:
        return 1.0
    first_counts = np.bincount(first.ravel(), minlength=10)
    second_counts = np.bincount(second.ravel(), minlength=10)
    return float(
        np.abs(first_counts - second_counts).sum()
        / (2.0 * first.size)
    )


def _candidate_features(
    candidate: np.ndarray,
    *,
    attempt1: np.ndarray,
    attempt2: np.ndarray,
    pass_a,
    pass_b,
    rules: tuple[str, ...],
) -> dict[str, float]:
    rank_a, delta_a = _rank_and_delta(pass_a, candidate)
    rank_b, delta_b = _rank_and_delta(pass_b, candidate)
    same_shape_a2 = candidate.shape == attempt2.shape
    same_shape_a1 = candidate.shape == attempt1.shape
    source_top2 = [
        np.asarray(item.grid)
        for item in list(pass_a[:2]) + list(pass_b[:2])
        if np.asarray(item.grid).shape == candidate.shape
    ]
    if source_top2:
        stack = np.stack(source_top2)
        support = np.zeros(candidate.shape, dtype=float)
        for row in range(candidate.shape[0]):
            for column in range(candidate.shape[1]):
                support[row, column] = np.sum(
                    stack[:, row, column] == candidate[row, column]
                )
        mean_support = float(support.mean())
        support_two = float(np.mean(support >= 2))
        support_three = float(np.mean(support >= 3))
    else:
        mean_support = 0.0
        support_two = 0.0
        support_three = 0.0
    if same_shape_a2:
        diff = candidate != attempt2
        changed_ratio = float(diff.mean())
        component_sizes = _components(diff)
        component_count = float(len(component_sizes))
        largest_component = float(
            max(component_sizes) / diff.sum()
            if component_sizes and diff.any()
            else 0.0
        )
        distance_a2 = changed_ratio
        histogram_a2 = _histogram_distance(candidate, attempt2)
    else:
        changed_ratio = 1.0
        component_count = 0.0
        largest_component = 0.0
        distance_a2 = 1.0
        histogram_a2 = 1.0
    distance_a1 = (
        float(np.mean(candidate != attempt1))
        if same_shape_a1
        else 1.0
    )
    features = {
        "rank_a": float(rank_a),
        "rank_b": float(rank_b),
        "present_a": float(rank_a <= 50),
        "present_b": float(rank_b <= 50),
        "reciprocal_rank_a": 1.0 / rank_a if rank_a <= 50 else 0.0,
        "reciprocal_rank_b": 1.0 / rank_b if rank_b <= 50 else 0.0,
        "score_delta_a": float(delta_a),
        "score_delta_b": float(delta_b),
        "exact_source_coverage": float(
            (rank_a <= 50) + (rank_b <= 50)
        ),
        "is_attempt1": float(np.array_equal(candidate, attempt1)),
        "is_attempt2": float(np.array_equal(candidate, attempt2)),
        "same_shape_attempt1": float(same_shape_a1),
        "same_shape_attempt2": float(same_shape_a2),
        "changed_ratio_a2": changed_ratio,
        "distance_attempt1": distance_a1,
        "histogram_distance_a2": histogram_a2,
        "component_count": component_count,
        "largest_component_fraction": largest_component,
        "mean_top2_support": mean_support,
        "fraction_support_ge2": support_two,
        "fraction_support_ge3": support_three,
        "area_log": math.log1p(float(candidate.size)),
    }
    for rule in RULE_NAMES:
        features[f"rule_{rule}"] = float(rule in rules)
    return features


def build_candidates(
    *,
    attempt1: np.ndarray,
    attempt2: np.ndarray,
    pass_a,
    pass_b,
    truth: np.ndarray,
) -> list[dict]:
    entries: dict[tuple, dict] = {}

    def add(grid: np.ndarray, rule: str) -> None:
        value = np.asarray(grid)
        key = _grid_key(value)
        entry = entries.setdefault(
            key,
            {
                "grid": value,
                "rules": set(),
            },
        )
        entry["rules"].add(rule)

    for item in list(pass_a[:6]) + list(pass_b[:6]):
        add(np.asarray(item.grid), "source")
    top2_a = [np.asarray(item.grid) for item in pass_a[:2]]
    top2_b = [np.asarray(item.grid) for item in pass_b[:2]]
    top4_a = [np.asarray(item.grid) for item in pass_a[:4]]
    top4_b = [np.asarray(item.grid) for item in pass_b[:4]]
    top2 = top2_a + top2_b
    top4 = top4_a + top4_b
    add(
        pixel_consensus(
            top2,
            attempt2,
            include_attempt2=False,
            weighted=False,
        ),
        "majority_top2",
    )
    add(
        pixel_consensus(
            top4,
            attempt2,
            include_attempt2=False,
            weighted=True,
        ),
        "weighted_top4",
    )
    add(
        pixel_supermajority(
            top2,
            attempt2,
            required_votes=3,
        ),
        "supermajority_top2",
    )
    add(
        pixel_supermajority(
            top4,
            attempt2,
            required_votes=5,
        ),
        "supermajority_top4",
    )
    add(attempt2, "fallback_attempt2")
    rows = []
    for entry in entries.values():
        candidate = entry["grid"]
        if (
            np.array_equal(candidate, attempt1)
            and "fallback_attempt2" not in entry["rules"]
        ):
            continue
        rules = tuple(sorted(entry["rules"]))
        rows.append(
            {
                "grid": candidate,
                "rules": rules,
                "features": _candidate_features(
                    candidate,
                    attempt1=attempt1,
                    attempt2=attempt2,
                    pass_a=pass_a,
                    pass_b=pass_b,
                    rules=rules,
                ),
                "label": int(np.array_equal(candidate, truth)),
            }
        )
    return rows


def _cross_fit_probabilities(
    rows_by_output: dict[str, list[dict]],
    *,
    salt: str,
) -> dict[tuple[str, tuple], float]:
    probabilities = {}
    for fold in range(5):
        train_rows = [
            row
            for output_key, rows in rows_by_output.items()
            if salted_task_fold(
                output_key.rsplit("_", 1)[0],
                salt,
            )
            != fold
            for row in rows
        ]
        test_rows = [
            (output_key, row)
            for output_key, rows in rows_by_output.items()
            if salted_task_fold(
                output_key.rsplit("_", 1)[0],
                salt,
            )
            == fold
            for row in rows
        ]
        if not train_rows or not test_rows:
            continue
        feature_names = sorted(train_rows[0]["features"])
        model = HistGradientBoostingClassifier(
            learning_rate=0.05,
            max_iter=100,
            max_leaf_nodes=15,
            min_samples_leaf=20,
            l2_regularization=1.0,
            early_stopping=False,
            class_weight="balanced",
            random_state=20261031,
        )
        model.fit(
            np.asarray(
                [
                    [row["features"][name] for name in feature_names]
                    for row in train_rows
                ]
            ),
            np.asarray([row["label"] for row in train_rows]),
        )
        predicted = model.predict_proba(
            np.asarray(
                [
                    [row["features"][name] for name in feature_names]
                    for _, row in test_rows
                ]
            )
        )[:, 1]
        for (output_key, row), probability in zip(
            test_rows,
            predicted,
            strict=True,
        ):
            probabilities[
                (output_key, _grid_key(row["grid"]))
            ] = float(probability)
    return probabilities


def _select(
    rows_by_output: dict[str, list[dict]],
    probabilities: dict[tuple[str, tuple], float],
    *,
    threshold: float,
) -> dict[str, np.ndarray]:
    selected = {}
    for output_key, rows in rows_by_output.items():
        fallback = next(
            row
            for row in rows
            if "fallback_attempt2" in row["rules"]
        )
        best = max(
            rows,
            key=lambda row: (
                probabilities[
                    (output_key, _grid_key(row["grid"]))
                ],
                "fallback_attempt2" in row["rules"],
                _grid_key(row["grid"]),
            ),
        )
        probability = probabilities[
            (output_key, _grid_key(best["grid"]))
        ]
        selected[output_key] = np.asarray(
            best["grid"] if probability >= threshold else fallback["grid"]
        )
    return selected


def evaluate_partition(
    *,
    base_attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    rows_by_output: dict[str, list[dict]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    protected: frozenset[str],
    salt: str,
    threshold: float,
) -> dict:
    probabilities = _cross_fit_probabilities(
        rows_by_output,
        salt=salt,
    )
    selected_second = _select(
        rows_by_output,
        probabilities,
        threshold=threshold,
    )
    selected = {
        key: (
            attempt1,
            attempt2
            if key in protected or key not in selected_second
            else selected_second[key],
        )
        for key, (attempt1, attempt2) in base_attempts.items()
    }
    task_count = len(
        {key.rsplit("_", 1)[0] for key in truth}
    )
    baseline_score, baseline_solved = score_outputs(
        {
            key: list(value)
            for key, value in base_attempts.items()
        },
        truth,
        weights,
        task_count,
    )
    score, solved = score_outputs(
        {
            key: list(value)
            for key, value in selected.items()
        },
        truth,
        weights,
        task_count,
    )
    changed = [
        key
        for key in selected
        if not np.array_equal(selected[key][1], base_attempts[key][1])
    ]
    correct = sum(
        np.array_equal(selected[key][1], truth[key])
        for key in changed
    )
    bootstrap = paired_bootstrap(
        solved,
        baseline_solved,
        weights,
        task_count,
        iterations=20_000,
    )
    return {
        "salt": salt,
        "score": score,
        "delta_points": score - baseline_score,
        "changed_outputs": len(changed),
        "correct_replacements": correct,
        "replacement_precision": correct / len(changed) if changed else 0.0,
        "gained": sorted(solved - baseline_solved),
        "lost": sorted(baseline_solved - solved),
        "bootstrap": bootstrap,
    }


def audit(
    *,
    repetitions: int = 10,
    threshold: float = 0.5,
) -> dict:
    input_dir = ROOT / "input"
    solutions = _read_json(input_dir / "arc-agi_evaluation_solutions.json")
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    base = attempts_from_submission(
        _read_json(DEFAULT_BASE_SUBMISSION)
    )
    primary, secondary = load_base_rankings(
        DEFAULT_BASE_INFERENCE,
        input_dir / "arc-agi_evaluation_challenges.json",
        input_dir / "arc-agi_evaluation_solutions.json",
    )
    protected = protected_astra_keys(_read_json(DEFAULT_ASTRA_AUDIT))
    rows_by_output = {}
    for key, (attempt1, attempt2) in base.items():
        if key in protected or np.array_equal(attempt1, truth[key]):
            continue
        rows_by_output[key] = build_candidates(
            attempt1=attempt1,
            attempt2=attempt2,
            pass_a=primary.get(key, ()),
            pass_b=secondary.get(key, ()),
            truth=truth[key],
        )
    partitions = [
        evaluate_partition(
            base_attempts=base,
            rows_by_output=rows_by_output,
            truth=truth,
            weights=weights,
            protected=protected,
            salt=f"support-verifier-{repetition}",
            threshold=threshold,
        )
        for repetition in range(repetitions)
    ]
    deltas = np.asarray([row["delta_points"] for row in partitions])
    gains = [len(row["gained"]) for row in partitions]
    losses = [len(row["lost"]) for row in partitions]
    precisions = [
        row["replacement_precision"] for row in partitions
    ]
    bootstrap_lowers = [
        row["bootstrap"]["bootstrap_95_ci_points"][0]
        for row in partitions
    ]
    summary = {
        "mean_delta_points": float(deltas.mean()),
        "min_delta_points": float(deltas.min()),
        "max_delta_points": float(deltas.max()),
        "all_partitions_positive": bool(np.all(deltas > 0)),
        "min_gained_outputs": min(gains),
        "mean_gained_outputs": float(np.mean(gains)),
        "max_output_losses": max(losses),
        "mean_replacement_precision": float(np.mean(precisions)),
        "min_bootstrap_lower": min(bootstrap_lowers),
    }
    checks = {
        "mean_delta_at_least_2_5": (
            summary["mean_delta_points"] >= 2.5
        ),
        "all_partitions_positive": summary["all_partitions_positive"],
        "at_least_three_net_new": summary["min_gained_outputs"] >= 3,
        "zero_output_losses": summary["max_output_losses"] == 0,
        "precision_at_least_10pct": (
            summary["mean_replacement_precision"] >= 0.10
        ),
        "bootstrap_lower_nonnegative": (
            summary["min_bootstrap_lower"] >= 0
        ),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_SUPPORT_VERIFIER_RERANKER",
        "candidate_outputs": len(rows_by_output),
        "candidate_rows": sum(len(rows) for rows in rows_by_output.values()),
        "positive_rows": sum(
            row["label"]
            for rows in rows_by_output.values()
            for row in rows
        ),
        "threshold": threshold,
        "partitions": partitions,
        "summary": summary,
        "checks": checks,
        "decision": (
            "candidate_for_independent_panel"
            if all(checks.values())
            else "rejected_public_oof"
        ),
        "claim_boundary": (
            "Task-disjoint public OOF verifier audit. It does not authorize "
            "dev and must be confirmed on a non-overlapping stress panel."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=10)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(
        repetitions=args.repetitions,
        threshold=args.threshold,
    )
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    print("wrote", args.output)


if __name__ == "__main__":
    main()
