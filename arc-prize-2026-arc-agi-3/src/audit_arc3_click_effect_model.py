"""Game-disjoint click-effect ranking audit on official-public labels."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.arc3_click_effect import FEATURE_NAMES


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


DEFAULT_DATASET = (
    ROOT / "datasets" / "arc3_public_click_counterfactual_v1"
)
def _feature(record: dict[str, Any]) -> list[float]:
    raw = record.get("features") or {}
    return [
        float(raw.get("component_found") or 0),
        float(raw.get("component_area_fraction") or 0),
        float(raw.get("component_height") or 0) / 64.0,
        float(raw.get("component_width") or 0) / 64.0,
        min(8.0, float(raw.get("component_aspect") or 0)) / 8.0,
        float(raw.get("relative_row") or 0),
        float(raw.get("relative_col") or 0),
        float(raw.get("distance_center") or 0),
        float(raw.get("same_color_component_count") or 0) / 16.0,
        float(raw.get("same_area_component_count") or 0) / 16.0,
        float(raw.get("component_count") or 0) / 32.0,
        float(raw.get("nearest_component_distance") or 0),
        float(raw.get("aligned_component_count") or 0) / 16.0,
        float(raw.get("recent_click_count") or 0) / 16.0,
    ]


def load_records(
    dataset: Path,
) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]]]:
    records = []
    rows = []
    labels = []
    for path in sorted((dataset / "games").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if item.get("probe_error"):
                continue
            records.append(item)
            rows.append(_feature(item))
            labels.append(int(bool(item.get("gameplay_changed"))))
    return (
        np.asarray(rows, dtype=float),
        np.asarray(labels, dtype=int),
        records,
    )


def _model(name: str) -> Any:
    if name == "baseline":
        return make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=0.2,
                max_iter=2_000,
                class_weight="balanced",
            ),
        )
    if name == "logistic":
        return make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=0.15,
                max_iter=2_000,
                class_weight="balanced",
            ),
        )
    if name == "extra_trees":
        return ExtraTreesClassifier(
            n_estimators=160,
            max_depth=10,
            min_samples_leaf=6,
            max_features=0.85,
            class_weight="balanced",
            random_state=20261025,
            n_jobs=1,
        )
    raise ValueError(name)


def _fit_predict(
    name: str,
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    if name == "baseline":
        features_train = x_train[:, [0, 1, 7, 10]]
        features_test = x_test[:, [0, 1, 7, 10]]
    else:
        features_train = x_train
        features_test = x_test
    model = _model(name)
    model.fit(features_train, y_train)
    probabilities = model.predict_proba(features_test)[:, 1]
    return (probabilities >= 0.5).astype(int), probabilities


def _group_key(record: dict[str, Any]) -> tuple[str, int, int]:
    return (
        str(record["game"]),
        int(record["level"]),
        int(record["checkpoint_offset"]),
    )


def _ranking_metrics(
    records: list[dict[str, Any]],
    scores: np.ndarray,
) -> dict[str, Any]:
    grouped: dict[tuple[str, int, int], list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        grouped[_group_key(record)].append(index)
    model_hits = 0
    random_expected = 0.0
    oracle_groups = 0
    route_hits = 0
    route_groups = 0
    area_hits = 0
    top2_recall = []
    for indexes in grouped.values():
        labels = [int(bool(records[index]["gameplay_changed"])) for index in indexes]
        if not labels:
            continue
        oracle = int(any(labels))
        oracle_groups += oracle
        random_expected += sum(labels) / len(labels)
        model_index = max(indexes, key=lambda index: float(scores[index]))
        model_hits += int(bool(records[model_index]["gameplay_changed"]))
        area_index = max(
            indexes,
            key=lambda index: float(
                (records[index].get("features") or {}).get(
                    "component_area_fraction",
                    0.0,
                )
            ),
        )
        area_hits += int(bool(records[area_index]["gameplay_changed"]))
        route_indexes = [
            index for index in indexes if records[index].get("is_route_next_action")
        ]
        if route_indexes:
            route_groups += 1
            route_hits += int(
                bool(records[route_indexes[0]].get("gameplay_changed"))
            )
        ranked = sorted(indexes, key=lambda index: float(scores[index]), reverse=True)
        top2_recall.append(
            sum(bool(records[index]["gameplay_changed"]) for index in ranked[:2])
            / max(1, sum(labels))
        )
    groups = max(1, len(grouped))
    return {
        "groups": len(grouped),
        "oracle_positive_group_rate": oracle_groups / groups,
        "model_top1_positive_rate": model_hits / groups,
        "random_top1_positive_rate": random_expected / groups,
        "largest_component_top1_positive_rate": area_hits / groups,
        "route_next_positive_rate": route_hits / max(1, route_groups),
        "route_next_groups": route_groups,
        "model_top2_effective_recall": float(np.mean(top2_recall)),
    }


def _binary_metrics(
    labels: np.ndarray,
    predictions: np.ndarray,
    probabilities: np.ndarray,
) -> dict[str, Any]:
    return {
        "samples": len(labels),
        "positive_rate": float(labels.mean()),
        "accuracy": float(accuracy_score(labels, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predictions)),
        "auc": float(roc_auc_score(labels, probabilities)),
        "predicted_positive_rate": float(predictions.mean()),
    }


def evaluate_fixed(
    records: list[dict[str, Any]],
    x: np.ndarray,
    y: np.ndarray,
) -> dict[str, Any]:
    train = np.asarray([item["split"] == "train" for item in records], dtype=bool)
    test = ~train
    report = {}
    for name in ("baseline", "logistic", "extra_trees"):
        predictions, probabilities = _fit_predict(
            name,
            x[train],
            y[train],
            x[test],
        )
        test_records = [item for item, keep in zip(records, test) if keep]
        report[name] = {
            "binary": _binary_metrics(y[test], predictions, probabilities),
            "ranking": _ranking_metrics(test_records, probabilities),
        }
    return report


def evaluate_grouped(
    records: list[dict[str, Any]],
    x: np.ndarray,
    y: np.ndarray,
    *,
    folds: int = 5,
) -> dict[str, Any]:
    groups = np.asarray([item["game"] for item in records])
    splitter = StratifiedGroupKFold(
        n_splits=folds,
        shuffle=True,
        random_state=20261025,
    )
    report = {}
    for name in ("baseline", "logistic", "extra_trees"):
        probabilities = np.zeros(len(y), dtype=float)
        predictions = np.zeros(len(y), dtype=int)
        fold_rows = []
        for fold, (train, test) in enumerate(splitter.split(x, y, groups), start=1):
            fold_predictions, fold_probabilities = _fit_predict(
                name,
                x[train],
                y[train],
                x[test],
            )
            predictions[test] = fold_predictions
            probabilities[test] = fold_probabilities
            fold_rows.append(
                {
                    "fold": fold,
                    "test_games": sorted(set(groups[test])),
                    **_binary_metrics(
                        y[test],
                        fold_predictions,
                        fold_probabilities,
                    ),
                }
            )
        report[name] = {
            "binary": _binary_metrics(y, predictions, probabilities),
            "ranking": _ranking_metrics(records, probabilities),
            "folds": fold_rows,
        }
    return report


def run(dataset: Path) -> dict[str, Any]:
    x, y, records = load_records(dataset)
    if not records:
        raise SystemExit("no click records found")
    fixed = evaluate_fixed(records, x, y)
    grouped = evaluate_grouped(records, x, y)
    best_name = max(
        ("logistic", "extra_trees"),
        key=lambda name: grouped[name]["ranking"]["model_top1_positive_rate"],
    )
    best = grouped[best_name]["ranking"]
    decision = (
        "candidate_for_outcome_test"
        if (
            best["model_top1_positive_rate"]
            > best["random_top1_positive_rate"] + 0.03
            and best["model_top1_positive_rate"]
            > best["largest_component_top1_positive_rate"]
            and grouped[best_name]["binary"]["auc"]
            > grouped["baseline"]["binary"]["auc"]
        )
        else "reject_no_robust_click_ranking_increment"
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "records": len(records),
        "games": len({item["game"] for item in records}),
        "positive_rate": float(y.mean()),
        "effect_counts": dict(
            Counter(str(item["effect_class"]) for item in records)
        ),
        "feature_names": list(FEATURE_NAMES),
        "fixed_split": fixed,
        "grouped_cv": grouped,
        "best_model": best_name,
        "decision": decision,
        "claim_boundary": (
            "One-step official-public click labels only. Candidate ranking "
            "must still pass complete-game exact-engine evaluation."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_CLICK_EFFECT_MODEL_AUDIT.json",
    )
    args = parser.parse_args()
    report = run(args.dataset)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
