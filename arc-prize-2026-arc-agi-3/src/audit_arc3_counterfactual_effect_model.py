"""Game-disjoint effect-model audit on official-public counterfactual labels."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


DEFAULT_DATASET = ROOT / "datasets" / "arc3_public_counterfactual_v1"
FEATURE_NAMES = (
    "action_1_up",
    "action_2_down",
    "action_3_left",
    "action_4_right",
    "action_5_interact",
    "recent_action_count",
    "recent_same_fraction",
    "recent_unique_actions",
    "last_same",
    "last_inverse",
    "foreground_ratio",
    "color_count",
    "foreground_color_count",
    "foreground_spread",
)
EFFECT_CLASSES = (
    "noop",
    "hud_only",
    "gameplay_change",
    "level_completed",
    "shape_change",
    "unknown",
)


def _feature(record: dict[str, Any]) -> list[float]:
    raw = record.get("features") or {}
    one_hot = list(raw.get("action_one_hot") or [0] * 5)
    return [
        *[float(value) for value in one_hot],
        float(raw.get("recent_action_count") or 0) / 16.0,
        float(raw.get("recent_same_fraction") or 0),
        float(raw.get("recent_unique_actions") or 0) / 5.0,
        float(raw.get("last_same") or 0),
        float(raw.get("last_inverse") or 0),
        float(raw.get("foreground_ratio") or 0),
        float(raw.get("color_count") or 0) / 16.0,
        float(raw.get("foreground_color_count") or 0) / 16.0,
        float(raw.get("foreground_std_x") or 0) / 64.0,
    ]


def load_dataset(dataset: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[dict[str, Any]]]:
    rows = []
    binary = []
    effects = []
    groups = []
    records = []
    for path in sorted((dataset / "games").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if item.get("probe_error"):
                continue
            effect = str(item.get("effect_class") or "unknown")
            if effect not in EFFECT_CLASSES:
                effect = "unknown"
            rows.append(_feature(item))
            effects.append(effect)
            binary.append(
                int(effect not in {"noop", "hud_only", "unknown"})
            )
            groups.append(str(item.get("game") or ""))
            records.append(item)
    return (
        np.asarray(rows, dtype=float),
        np.asarray(binary, dtype=int),
        np.asarray(effects, dtype=object),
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
                C=0.2,
                max_iter=2_000,
                class_weight="balanced",
            ),
        )
    if name == "extra_trees":
        return ExtraTreesClassifier(
            n_estimators=160,
            max_depth=10,
            min_samples_leaf=4,
            max_features=0.85,
            class_weight="balanced",
            random_state=20261025,
            n_jobs=1,
        )
    raise ValueError(name)


def _binary_metrics(
    labels: np.ndarray,
    predictions: np.ndarray,
    probabilities: np.ndarray,
) -> dict[str, Any]:
    return {
        "samples": int(len(labels)),
        "positive_rate": float(labels.mean()),
        "accuracy": float(accuracy_score(labels, predictions)),
        "balanced_accuracy": float(
            balanced_accuracy_score(labels, predictions)
        ),
        "auc": float(roc_auc_score(labels, probabilities)),
        "predicted_positive_rate": float(predictions.mean()),
    }


def _multiclass_metrics(
    labels: np.ndarray,
    predictions: np.ndarray,
) -> dict[str, Any]:
    return {
        "samples": int(len(labels)),
        "accuracy": float(accuracy_score(labels, predictions)),
        "macro_f1": float(
            f1_score(labels, predictions, average="macro")
        ),
        "classes": sorted(set(labels.tolist()) | set(predictions.tolist())),
    }


def _fit_predict(
    name: str,
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    model = _model(name)
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    probabilities = model.predict_proba(x_test)
    positive_column = list(model.classes_).index(1)
    return predictions, probabilities[:, positive_column]


def _fit_predict_multiclass(
    name: str,
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
) -> tuple[np.ndarray, dict[str, list[float]]]:
    model = _model(name)
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    raw = model.predict_proba(x_test)
    probabilities = {
        str(label): raw[:, index].tolist()
        for index, label in enumerate(model.classes_)
    }
    return predictions, probabilities


def fixed_split(
    records: list[dict[str, Any]],
    x: np.ndarray,
    binary: np.ndarray,
    effects: np.ndarray,
) -> dict[str, Any]:
    train = np.asarray(
        [item.get("split") == "train" for item in records],
        dtype=bool,
    )
    validation = ~train
    report = {}
    for name in ("baseline", "logistic", "extra_trees"):
        features = x[:, :5] if name == "baseline" else x
        predictions, probabilities = _fit_predict(
            name,
            features[train],
            binary[train],
            features[validation],
        )
        report[name] = {
            "binary": _binary_metrics(
                binary[validation],
                predictions,
                probabilities,
            ),
        }
        if name != "baseline":
            effect_predictions, _ = _fit_predict_multiclass(
                name,
                features[train],
                effects[train],
                features[validation],
            )
            report[name]["multiclass"] = _multiclass_metrics(
                effects[validation],
                effect_predictions,
            )
    return report


def grouped_cv(
    records: list[dict[str, Any]],
    x: np.ndarray,
    binary: np.ndarray,
    effects: np.ndarray,
    *,
    folds: int = 5,
) -> dict[str, Any]:
    groups = np.asarray([item.get("game") for item in records])
    splitter = StratifiedGroupKFold(
        n_splits=folds,
        shuffle=True,
        random_state=20261025,
    )
    report = {}
    for name in ("baseline", "logistic", "extra_trees"):
        binary_predictions = np.zeros(len(binary), dtype=int)
        binary_probabilities = np.zeros(len(binary), dtype=float)
        effect_predictions = np.zeros(len(effects), dtype=object)
        fold_rows = []
        for fold, (train, test) in enumerate(
            splitter.split(x, binary, groups),
            start=1,
        ):
            features = x[:, :5] if name == "baseline" else x
            predictions, probabilities = _fit_predict(
                name,
                features[train],
                binary[train],
                features[test],
            )
            binary_predictions[test] = predictions
            binary_probabilities[test] = probabilities
            fold_rows.append(
                {
                    "fold": fold,
                    "test_games": sorted(set(groups[test])),
                    "test_samples": int(test.sum()),
                    **_binary_metrics(
                        binary[test],
                        predictions,
                        probabilities,
                    ),
                }
            )
            if name != "baseline":
                effect_predictions[test], _ = _fit_predict_multiclass(
                    name,
                    features[train],
                    effects[train],
                    features[test],
                )
        report[name] = {
            "binary": _binary_metrics(
                binary,
                binary_predictions,
                binary_probabilities,
            ),
            "folds": fold_rows,
        }
        if name != "baseline":
            report[name]["multiclass"] = _multiclass_metrics(
                effects,
                effect_predictions,
            )
    return report


def run(dataset: Path) -> dict[str, Any]:
    x, binary, effects, records = load_dataset(dataset)
    games = sorted({str(item.get("game")) for item in records})
    if not records:
        raise SystemExit("no counterfactual records found")
    fixed = fixed_split(records, x, binary, effects)
    cv = grouped_cv(records, x, binary, effects)
    baseline_auc = cv["baseline"]["binary"]["auc"]
    best_name = max(
        ("logistic", "extra_trees"),
        key=lambda name: cv[name]["binary"]["auc"],
    )
    best = cv[best_name]["binary"]
    fixed_best = fixed[best_name]["binary"]
    decision = (
        "candidate_for_outcome_test"
        if (
            best["auc"] > baseline_auc + 0.01
            and best["balanced_accuracy"]
            > cv["baseline"]["binary"]["balanced_accuracy"] + 0.01
            and fixed_best["auc"] > fixed["baseline"]["binary"]["auc"]
        )
        else "reject_no_robust_increment_over_action_baseline"
    )
    effect_counts = Counter(effects.tolist())
    per_game_effects = {
        game: dict(
            Counter(
                effect
                for effect, item in zip(effects, records)
                if item.get("game") == game
            )
        )
        for game in games
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "records": len(records),
        "games_with_records": len(games),
        "feature_names": list(FEATURE_NAMES),
        "effect_counts": dict(effect_counts),
        "per_game_effects": per_game_effects,
        "binary_positive_rate": float(binary.mean()),
        "fixed_split": fixed,
        "grouped_cv": cv,
        "best_model": best_name,
        "decision": decision,
        "claim_boundary": (
            "One-step official-public effect labels only. The model is not "
            "integrated unless complete-game outcome testing later supports it."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_COUNTERFACTUAL_EFFECT_MODEL_AUDIT.json",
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
