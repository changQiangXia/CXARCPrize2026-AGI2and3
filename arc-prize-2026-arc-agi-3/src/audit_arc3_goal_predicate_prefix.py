"""Audit whether history-perfect goal predicates transfer to the next level."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.audit_arc3_goal_boundary_features import collect_rows
from src.audit_arc3_optimal_route_rankings import DEFAULT_DATASET


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_GOAL_PREDICATE_PREFIX_AUDIT.json"
)
GAME_BOOTSTRAP_SEED = 20261025
GAME_BOOTSTRAP_REPLICATES = 10_000


def _feature_matrix(rows: Sequence[dict[str, Any]]) -> np.ndarray:
    return np.asarray([row["features"] for row in rows], dtype=float)


def perfect_threshold_candidates(
    train_rows: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Enumerate structural threshold representatives that exactly fit history.

    Perfect predicates share the same prediction vector on the training rows,
    so deduplicating by that vector hides extrapolation choices. For each
    separating monotone interval, retain its lower edge, midpoint, and upper
    edge instead.
    """

    if not train_rows:
        return []
    features = _feature_matrix(train_rows)
    labels = np.asarray(
        [int(row["label"]) for row in train_rows],
        dtype=bool,
    )
    if not labels.any() or labels.all():
        return []
    candidates: dict[tuple[int, str, float], dict[str, Any]] = {}
    for feature_index in range(features.shape[1]):
        positive_values = features[labels, feature_index]
        negative_values = features[~labels, feature_index]
        if not positive_values.size or not negative_values.size:
            continue
        minimum_positive = float(positive_values.min())
        maximum_positive = float(positive_values.max())
        maximum_negative = float(negative_values.max())
        minimum_negative = float(negative_values.min())

        thresholds: list[tuple[str, float]] = []
        if maximum_negative < minimum_positive:
            lower = maximum_negative
            upper = minimum_positive
            thresholds.append(("ge", float(np.nextafter(lower, np.inf))))
            thresholds.append(("ge", (lower + upper) / 2.0))
            thresholds.append(("ge", upper))
        if maximum_positive < minimum_negative:
            lower = maximum_positive
            upper = minimum_negative
            thresholds.append(("le", lower))
            thresholds.append(("le", (lower + upper) / 2.0))
            thresholds.append(
                ("le", float(np.nextafter(upper, -np.inf)))
            )

        for direction, threshold in thresholds:
            predicted = (
                features[:, feature_index] >= threshold
                if direction == "ge"
                else features[:, feature_index] <= threshold
            )
            if not np.array_equal(predicted, labels):
                continue
            key = (feature_index, direction, float(threshold))
            candidates[key] = {
                "feature": feature_index,
                "direction": direction,
                "threshold": float(threshold),
            }
    return list(candidates.values())


def evaluate_candidates(
    candidates: Sequence[dict[str, Any]],
    target_rows: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    features = _feature_matrix(target_rows)
    labels = np.asarray(
        [int(row["label"]) for row in target_rows],
        dtype=bool,
    )
    results = []
    for candidate in candidates:
        index = int(candidate["feature"])
        threshold = float(candidate["threshold"])
        predicted = (
            features[:, index] >= threshold
            if candidate["direction"] == "ge"
            else features[:, index] <= threshold
        )
        positives = labels
        negatives = ~labels
        results.append(
            {
                **candidate,
                "exact": bool(np.array_equal(predicted, labels)),
                "boundary_recall": (
                    float(predicted[positives].mean())
                    if positives.any()
                    else 0.0
                ),
                "negative_false_positive_rate": (
                    float(predicted[negatives].mean())
                    if negatives.any()
                    else 0.0
                ),
            }
        )
    return results


def mechanism_similarity(
    prior_level_rows: Sequence[Sequence[dict[str, Any]]],
    target_rows: Sequence[dict[str, Any]],
) -> dict[str, float]:
    """Compare target and prior level centroids in train-only normalized space."""

    usable = [items for items in prior_level_rows if items]
    if not usable or not target_rows:
        return {
            "mean_prior_cosine": 0.0,
            "last_prior_cosine": 0.0,
            "mean_prior_distance": 0.0,
        }
    train = np.asarray(
        [row["features"] for items in usable for row in items],
        dtype=float,
    )
    mean = train.mean(axis=0)
    scale = train.std(axis=0)
    scale[scale < 1e-8] = 1.0
    prior_centroids = [
        ((np.asarray([row["features"] for row in items], dtype=float) - mean) / scale).mean(
            axis=0
        )
        for items in usable
    ]
    target_centroid = (
        (np.asarray([row["features"] for row in target_rows], dtype=float) - mean)
        / scale
    ).mean(axis=0)
    mean_prior = np.mean(prior_centroids, axis=0)

    def cosine(left: np.ndarray, right: np.ndarray) -> float:
        denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
        if denominator <= 1e-12:
            return 0.0
        return float(np.dot(left, right) / denominator)

    return {
        "mean_prior_cosine": cosine(target_centroid, mean_prior),
        "last_prior_cosine": cosine(
            target_centroid,
            prior_centroids[-1],
        ),
        "mean_prior_distance": float(
            np.linalg.norm(target_centroid - mean_prior)
            / np.sqrt(len(target_centroid))
        ),
    }


def game_cluster_bootstrap(
    items: Sequence[dict[str, Any]],
    *,
    seed: int = GAME_BOOTSTRAP_SEED,
    replicates: int = GAME_BOOTSTRAP_REPLICATES,
) -> dict[str, Any]:
    """Bootstrap candidate-weighted transfer by game, not by predicate."""

    by_game: dict[str, list[int]] = {}
    for item in items:
        counts = by_game.setdefault(str(item["game"]), [0, 0])
        counts[0] += int(item["future_exact_candidates"])
        counts[1] += int(item["candidates"])
    if not by_game:
        return {
            "games": 0,
            "point": 0.0,
            "ci95_low": 0.0,
            "ci95_median": 0.0,
            "ci95_high": 0.0,
        }
    games = sorted(by_game)
    counts = np.asarray([by_game[game] for game in games], dtype=float)
    point = float(counts[:, 0].sum() / counts[:, 1].sum())
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(max(1, int(replicates))):
        sample = counts[rng.integers(0, len(games), len(games))]
        denominator = sample[:, 1].sum()
        values.append(
            float(sample[:, 0].sum() / denominator)
            if denominator
            else 0.0
        )
    low, median, high = np.quantile(values, [0.025, 0.5, 0.975])
    return {
        "games": len(games),
        "point": point,
        "ci95_low": float(low),
        "ci95_median": float(median),
        "ci95_high": float(high),
    }


def evaluate(
    rows: Sequence[dict[str, Any]],
    *,
    min_train_boundaries: int = 1,
    min_train_negatives: int = 2,
) -> dict[str, Any]:
    levels: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in rows:
        levels[str(row["game"])][int(row["level"])].append(row)

    targets = []
    candidate_records = []
    for game in sorted(levels):
        for target_level in sorted(levels[game]):
            train = [
                row
                for level, items in levels[game].items()
                if level < target_level
                for row in items
            ]
            target = levels[game][target_level]
            prior_level_rows = [
                items
                for level, items in levels[game].items()
                if level < target_level
            ]
            similarity = mechanism_similarity(
                prior_level_rows,
                target,
            )
            train_boundaries = sum(int(row["label"]) for row in train)
            train_negatives = len(train) - train_boundaries
            target_boundaries = sum(int(row["label"]) for row in target)
            if (
                train_boundaries < min_train_boundaries
                or train_negatives < min_train_negatives
                or target_boundaries != 1
            ):
                continue
            candidates = perfect_threshold_candidates(train)
            target_records = (
                evaluate_candidates(candidates, target)
                if candidates
                else []
            )
            candidate_records.extend(
                {
                    "game": game,
                    "target_level": target_level,
                    **item,
                }
                for item in target_records
            )
            exact_count = sum(item["exact"] for item in target_records)
            targets.append(
                {
                    "game": game,
                    "target_level": target_level,
                    "train_rows": len(train),
                    "train_boundaries": train_boundaries,
                    "train_negatives": train_negatives,
                    "target_rows": len(target),
                    **similarity,
                    "candidates": len(candidates),
                    "future_exact_candidates": exact_count,
                    "future_exact_rate": (
                        exact_count / len(candidates)
                        if candidates
                        else 0.0
                    ),
                    "any_future_exact": bool(exact_count),
                }
            )

    with_candidates = [
        item for item in targets if item["candidates"] > 0
    ]
    weights = np.asarray(
        [item["candidates"] for item in with_candidates],
        dtype=float,
    )
    survival = np.asarray(
        [
            item["future_exact_candidates"] / item["candidates"]
            for item in with_candidates
        ],
        dtype=float,
    )
    summary = {
        "eligible_targets": len(targets),
        "targets_with_candidates": len(with_candidates),
        "target_coverage": (
            len(with_candidates) / len(targets) if targets else 0.0
        ),
        "games": len({item["game"] for item in targets}),
        "total_candidates": sum(
            item["candidates"] for item in with_candidates
        ),
        "candidate_weighted_future_exact_rate": (
            float(
                sum(
                    item["future_exact_candidates"]
                    for item in with_candidates
                )
                / sum(item["candidates"] for item in with_candidates)
            )
            if with_candidates
            else 0.0
        ),
        "mean_per_target_future_exact_rate": (
            float(survival.mean()) if survival.size else 0.0
        ),
        "median_per_target_future_exact_rate": (
            float(statistics.median(survival.tolist()))
            if survival.size
            else 0.0
        ),
        "targets_with_any_future_exact": sum(
            item["any_future_exact"] for item in with_candidates
        ),
        "any_future_exact_target_rate": (
            sum(item["any_future_exact"] for item in with_candidates)
            / len(with_candidates)
            if with_candidates
            else 0.0
        ),
        "mean_candidates_per_target": (
            float(weights.mean()) if weights.size else 0.0
        ),
    }
    support_gate_comparison = {}
    for label, predicate in (
        ("one_boundary", lambda item: item["train_boundaries"] == 1),
        ("two_or_more_boundaries", lambda item: item["train_boundaries"] >= 2),
    ):
        eligible = [item for item in targets if predicate(item)]
        items = [item for item in with_candidates if predicate(item)]
        total = sum(item["candidates"] for item in items)
        exact = sum(item["future_exact_candidates"] for item in items)
        support_gate_comparison[label] = {
            "all_eligible_targets": len(eligible),
            "targets": len(items),
            "target_coverage": (
                len(items) / len(eligible) if eligible else 0.0
            ),
            "candidates": total,
            "future_exact_candidates": exact,
            "candidate_weighted_future_exact_rate": (
                exact / total if total else 0.0
            ),
            "targets_with_any_future_exact": sum(
                item["any_future_exact"] for item in items
            ),
            "game_cluster_bootstrap": game_cluster_bootstrap(items),
        }
    negative_support_comparison = {}
    for label, predicate in (
        ("two_plus_ten_or_fewer_negatives", lambda item: item["train_negatives"] <= 10),
        ("two_plus_more_than_ten_negatives", lambda item: item["train_negatives"] > 10),
    ):
        eligible = [
            item
            for item in targets
            if item["train_boundaries"] >= 2 and predicate(item)
        ]
        items = [
            item
            for item in with_candidates
            if item["train_boundaries"] >= 2 and predicate(item)
        ]
        total = sum(item["candidates"] for item in items)
        exact = sum(item["future_exact_candidates"] for item in items)
        negative_support_comparison[label] = {
            "all_eligible_targets": len(eligible),
            "targets": len(items),
            "target_coverage": (
                len(items) / len(eligible) if eligible else 0.0
            ),
            "candidates": total,
            "future_exact_candidates": exact,
            "candidate_weighted_future_exact_rate": (
                exact / total if total else 0.0
            ),
            "targets_with_any_future_exact": sum(
                item["any_future_exact"] for item in items
            ),
            "game_cluster_bootstrap": game_cluster_bootstrap(items),
        }

    def summarize_mechanism_similarity(
        items: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        if not items:
            return {}
        success = [
            item["mean_prior_cosine"]
            for item in items
            if item["any_future_exact"]
        ]
        failure = [
            item["mean_prior_cosine"]
            for item in items
            if not item["any_future_exact"]
        ]
        result = {"summary": {
            "success_targets": len(success),
            "failure_targets": len(failure),
            "mean_cosine_success": (
                float(np.mean(success)) if success else 0.0
            ),
            "mean_cosine_failure": (
                float(np.mean(failure)) if failure else 0.0
            ),
        }}
        for threshold in (0.5, 0.8, 0.9, 0.95):
            kept = [
                item
                for item in items
                if item["mean_prior_cosine"] >= threshold
            ]
            candidates = sum(item["candidates"] for item in kept)
            exact = sum(item["future_exact_candidates"] for item in kept)
            result[f"cosine_ge_{threshold}"] = {
                "targets": len(kept),
                "targets_with_any_future_exact": sum(
                    item["any_future_exact"] for item in kept
                ),
                "candidates": candidates,
                "future_exact_candidates": exact,
                "candidate_weighted_future_exact_rate": (
                    exact / candidates if candidates else 0.0
                ),
            }
        return result

    mechanism_similarity_comparison = {
        "all": summarize_mechanism_similarity(with_candidates),
        "one_boundary": summarize_mechanism_similarity(
            [
                item
                for item in with_candidates
                if item["train_boundaries"] == 1
            ]
        ),
        "two_or_more_boundaries": summarize_mechanism_similarity(
            [
                item
                for item in with_candidates
                if item["train_boundaries"] >= 2
            ]
        ),
    }
    per_game: dict[str, dict[str, Any]] = {}
    for game in sorted({item["game"] for item in with_candidates}):
        items = [
            item for item in with_candidates if item["game"] == game
        ]
        total = sum(item["candidates"] for item in items)
        exact = sum(item["future_exact_candidates"] for item in items)
        per_game[game] = {
            "targets": len(items),
            "candidates": total,
            "future_exact_candidates": exact,
            "candidate_weighted_future_exact_rate": (
                exact / total if total else 0.0
            ),
            "targets_with_any_future_exact": sum(
                item["any_future_exact"] for item in items
            ),
        }
    return {
        "summary": summary,
        "support_gate_comparison": support_gate_comparison,
        "negative_support_comparison": negative_support_comparison,
        "mechanism_similarity_comparison": mechanism_similarity_comparison,
        "per_game": per_game,
        "per_target": targets,
        "candidate_examples": candidate_records[:200],
    }


def run(
    dataset: Path = DEFAULT_DATASET,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    rows, replay_errors = collect_rows(dataset)
    audit = evaluate(rows)
    report = {
        "schema_version": 1,
        "revision": 3,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "frames": len(rows),
        "games": len({row["game"] for row in rows}),
        "replay_errors": replay_errors,
        **audit,
        "revision_note": (
            "Revision 2 deduplicates threshold predicates by structure and "
            "keeps interval-edge and midpoint representatives. Revision 3 adds "
            "game-cluster bootstrap, negative-support stratification, and the "
            "no-target-leakage mechanism-similarity rejection."
        ),
        "claim_boundary": (
            "This audit tests only one-feature threshold predicates fitted to "
            "prior levels and evaluated on the next observed level. It measures "
            "whether exact observed-history agreement is sufficient for "
            "cross-level goal transfer; it is not hidden score, RHAE, or a "
            "model-generated predicate evaluation."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run(args.dataset, output=args.output)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
