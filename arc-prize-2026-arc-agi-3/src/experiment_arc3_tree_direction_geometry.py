"""Compare the deployed direction tree with action-conditioned geometry features.

This is a local, game-disjoint experiment. It does not modify or rebuild the
deployed candidate. The base arm reproduces the current tree feature contract;
the geometry arm adds six direction-conditioned features derived from the
current board only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from src.arc3_counterfactual_effect import FEATURE_NAMES, extract_features
from src.train_arc3_counterfactual_direction_effect_trees import (
    ACTION_TO_ID,
    _board,
    _history,
    _records,
    _sample_weights,
)
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
DEFAULT_NOOP_DATASET = ROOT / "datasets" / "arc3_public_noop_direction_v1"
DEFAULT_HOLDOUT = (
    ROOT / "datasets" / "arc3_skyfall_counterfactual_direction_holdout_v1"
)
DEFAULT_REPORT = (
    ROOT / "research" / "ARC3_DIRECTION_GEOMETRY_FEATURE_EXPERIMENT_20261030.json"
)
GEOMETRY_FEATURE_NAMES = (
    "direction_edge_occupancy",
    "direction_opposite_edge_occupancy",
    "direction_bbox_margin",
    "direction_shift_change_ratio",
    "direction_shift_collision_ratio",
    "direction_shift_new_foreground_ratio",
)
VARIANT_FEATURE_NAMES = {
    "base": FEATURE_NAMES,
    "geometry": (*FEATURE_NAMES, *GEOMETRY_FEATURE_NAMES),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_records(
    dataset: Path,
    extra_dataset: Path,
) -> list[dict[str, Any]]:
    records = []
    seen = set()
    for root in (dataset, extra_dataset):
        for record in _records(root / "records.jsonl"):
            record_id = record["record_id"]
            if record_id in seen:
                continue
            seen.add(record_id)
            record["_dataset_label"] = root.name
            records.append(record)
    return records


def _shift_forward(mask: np.ndarray, direction: tuple[int, int]) -> np.ndarray:
    row_delta, col_delta = direction
    shifted = np.zeros_like(mask, dtype=bool)
    height, width = mask.shape
    source_rows = slice(max(0, -row_delta), min(height, height - row_delta))
    target_rows = slice(max(0, row_delta), min(height, height + row_delta))
    source_cols = slice(max(0, -col_delta), min(width, width - col_delta))
    target_cols = slice(max(0, col_delta), min(width, width + col_delta))
    shifted[target_rows, target_cols] = mask[source_rows, source_cols]
    return shifted


def _direction_features(
    board: np.ndarray,
    action_id: int,
    recent_action_ids: Iterable[int],
) -> list[float]:
    del recent_action_ids
    values = np.asarray(board, dtype=np.int16)
    if values.ndim != 2 or min(values.shape) < 3:
        return [0.0] * len(GEOMETRY_FEATURE_NAMES)
    colors, counts = np.unique(values, return_counts=True)
    background = int(colors[int(np.argmax(counts))])
    height, width = values.shape
    interior = (
        values[2:-2, 2:-2] != background
        if height > 4 and width > 4
        else values != background
    )
    if not interior.size:
        return [0.0] * len(GEOMETRY_FEATURE_NAMES)
    rows, cols = np.nonzero(interior)
    edges = {
        1: interior[0, :],
        2: interior[-1, :],
        3: interior[:, 0],
        4: interior[:, -1],
    }
    opposite = {1: 2, 2: 1, 3: 4, 4: 3}
    if action_id in edges:
        edge_occupancy = float(edges[action_id].mean())
        opposite_occupancy = float(edges[opposite[action_id]].mean())
        if action_id == 1:
            bbox_margin = float(rows.min()) if len(rows) else 1.0
        elif action_id == 2:
            bbox_margin = (
                float(interior.shape[0] - 1 - rows.max())
                if len(rows)
                else 1.0
            )
        elif action_id == 3:
            bbox_margin = float(cols.min()) if len(cols) else 1.0
        else:
            bbox_margin = (
                float(interior.shape[1] - 1 - cols.max())
                if len(cols)
                else 1.0
            )
        bbox_margin /= max(1, (height if action_id in (1, 2) else width) - 1)
        direction = {
            1: (-1, 0),
            2: (1, 0),
            3: (0, -1),
            4: (0, 1),
        }[action_id]
        shifted = _shift_forward(interior, direction)
        foreground = max(1, int(interior.sum()))
        change_ratio = float(np.mean(interior != shifted))
        collision_ratio = float(np.logical_and(interior, shifted).sum() / foreground)
        new_foreground_ratio = float(
            np.logical_and(shifted, ~interior).sum() / foreground
        )
    else:
        boundary = np.concatenate(
            (interior[0, :], interior[-1, :], interior[:, 0], interior[:, -1])
        )
        edge_occupancy = float(boundary.mean()) if boundary.size else 0.0
        opposite_occupancy = edge_occupancy
        bbox_margin = 0.0
        change_ratio = 0.0
        collision_ratio = 0.0
        new_foreground_ratio = 0.0
    return [
        edge_occupancy,
        opposite_occupancy,
        bbox_margin,
        change_ratio,
        collision_ratio,
        new_foreground_ratio,
    ]


def _geometry_features(
    board: np.ndarray,
    action_id: int,
    recent_action_ids: Iterable[int],
) -> list[float]:
    history = list(recent_action_ids)
    return [
        *extract_features(board, action_id, history),
        *_direction_features(board, action_id, history),
    ]


FEATURE_EXTRACTORS: dict[
    str,
    Callable[[np.ndarray, int, Iterable[int]], list[float]],
] = {
    "base": extract_features,
    "geometry": _geometry_features,
}


def _matrix(
    records: list[dict[str, Any]],
    variant: str,
) -> tuple[np.ndarray, np.ndarray]:
    extractor = FEATURE_EXTRACTORS[variant]
    rows = []
    labels = []
    for record in records:
        board = _board(record)
        history = _history(record)
        positives = set(record["positive_actions"])
        for action in record["valid_actions"]:
            rows.append(
                extractor(
                    board,
                    ACTION_TO_ID[action],
                    history,
                )
            )
            labels.append(int(action in positives))
    return np.asarray(rows, dtype=float), np.asarray(labels, dtype=int)


def _predict_records(
    records: list[dict[str, Any]],
    model: ExtraTreesClassifier,
    variant: str,
) -> dict[str, dict[str, float]]:
    extractor = FEATURE_EXTRACTORS[variant]
    positive_class = list(model.classes_).index(1)
    output = {}
    for record in records:
        board = _board(record)
        history = _history(record)
        features = np.asarray(
            [
                extractor(board, ACTION_TO_ID[action], history)
                for action in record["valid_actions"]
            ],
            dtype=float,
        )
        probabilities = model.predict_proba(features)[:, positive_class]
        output[record["record_id"]] = dict(
            zip(record["valid_actions"], map(float, probabilities))
        )
    return output


def _rank(
    records: list[dict[str, Any]],
    probabilities: dict[str, dict[str, float]],
) -> list[dict[str, Any]]:
    output = []
    for record in records:
        scores = probabilities[record["record_id"]]
        order = sorted(
            record["valid_actions"],
            key=lambda action: (
                -scores[action],
                record["valid_actions"].index(action),
            ),
        )
        output.append(
            {
                "record_id": record["record_id"],
                "game": record["game"],
                "positive_actions": record["positive_actions"],
                "valid_actions": record["valid_actions"],
                "probabilities": scores,
                "prediction": order[0],
                "top2": order[:2],
            }
        )
    return output


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_game = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {}
    for game, game_rows in sorted(by_game.items()):
        per_game[game] = {
            "states": len(game_rows),
            "top1": statistics.mean(
                row["prediction"] in row["positive_actions"]
                for row in game_rows
            ),
            "top2_recall": statistics.mean(
                bool(set(row["top2"]) & set(row["positive_actions"]))
                for row in game_rows
            ),
        }
    return {
        "states": len(rows),
        "games": len(by_game),
        "top1": statistics.mean(
            row["prediction"] in row["positive_actions"] for row in rows
        ),
        "top2_recall": statistics.mean(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in rows
        ),
        "per_game": per_game,
    }


def _row_deltas(
    base_rows: list[dict[str, Any]],
    treatment_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    base = {row["record_id"]: row for row in base_rows}
    treatment = {row["record_id"]: row for row in treatment_rows}
    deltas = defaultdict(list)
    for record_id, row in base.items():
        other = treatment[record_id]
        deltas[row["game"]].append(
            int(other["prediction"] in other["positive_actions"])
            - int(row["prediction"] in row["positive_actions"])
        )
    return {
        game: {
            "top1_delta": statistics.mean(values),
            "wins": sum(value > 0 for value in values),
            "ties": sum(value == 0 for value in values),
            "losses": sum(value < 0 for value in values),
        }
        for game, values in sorted(deltas.items())
    }


def _bootstrap_ci(
    base_rows: list[dict[str, Any]],
    treatment_rows: list[dict[str, Any]],
    *,
    seed: int = 20261030,
    repeats: int = 5000,
) -> list[float]:
    base = {row["record_id"]: row for row in base_rows}
    treatment = {row["record_id"]: row for row in treatment_rows}
    by_game = defaultdict(list)
    for record_id, row in base.items():
        other = treatment[record_id]
        by_game[row["game"]].append(
            int(other["prediction"] in other["positive_actions"])
            - int(row["prediction"] in row["positive_actions"])
        )
    games = sorted(by_game)
    game_means = np.asarray(
        [statistics.mean(by_game[game]) for game in games],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    sampled = rng.choice(
        game_means,
        size=(repeats, len(game_means)),
        replace=True,
    ).mean(axis=1)
    return [float(value) for value in np.quantile(sampled, [0.025, 0.975])]


def _fit(
    records: list[dict[str, Any]],
    args: argparse.Namespace,
    *,
    variant: str,
    seed: int,
) -> ExtraTreesClassifier:
    features, labels = _matrix(records, variant)
    model = ExtraTreesClassifier(
        n_estimators=args.trees,
        max_depth=args.max_depth,
        min_samples_leaf=args.min_samples_leaf,
        class_weight="balanced",
        random_state=seed,
        n_jobs=args.workers,
    )
    model.fit(
        features,
        labels,
        sample_weight=_sample_weights(
            records,
            {args.noop_dataset.name},
            args.extra_weight,
            False,
        ),
    )
    return model


def _ooffold_metrics(
    records: list[dict[str, Any]],
    folds: dict[str, int],
    args: argparse.Namespace,
    *,
    variant: str,
    seed: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    probabilities: dict[str, dict[str, float]] = {}
    fold_metrics = {}
    for fold in range(args.folds):
        train_records = [
            record for record in records if folds[record["game"]] != fold
        ]
        test_records = [
            record for record in records if folds[record["game"]] == fold
        ]
        model = _fit(train_records, args, variant=variant, seed=seed + fold)
        probabilities.update(_predict_records(test_records, model, variant))
        selected = _rank(
            test_records,
            {
                record_id: probabilities[record_id]
                for record_id in (record["record_id"] for record in test_records)
            },
        )
        fold_metrics[str(fold)] = _metrics(selected)
    rows = _rank(records, probabilities)
    return rows, {
        "overall": _metrics(rows),
        "folds": fold_metrics,
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    records = _load_records(args.dataset, args.noop_dataset)
    holdout = _records(args.holdout / "records.jsonl")
    folds = make_game_folds(records, args.folds)
    results: dict[str, Any] = {
        "base": {"seeds": {}},
        "geometry": {"seeds": {}},
    }
    seed_rows: dict[str, dict[int, list[dict[str, Any]]]] = {
        "base": {},
        "geometry": {},
    }
    for seed in args.seeds:
        for variant in ("base", "geometry"):
            rows, metrics = _ooffold_metrics(
                records,
                folds,
                args,
                variant=variant,
                seed=seed,
            )
            seed_rows[variant][seed] = rows
            final_model = _fit(
                records,
                args,
                variant=variant,
                seed=seed,
            )
            holdout_probabilities = _predict_records(
                holdout,
                final_model,
                variant,
            )
            holdout_rows = _rank(holdout, holdout_probabilities)
            results[variant]["seeds"][str(seed)] = {
                "oof": metrics,
                "holdout": _metrics(holdout_rows),
                "feature_importances": {
                    name: float(importance)
                    for name, importance in zip(
                        VARIANT_FEATURE_NAMES[variant],
                        final_model.feature_importances_,
                    )
                },
            }

    aggregate_rows = {}
    for variant in ("base", "geometry"):
        # Average probabilities across seeds for each action.
        averaged: dict[str, dict[str, float]] = {}
        for record in records:
            probabilities = {
                action: statistics.mean(
                    next(
                        row
                        for row in seed_rows[variant][seed]
                        if row["record_id"] == record["record_id"]
                    )["probabilities"][action]
                    for seed in args.seeds
                )
                for action in record["valid_actions"]
            }
            averaged[record["record_id"]] = probabilities
        aggregate_rows[variant] = _rank(records, averaged)

    base_rows = aggregate_rows["base"]
    geometry_rows = aggregate_rows["geometry"]
    base_metrics = _metrics(base_rows)
    geometry_metrics = _metrics(geometry_rows)
    seed_deltas = {}
    fold_wins = 0
    for seed in args.seeds:
        base = _metrics(seed_rows["base"][seed])
        geometry = _metrics(seed_rows["geometry"][seed])
        seed_deltas[str(seed)] = {
            "top1_delta": geometry["top1"] - base["top1"],
            "top2_delta": geometry["top2_recall"] - base["top2_recall"],
        }
    for fold in range(args.folds):
        base_fold = results["base"]["seeds"][str(args.seeds[0])]["oof"]["folds"][str(fold)]
        geometry_fold = results["geometry"]["seeds"][str(args.seeds[0])]["oof"]["folds"][str(fold)]
        fold_wins += geometry_fold["top1"] > base_fold["top1"]
    per_game_delta = _row_deltas(base_rows, geometry_rows)
    per_game_top2_losses = [
        game
        for game, metrics in geometry_metrics["per_game"].items()
        if metrics["top2_recall"]
        < base_metrics["per_game"][game]["top2_recall"]
    ]
    mean_seed_holdout = {
        variant: {
            "top1": statistics.mean(
                payload["holdout"]["top1"]
                for payload in results[variant]["seeds"].values()
            ),
            "top2_recall": statistics.mean(
                payload["holdout"]["top2_recall"]
                for payload in results[variant]["seeds"].values()
            ),
        }
        for variant in ("base", "geometry")
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "experiment_id": "H88_geometry",
        "dataset": str(args.dataset.resolve()),
        "noop_dataset": str(args.noop_dataset.resolve()),
        "holdout": str(args.holdout.resolve()),
        "dataset_sha256": {
            "base": _sha256(args.dataset / "records.jsonl"),
            "noop": _sha256(args.noop_dataset / "records.jsonl"),
            "holdout": _sha256(args.holdout / "records.jsonl"),
        },
        "configuration": {
            "folds": args.folds,
            "trees": args.trees,
            "max_depth": args.max_depth,
            "min_samples_leaf": args.min_samples_leaf,
            "seeds": list(args.seeds),
            "base_features": list(FEATURE_NAMES),
            "geometry_features": list(GEOMETRY_FEATURE_NAMES),
        },
        "aggregate": {
            "base": base_metrics,
            "geometry": geometry_metrics,
            "top1_delta": geometry_metrics["top1"] - base_metrics["top1"],
            "top2_delta": (
                geometry_metrics["top2_recall"]
                - base_metrics["top2_recall"]
            ),
            "top1_game_cluster_bootstrap_95": _bootstrap_ci(
                base_rows,
                geometry_rows,
            ),
            "per_game_delta": per_game_delta,
            "per_game_top2_losses": per_game_top2_losses,
        },
        "seed_results": results,
        "seed_deltas": seed_deltas,
        "fold_top1_wins": fold_wins,
        "mean_seed_holdout": mean_seed_holdout,
        "decision": {
            "top1_mde": args.mde,
            "top1_mde_met": (
                geometry_metrics["top1"] - base_metrics["top1"] >= args.mde
            ),
            "top2_noninferior": (
                geometry_metrics["top2_recall"]
                >= base_metrics["top2_recall"]
                and not per_game_top2_losses
            ),
            "holdout_top2_noninferior": (
                mean_seed_holdout["geometry"]["top2_recall"]
                >= mean_seed_holdout["base"]["top2_recall"]
            ),
            "fold_wins_required": 4,
            "fold_wins_observed": fold_wins,
        },
        "claim_boundary": (
            "Game-disjoint public OOF and an independent generated-game holdout. "
            "This measures immediate board-change ranking, not hidden game score."
        ),
    }
    report["decision"]["promote"] = all(
        (
            report["decision"]["top1_mde_met"],
            report["decision"]["top2_noninferior"],
            report["decision"]["holdout_top2_noninferior"],
            fold_wins >= 4,
        )
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--noop-dataset",
        type=Path,
        default=DEFAULT_NOOP_DATASET,
    )
    parser.add_argument("--holdout", type=Path, default=DEFAULT_HOLDOUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--trees", type=int, default=300)
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--min-samples-leaf", type=int, default=3)
    parser.add_argument("--extra-weight", type=float, default=1.0)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[20261030, 20261031, 20261032],
    )
    parser.add_argument("--mde", type=float, default=0.01)
    args = parser.parse_args()
    report = run(args)
    print(
        json.dumps(
            {
                "aggregate": report["aggregate"],
                "seed_deltas": report["seed_deltas"],
                "fold_top1_wins": report["fold_top1_wins"],
                "mean_seed_holdout": report["mean_seed_holdout"],
                "decision": report["decision"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
