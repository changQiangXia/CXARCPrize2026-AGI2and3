"""Train a game-disjoint tree ranker for immediate effective actions."""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from src.arc3_counterfactual_effect import FEATURE_NAMES, extract_features
from src.arc3_counterfactual_effect_trees import CounterfactualEffectTreeModel
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
DEFAULT_QWEN_REPORT = (
    ROOT
    / "research"
    / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_RUNTIMECHARS_CLASSIFIER_CV.json"
)
DEFAULT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v1.json"
)
DEFAULT_REPORT = (
    ROOT / "research" / "ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_CV.json"
)
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
ACTION_TO_ID = {"UP": 1, "DOWN": 2, "LEFT": 3, "RIGHT": 4, "SPACE": 5}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _board(record: dict[str, Any]) -> np.ndarray:
    return np.asarray(
        [
            [COLOR_CHARS.index(char) for char in row]
            for row in record["board_ascii"].splitlines()
        ],
        dtype=np.int16,
    )


def _history(record: dict[str, Any]) -> list[int]:
    return [
        ACTION_TO_ID[action]
        for action in record.get("recent_actions") or []
        if action in ACTION_TO_ID
    ]


def _matrix(records: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    rows = []
    labels = []
    for record in records:
        board = _board(record)
        history = _history(record)
        positive = set(record["positive_actions"])
        for action in record["valid_actions"]:
            rows.append(
                extract_features(
                    board,
                    ACTION_TO_ID[action],
                    history,
                )
            )
            labels.append(int(action in positive))
    return np.asarray(rows, dtype=float), np.asarray(labels, dtype=int)


def _sample_weights(
    records: list[dict[str, Any]],
    extra_dataset_names: set[str],
    extra_weight: float,
    balance_games: bool,
) -> np.ndarray:
    game_counts = collections.Counter(record["game"] for record in records)
    weights = []
    for record in records:
        weight = (
            float(extra_weight)
            if record.get("_dataset_label") in extra_dataset_names
            else 1.0
        )
        if balance_games:
            weight /= max(1, game_counts[record["game"]])
        weights.extend([weight] * len(record["valid_actions"]))
    return np.asarray(weights, dtype=float)


def _rank_records(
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
                "prediction": order[0],
                "top2": order[:2],
                "probabilities": scores,
            }
        )
    return output


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_game = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {}
    deltas = []
    for game, game_rows in sorted(by_game.items()):
        top1 = statistics.mean(
            row["prediction"] in row["positive_actions"]
            for row in game_rows
        )
        random_hit = statistics.mean(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in game_rows
        )
        per_game[game] = {
            "states": len(game_rows),
            "top1": top1,
            "random_hit": random_hit,
            "delta": top1 - random_hit,
        }
        deltas.append(top1 - random_hit)
    wins = sum(delta > 1e-12 for delta in deltas)
    losses = sum(delta < -1e-12 for delta in deltas)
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
        "random_hit": statistics.mean(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in rows
        ),
        "mean_game_delta": statistics.mean(deltas),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
    }


def _export_model(model: ExtraTreesClassifier) -> dict[str, Any]:
    trees = []
    for estimator in model.estimators_:
        tree = estimator.tree_
        values = tree.value[:, 0, :]
        totals = values.sum(axis=1)
        positive = np.divide(
            values[:, 1],
            totals,
            out=np.zeros_like(totals),
            where=totals != 0,
        )
        trees.append(
            {
                "children_left": tree.children_left.tolist(),
                "children_right": tree.children_right.tolist(),
                "feature": tree.feature.tolist(),
                "threshold": tree.threshold.astype(float).tolist(),
                "positive": positive.astype(float).tolist(),
            }
        )
    return {
        "schema_version": 1,
        "model": "extra_trees_immediate_effective_action",
        "feature_names": list(FEATURE_NAMES),
        "trees": trees,
    }


def train(args: argparse.Namespace) -> dict[str, Any]:
    records = []
    seen_ids = set()
    dataset_sources = [args.dataset, *args.extra_dataset]
    for dataset in dataset_sources:
        for record in _records(dataset / "records.jsonl"):
            if record["record_id"] in seen_ids:
                continue
            seen_ids.add(record["record_id"])
            record["_dataset_label"] = dataset.name
            records.append(record)
    folds = make_game_folds(records, args.folds)
    oof_probabilities: dict[str, dict[str, float]] = {}
    fold_reports = []
    for fold in range(args.folds):
        train_records = [
            record for record in records if folds[record["game"]] != fold
        ]
        test_records = [
            record for record in records if folds[record["game"]] == fold
        ]
        train_x, train_y = _matrix(train_records)
        extra_names = {dataset.name for dataset in args.extra_dataset}
        model = ExtraTreesClassifier(
            n_estimators=args.trees,
            max_depth=args.max_depth,
            min_samples_leaf=args.min_samples_leaf,
            class_weight="balanced",
            random_state=args.seed + fold,
            n_jobs=args.workers,
        )
        model.fit(
            train_x,
            train_y,
            sample_weight=_sample_weights(
                train_records,
                extra_names,
                args.extra_weight,
                args.balance_games,
            ),
        )
        for record in test_records:
            features = np.asarray(
                [
                    extract_features(
                        _board(record),
                        ACTION_TO_ID[action],
                        _history(record),
                    )
                    for action in record["valid_actions"]
                ],
                dtype=float,
            )
            probabilities = model.predict_proba(features)[
                :,
                list(model.classes_).index(1),
            ]
            oof_probabilities[record["record_id"]] = dict(
                zip(record["valid_actions"], map(float, probabilities))
            )
        fold_reports.append(
            {
                "fold": fold,
                "train_games": sorted(
                    {record["game"] for record in train_records}
                ),
                "test_games": sorted(
                    {record["game"] for record in test_records}
                ),
                "train_states": len(train_records),
                "test_states": len(test_records),
            }
        )

    oof_rows = _rank_records(records, oof_probabilities)
    metrics = _metrics(oof_rows)
    subset_metrics = {}
    for label in sorted(
        {record["_dataset_label"] for record in records}
    ):
        selected_ids = {
            record["record_id"]
            for record in records
            if record["_dataset_label"] == label
        }
        subset_metrics[label] = _metrics(
            [
                row
                for row in oof_rows
                if row["record_id"] in selected_ids
            ]
        )
    qwen = json.loads(args.qwen_report.read_text(encoding="utf-8"))
    qwen_rows = {row["record_id"]: row for row in qwen["oof_rows"]}
    matched = []
    for row in oof_rows:
        qwen_row = qwen_rows.get(row["record_id"])
        if qwen_row is None:
            continue
        matched.append(
            {
                **row,
                "qwen_top2": qwen_row["top2"],
                "fusion_top2": list(
                    dict.fromkeys([*row["top2"], *qwen_row["top2"]])
                )[:2],
            }
        )
    fusion_metrics = (
        {
            "top1": metrics["top1"],
            "top2_recall": statistics.mean(
                bool(set(row["fusion_top2"]) & set(row["positive_actions"]))
                for row in matched
            ),
            "union_top2_recall": statistics.mean(
                bool(
                    (
                        set(row["top2"])
                        | set(row["qwen_top2"])
                    )
                    & set(row["positive_actions"])
                )
                for row in matched
            ),
        }
        if matched
        else None
    )

    all_x, all_y = _matrix(records)
    extra_names = {dataset.name for dataset in args.extra_dataset}
    final_model = ExtraTreesClassifier(
        n_estimators=args.trees,
        max_depth=args.max_depth,
        min_samples_leaf=args.min_samples_leaf,
        class_weight="balanced",
        random_state=args.seed,
        n_jobs=args.workers,
    )
    final_model.fit(
        all_x,
        all_y,
        sample_weight=_sample_weights(
            records,
            extra_names,
            args.extra_weight,
            args.balance_games,
        ),
    )
    payload = _export_model(final_model)
    payload.update(
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "training_policy": (
                "Official-public one-step counterfactual controls only. "
                "No Skyfall or hidden data."
            ),
            "claim_boundary": (
                "Immediate board-change action ranking only; not a complete-"
                "game score estimate."
            ),
        }
    )
    args.model.parent.mkdir(parents=True, exist_ok=True)
    args.model.write_text(
        json.dumps(payload, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    pure = CounterfactualEffectTreeModel.load(args.model)
    sample_x = all_x[: min(32, len(all_x))]
    max_error = float(
        np.max(
            np.abs(
                pure.predict(sample_x)
                - final_model.predict_proba(sample_x)[
                    :,
                    list(final_model.classes_).index(1),
                ]
            )
        )
    )
    report = {
        "schema_version": 1,
        "created_at": payload["created_at"],
        "dataset": str(args.dataset.resolve()),
        "extra_datasets": [
            str(dataset.resolve()) for dataset in args.extra_dataset
        ],
        "qwen_report": str(args.qwen_report.resolve()),
        "fold_by_game": folds,
        "folds": fold_reports,
        "oof": metrics,
        "subset_oof": subset_metrics,
        "qwen_fusion": fusion_metrics,
        "oof_rows": oof_rows,
        "model": str(args.model.resolve()),
        "model_sha256": _sha256(args.model),
        "model_pure_numpy_max_error": max_error,
        "claim_boundary": payload["claim_boundary"],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--extra-dataset", type=Path, action="append", default=[])
    parser.add_argument("--extra-weight", type=float, default=1.0)
    parser.add_argument("--balance-games", action="store_true")
    parser.add_argument("--qwen-report", type=Path, default=DEFAULT_QWEN_REPORT)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--trees", type=int, default=300)
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--min-samples-leaf", type=int, default=3)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20261030)
    args = parser.parse_args()
    report = train(args)
    print(
        json.dumps(
            {
                "oof": report["oof"],
                "subset_oof": report["subset_oof"],
                "qwen_fusion": report["qwen_fusion"],
                "model": report["model"],
                "model_pure_numpy_max_error": report[
                    "model_pure_numpy_max_error"
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )
    if report["model_pure_numpy_max_error"] > 1e-9:
        raise SystemExit("pure NumPy export does not match sklearn")


if __name__ == "__main__":
    main()
