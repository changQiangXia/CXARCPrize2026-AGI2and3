"""Train and audit a tree ranker with short-window action-history features."""

from __future__ import annotations

import argparse
import collections
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from src.arc3_counterfactual_effect import FEATURE_NAMES, extract_features
from src.train_arc3_counterfactual_direction_effect_trees import (
    _records,
    _sha256,
    make_game_folds,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
DEFAULT_EXTRA = ROOT / "datasets" / "arc3_public_noop_direction_v1"
DEFAULT_DENSE = ROOT / "datasets" / "arc3_skyfall_counterfactual_direction_dense_v2"
DEFAULT_V4_REPORT = ROOT / "research" / "ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_V4_CV.json"
DEFAULT_V4_DENSE = ROOT / "research" / "ARC3_TREE_DENSE_SKYFALL_V4_20261030.json"
DEFAULT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_direction_effect_trees_history_v1.json"
)
DEFAULT_REPORT = (
    ROOT / "research" / "ARC3_TREE_HISTORY_FEATURE_CV_20261030.json"
)
ACTION_TO_ID = {"UP": 1, "DOWN": 2, "LEFT": 3, "RIGHT": 4, "SPACE": 5}
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
HISTORY_FEATURE_NAMES = (
    "trailing_action_run_length",
    "candidate_continues_run",
    "candidate_continues_long_run",
    "recent_switch_fraction",
    "recent_reverse_fraction",
    "last_three_candidate_fraction",
    "candidate_matches_penultimate",
    "last_three_same",
)
HISTORY_FEATURE_SETS = {
    "full": HISTORY_FEATURE_NAMES,
    "run_only": (
        "trailing_action_run_length",
        "candidate_continues_run",
        "candidate_continues_long_run",
    ),
    "switch_run": (
        "trailing_action_run_length",
        "candidate_continues_run",
        "candidate_continues_long_run",
        "recent_switch_fraction",
        "recent_reverse_fraction",
    ),
}


def _board(record: dict[str, Any]) -> np.ndarray:
    return np.asarray(
        [
            [COLOR_CHARS.index(char) for char in row]
            for row in record["board_ascii"].splitlines()
        ],
        dtype=np.int16,
    )


def _history_ids(record: dict[str, Any]) -> list[int]:
    return [
        ACTION_TO_ID[action]
        for action in record.get("recent_actions") or []
        if action in ACTION_TO_ID
    ]


def _trailing_run(history: list[int]) -> int:
    if not history:
        return 0
    last = history[-1]
    run = 0
    for action in reversed(history):
        if action != last:
            break
        run += 1
    return run


def _reverse_pair(left: int, right: int) -> bool:
    return {left, right} in ({1, 2}, {3, 4})


def _history_features(
    history: list[int],
    action_id: int,
    feature_names: tuple[str, ...] = HISTORY_FEATURE_NAMES,
) -> list[float]:
    run = _trailing_run(history)
    last = history[-1] if history else None
    penultimate = history[-2] if len(history) >= 2 else None
    recent = history[-3:]
    switches = sum(
        left != right
        for left, right in zip(history[:-1], history[1:])
    )
    reverse_pairs = sum(
        _reverse_pair(left, right)
        for left, right in zip(history[:-1], history[1:])
    )
    same_short = recent.count(int(action_id)) / max(1, len(recent))
    last_three_same = (
        len(recent) == 3 and len(set(recent)) == 1
    )
    values = {
        "trailing_action_run_length": min(run, 12) / 12.0,
        "candidate_continues_run": (
            float(last == action_id) * min(run, 12) / 12.0
        ),
        "candidate_continues_long_run": float(
            last == action_id and run >= 3
        ),
        "recent_switch_fraction": switches / max(1, len(history) - 1),
        "recent_reverse_fraction": reverse_pairs / max(1, len(history) - 1),
        "last_three_candidate_fraction": same_short,
        "candidate_matches_penultimate": float(penultimate == action_id),
        "last_three_same": float(last_three_same),
    }
    return [values[name] for name in feature_names]


def _extended_features(
    board: np.ndarray,
    action_id: int,
    history: list[int],
    history_feature_names: tuple[str, ...] = HISTORY_FEATURE_NAMES,
) -> list[float]:
    return [
        *extract_features(board, action_id, history),
        *_history_features(history, action_id, history_feature_names),
    ]


def _matrix(
    records: list[dict[str, Any]],
    history_feature_names: tuple[str, ...] = HISTORY_FEATURE_NAMES,
) -> tuple[np.ndarray, np.ndarray]:
    rows = []
    labels = []
    for record in records:
        board = _board(record)
        history = _history_ids(record)
        positive = set(record["positive_actions"])
        for action in record["valid_actions"]:
            rows.append(
                _extended_features(
                    board,
                    ACTION_TO_ID[action],
                    history,
                    history_feature_names,
                )
            )
            labels.append(int(action in positive))
    return np.asarray(rows, dtype=float), np.asarray(labels, dtype=int)


def _ranked_rows(
    records: list[dict[str, Any]],
    probabilities: dict[str, dict[str, float]],
) -> list[dict[str, Any]]:
    result = []
    for record in records:
        scores = probabilities[record["record_id"]]
        order = sorted(
            record["valid_actions"],
            key=lambda action: (
                -scores[action],
                record["valid_actions"].index(action),
            ),
        )
        result.append(
            {
                "record_id": record["record_id"],
                "game": record["game"],
                "level": record.get("level"),
                "positive_actions": record["positive_actions"],
                "valid_actions": record["valid_actions"],
                "prediction": order[0],
                "top2": order[:2],
                "probabilities": scores,
                "margin": scores[order[0]] - scores[order[1]],
            }
        )
    return result


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_game: defaultdict[str, list[dict[str, Any]]] = collections.defaultdict(
        list
    )
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {}
    deltas = []
    for game, game_rows in sorted(by_game.items()):
        top1 = statistics.mean(
            row["prediction"] in row["positive_actions"]
            for row in game_rows
        )
        top2 = statistics.mean(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in game_rows
        )
        random_hit = statistics.mean(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in game_rows
        )
        per_game[game] = {
            "states": len(game_rows),
            "top1": top1,
            "top2_recall": top2,
            "random_hit": random_hit,
            "delta": top1 - random_hit,
            "top1_hits": sum(
                row["prediction"] in row["positive_actions"]
                for row in game_rows
            ),
            "top2_hits": sum(
                bool(set(row["top2"]) & set(row["positive_actions"]))
                for row in game_rows
            ),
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
        "mean_game_top2_recall": statistics.mean(
            row["top2_recall"] for row in per_game.values()
        ),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
    }


def _export_model(
    model: ExtraTreesClassifier,
    history_feature_names: tuple[str, ...] = HISTORY_FEATURE_NAMES,
) -> dict[str, Any]:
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
        "model": "extra_trees_immediate_effective_action_history",
        "feature_names": [*FEATURE_NAMES, *history_feature_names],
        "trees": trees,
        "training_policy": (
            "Official-public one-step counterfactual controls only; "
            "Skyfall is evaluation-only."
        ),
        "claim_boundary": (
            "Immediate board-change action ranking only, not complete-game "
            "score."
        ),
    }


def _model_predict(
    payload: dict[str, Any],
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    history_feature_names = tuple(
        payload["feature_names"][len(FEATURE_NAMES) :]
    )
    probabilities = {}
    for record in records:
        board = _board(record)
        history = _history_ids(record)
        values = np.asarray(
            [
                _extended_features(
                    board,
                    ACTION_TO_ID[action],
                    history,
                    history_feature_names,
                )
                for action in record["valid_actions"]
            ],
            dtype=float,
        )
        result = np.zeros(len(values), dtype=float)
        for tree in payload["trees"]:
            left = tree["children_left"]
            right = tree["children_right"]
            feature = tree["feature"]
            threshold = tree["threshold"]
            positive = tree["positive"]
            for index, row in enumerate(values):
                node = 0
                while feature[node] != -2:
                    if row[feature[node]] <= threshold[node]:
                        node = left[node]
                    else:
                        node = right[node]
                result[index] += positive[node]
        result /= max(1, len(payload["trees"]))
        probabilities[record["record_id"]] = dict(
            zip(record["valid_actions"], map(float, result))
        )
    return _ranked_rows(records, probabilities)


def train(args: argparse.Namespace) -> dict[str, Any]:
    history_feature_names = HISTORY_FEATURE_SETS[args.history_feature_set]
    records = []
    seen = set()
    dataset_sources = [args.dataset, *args.extra_dataset]
    for dataset in dataset_sources:
        for record in _records(dataset / "records.jsonl"):
            if record["record_id"] in seen:
                continue
            seen.add(record["record_id"])
            record["_dataset_label"] = dataset.name
            records.append(record)
    folds = make_game_folds(records, args.folds)
    oof_probabilities = {}
    fold_reports = []
    for fold in range(args.folds):
        train_records = [
            record for record in records if folds[record["game"]] != fold
        ]
        test_records = [
            record for record in records if folds[record["game"]] == fold
        ]
        train_x, train_y = _matrix(train_records, history_feature_names)
        model = ExtraTreesClassifier(
            n_estimators=args.trees,
            max_depth=args.max_depth,
            min_samples_leaf=args.min_samples_leaf,
            class_weight="balanced",
            random_state=args.seed + fold,
            n_jobs=args.workers,
        )
        model.fit(train_x, train_y)
        test_x = np.asarray(
            [
                [
                    *_extended_features(
                        _board(record),
                        ACTION_TO_ID[action],
                        _history_ids(record),
                        history_feature_names,
                    )
                ]
                for record in test_records
                for action in record["valid_actions"]
            ],
            dtype=float,
        )
        probabilities = model.predict_proba(test_x)[
            :, list(model.classes_).index(1)
        ]
        offset = 0
        for record in test_records:
            count = len(record["valid_actions"])
            oof_probabilities[record["record_id"]] = dict(
                zip(
                    record["valid_actions"],
                    map(float, probabilities[offset : offset + count]),
                )
            )
            offset += count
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
    oof_rows = _ranked_rows(records, oof_probabilities)
    oof_metrics = _metrics(oof_rows)
    subset_metrics = {}
    for label in sorted({record["_dataset_label"] for record in records}):
        selected_ids = {
            record["record_id"]
            for record in records
            if record["_dataset_label"] == label
        }
        subset_metrics[label] = _metrics(
            [row for row in oof_rows if row["record_id"] in selected_ids]
        )

    v4 = json.loads(args.v4_report.read_text(encoding="utf-8"))
    v4_rows = {row["record_id"]: row for row in v4["oof_rows"]}
    matched_ids = sorted(v4_rows)
    v4_matched = [v4_rows[record_id] for record_id in matched_ids]
    extended_matched = [row for row in oof_rows if row["record_id"] in set(matched_ids)]
    paired = {
        "v4": _metrics(v4_matched),
        "history": _metrics(extended_matched),
    }
    paired["delta_top1"] = (
        paired["history"]["top1"] - paired["v4"]["top1"]
    )
    paired["delta_top2"] = (
        paired["history"]["top2_recall"] - paired["v4"]["top2_recall"]
    )
    paired["top1_hits_delta"] = (
        sum(
            row["prediction"] in row["positive_actions"]
            for row in extended_matched
        )
        - sum(
            row["prediction"] in row["positive_actions"]
            for row in v4_matched
        )
    )
    paired["top2_hits_delta"] = (
        sum(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in extended_matched
        )
        - sum(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in v4_matched
        )
    )
    per_game_top2_delta = {
        game: (
            paired["history"]["per_game"].get(game, {}).get("top2_hits", 0)
            - paired["v4"]["per_game"].get(game, {}).get("top2_hits", 0)
        )
        for game in sorted(
            set(paired["history"]["per_game"])
            | set(paired["v4"]["per_game"])
        )
    }
    paired["per_game_top2_hits_delta"] = per_game_top2_delta

    final_x, final_y = _matrix(records, history_feature_names)
    final_model = ExtraTreesClassifier(
        n_estimators=args.trees,
        max_depth=args.max_depth,
        min_samples_leaf=args.min_samples_leaf,
        class_weight="balanced",
        random_state=args.seed,
        n_jobs=args.workers,
    )
    final_model.fit(final_x, final_y)
    payload = _export_model(final_model, history_feature_names)
    payload["created_at"] = datetime.now(timezone.utc).isoformat()
    args.model.parent.mkdir(parents=True, exist_ok=True)
    args.model.write_text(
        json.dumps(payload, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    dense_records = _records(args.dense_dataset / "records.jsonl")
    dense_rows = _model_predict(payload, dense_records)
    dense_metrics = _metrics(dense_rows)
    v4_dense = json.loads(args.v4_dense.read_text(encoding="utf-8"))
    dense_paired = {
        "v4": v4_dense["metrics"],
        "history": dense_metrics,
        "delta_top1": dense_metrics["top1"] - v4_dense["metrics"]["top1"],
        "delta_top2": (
            dense_metrics["top2_recall"]
            - v4_dense["metrics"]["top2_recall"]
        ),
    }

    no_top2_regression = (
        paired["delta_top2"] >= 0
        and subset_metrics["arc3_public_noop_direction_v1"]["top2_recall"]
        >= v4["subset_oof"]["arc3_public_noop_direction_v1"]["top2_recall"]
        and dense_paired["delta_top2"] >= 0
        and all(delta >= 0 for delta in per_game_top2_delta.values())
    )
    decision = {
        "mde_absolute": args.mde,
        "top1_gain": paired["delta_top1"],
        "top2_delta": paired["delta_top2"],
        "no_top2_regression": no_top2_regression,
        "keep": bool(no_top2_regression and paired["delta_top1"] >= args.mde),
    }
    decision["status"] = "keep" if decision["keep"] else "reject"
    decision["reason"] = (
        "The history model clears the registered MDE without losing a top-two "
        "hit."
        if decision["keep"]
        else "The history model fails the registered top-one MDE or loses a "
        "top-two hit."
    )
    report = {
        "schema_version": 1,
        "created_at": payload["created_at"],
        "dataset": str(args.dataset.resolve()),
        "extra_datasets": [
            str(dataset.resolve()) for dataset in args.extra_dataset
        ],
        "dense_dataset": str(args.dense_dataset.resolve()),
        "fold_by_game": folds,
        "folds": fold_reports,
        "oof": oof_metrics,
        "subset_oof": subset_metrics,
        "paired_v4": paired,
        "dense_skyfall": dense_paired,
        "feature_names": payload["feature_names"],
        "history_feature_set": args.history_feature_set,
        "seed": args.seed,
        "max_depth": args.max_depth,
        "min_samples_leaf": args.min_samples_leaf,
        "model": str(args.model.resolve()),
        "model_sha256": _sha256(args.model),
        "decision": decision,
        "oof_rows": oof_rows,
        "dense_rows": dense_rows,
        "claim_boundary": (
            "Game-disjoint official-public OOF plus evaluation-only dense "
            "Skyfall OOD. Immediate board change is not complete-game RHAE."
        ),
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
    parser.add_argument(
        "--extra-dataset",
        type=Path,
        action="append",
        default=[DEFAULT_EXTRA],
    )
    parser.add_argument("--dense-dataset", type=Path, default=DEFAULT_DENSE)
    parser.add_argument("--v4-report", type=Path, default=DEFAULT_V4_REPORT)
    parser.add_argument("--v4-dense", type=Path, default=DEFAULT_V4_DENSE)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--trees", type=int, default=300)
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--min-samples-leaf", type=int, default=3)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--mde", type=float, default=0.005)
    parser.add_argument(
        "--history-feature-set",
        choices=sorted(HISTORY_FEATURE_SETS),
        default="full",
    )
    args = parser.parse_args()
    report = train(args)
    print(
        json.dumps(
            {
                "oof": report["oof"],
                "subset_oof": report["subset_oof"],
                "paired_v4": {
                    key: report["paired_v4"][key]
                    for key in (
                        "delta_top1",
                        "delta_top2",
                        "top1_hits_delta",
                        "top2_hits_delta",
                        "per_game_top2_hits_delta",
                    )
                },
                "dense_skyfall": {
                    key: report["dense_skyfall"][key]
                    for key in ("history", "v4", "delta_top1", "delta_top2")
                },
                "decision": report["decision"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
