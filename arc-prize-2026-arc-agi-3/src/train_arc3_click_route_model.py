"""Train and audit a goal-aware component-click route-equivalence model."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_click_effect import FEATURE_NAMES, click_feature_row
from src.arc3_click_route_model import RouteClickModel
from src.build_arc3_public_click_counterfactual import _components


DEFAULT_DATASET = ROOT / "datasets" / "arc3_public_click_counterfactual_v1"
DEFAULT_OUTPUT = ROOT / "models" / "arc3_click_route_equivalence_v1.json"
DEFAULT_AUDIT = ROOT / "research" / "ARC3_CLICK_ROUTE_MODEL_AUDIT.json"


@dataclass(frozen=True)
class Group:
    game: str
    split: str
    features: np.ndarray
    positive: tuple[int, ...]
    baseline: int


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _board(text: str) -> np.ndarray:
    return np.asarray(
        [
            [int(char, 16) for char in row]
            for row in text.splitlines()
        ],
        dtype=np.int16,
    )


def load_groups(dataset: Path) -> tuple[list[Group], dict[str, Any]]:
    grouped: dict[tuple[str, int, int, str], list[dict[str, Any]]] = (
        defaultdict(list)
    )
    for path in sorted((dataset / "games").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            key = (
                str(record["game"]),
                int(record["level"]),
                int(record["checkpoint_offset"]),
                str(record["state_hash_full"]),
            )
            grouped[key].append(record)
    groups = []
    excluded_no_positive = 0
    for records in grouped.values():
        expected = next(
            (
                record.get("state_hash_after")
                for record in records
                if record.get("is_route_next_action")
            ),
            None,
        )
        candidates = sorted(
            (
                record
                for record in records
                if record.get("candidate_source") == "component_center"
                and not record.get("probe_error")
            ),
            key=lambda record: (int(record["row"]), int(record["col"])),
        )
        positive = tuple(
            index
            for index, record in enumerate(candidates)
            if expected is not None
            and record.get("state_hash_after") == expected
        )
        if expected is None or len(candidates) < 2 or not positive:
            excluded_no_positive += 1
            continue
        first = records[0]
        board = _board(str(first["board_ascii"]))
        components = _components(board)
        recent = [
            str(value)
            for value in (first.get("recent_actions") or [])
        ]
        features = np.asarray(
            [
                click_feature_row(
                    board,
                    int(record["row"]),
                    int(record["col"]),
                    components=components,
                    recent_actions=recent,
                )
                for record in candidates
            ],
            dtype=float,
        )
        last = recent[-1] if recent else ""
        baseline = next(
            (
                index
                for index, record in enumerate(candidates)
                if record["action"] == last
            ),
            None,
        )
        if baseline is None:
            baseline = max(
                range(len(candidates)),
                key=lambda index: float(
                    candidates[index]["features"].get(
                        "component_area_fraction"
                    )
                    or 0.0
                ),
            )
        groups.append(
            Group(
                game=str(first["game"]),
                split=str(first["split"]),
                features=features,
                positive=positive,
                baseline=baseline,
            )
        )
    return groups, {
        "source_groups": len(grouped),
        "eligible_groups": len(groups),
        "excluded_no_positive": excluded_no_positive,
        "games": len({group.game for group in groups}),
        "candidates": sum(len(group.features) for group in groups),
        "positive_candidates": sum(len(group.positive) for group in groups),
    }


def _matrix(groups: list[Group]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows = []
    labels = []
    sizes = []
    for group in groups:
        for index in range(len(group.features)):
            rows.append(group.features[index])
            labels.append(int(index in group.positive))
        sizes.append(len(group.features))
    return (
        np.asarray(rows, dtype=float),
        np.asarray(labels, dtype=int),
        np.asarray(sizes, dtype=int),
    )


def _fit_predict(
    train: list[Group],
    test: list[Group],
) -> tuple[list[int], list[float]]:
    train_x, train_y, train_sizes = _matrix(train)
    test_x, _, test_sizes = _matrix(test)
    weights = np.concatenate(
        [np.full(size, 1.0 / size) for size in train_sizes]
    )
    scaler = StandardScaler()
    normalized = scaler.fit_transform(train_x)
    model = LogisticRegression(
        C=0.2,
        max_iter=2_000,
        class_weight="balanced",
    )
    model.fit(normalized, train_y, sample_weight=weights)
    probabilities = model.predict_proba(scaler.transform(test_x))[
        :,
        list(model.classes_).index(1),
    ]
    predictions = []
    margins = []
    offset = 0
    for size in test_sizes:
        scores = probabilities[offset : offset + size]
        offset += size
        ordered = np.sort(scores)
        predictions.append(int(np.argmax(scores)))
        margins.append(
            float(ordered[-1] - ordered[-2])
            if len(ordered) > 1
            else 1.0
        )
    return predictions, margins


def _bootstrap_lower(values: list[float]) -> float:
    if not values:
        return 0.0
    rng = np.random.default_rng(20261025)
    samples = rng.choice(
        np.asarray(values, dtype=float),
        size=(5_000, len(values)),
        replace=True,
    ).mean(axis=1)
    return float(np.quantile(samples, 0.025))


def _metrics(groups: list[Group], predictions: list[int]) -> dict[str, Any]:
    model_hits = np.asarray(
        [
            prediction in group.positive
            for prediction, group in zip(predictions, groups)
        ],
        dtype=float,
    )
    baseline_hits = np.asarray(
        [group.baseline in group.positive for group in groups],
        dtype=float,
    )
    by_game: dict[str, list[int]] = defaultdict(list)
    for index, group in enumerate(groups):
        by_game[group.game].append(index)
    per_game = {}
    deltas = []
    for game, indexes in sorted(by_game.items()):
        model = float(model_hits[indexes].mean())
        baseline = float(baseline_hits[indexes].mean())
        per_game[game] = {
            "samples": len(indexes),
            "model_top1": model,
            "baseline_top1": baseline,
            "delta": model - baseline,
        }
        deltas.append(model - baseline)
    wins = sum(value > 1e-12 for value in deltas)
    losses = sum(value < -1e-12 for value in deltas)
    return {
        "groups": len(groups),
        "model_top1": float(model_hits.mean()),
        "baseline_top1": float(baseline_hits.mean()),
        "delta": float(model_hits.mean() - baseline_hits.mean()),
        "mean_game_delta": float(statistics.mean(deltas)),
        "game_bootstrap_lower": _bootstrap_lower(deltas),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
    }


def train(
    dataset: Path,
    *,
    output: Path,
    audit_path: Path,
) -> dict[str, Any]:
    groups, audit = load_groups(dataset)
    games = np.asarray([group.game for group in groups])
    splitter = GroupKFold(n_splits=5)
    cv_groups = []
    cv_predictions = []
    for train_indexes, test_indexes in splitter.split(groups, groups=games):
        train_groups = [groups[index] for index in train_indexes]
        test_groups = [groups[index] for index in test_indexes]
        predictions, _ = _fit_predict(train_groups, test_groups)
        cv_groups.extend(test_groups)
        cv_predictions.extend(predictions)
    cv = _metrics(cv_groups, cv_predictions)

    fixed_train = [group for group in groups if group.split == "train"]
    fixed_test = [group for group in groups if group.split == "validation"]
    fixed_predictions, _ = _fit_predict(fixed_train, fixed_test)
    fixed = _metrics(fixed_test, fixed_predictions)

    all_x, all_y, all_sizes = _matrix(groups)
    weights = np.concatenate(
        [np.full(size, 1.0 / size) for size in all_sizes]
    )
    scaler = StandardScaler()
    normalized = scaler.fit_transform(all_x)
    model = LogisticRegression(
        C=0.2,
        max_iter=2_000,
        class_weight="balanced",
    )
    model.fit(normalized, all_y, sample_weight=weights)
    if list(model.classes_) != [0, 1]:
        raise RuntimeError(f"unexpected classes: {model.classes_}")
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(dataset / "manifest.json"),
        "audit": audit,
        "target": (
            "component-center click reaches the next verified successful-route "
            "frame"
        ),
        "grouped_cv": cv,
        "fixed_split": fixed,
        "claim_boundary": (
            "Successful-route component-center preflight only; no arbitrary "
            "background click and no complete-game score improvement."
        ),
    }
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    payload = {
        "schema_version": 1,
        "created_at": report["created_at"],
        "model": "logistic_click_route_equivalence",
        "dataset": str(dataset),
        "dataset_manifest_sha256": report["dataset_manifest_sha256"],
        "training_groups": len(groups),
        "training_candidates": len(all_x),
        "feature_names": list(FEATURE_NAMES),
        "mean": scaler.mean_.astype(float).tolist(),
        "std": scaler.scale_.astype(float).tolist(),
        "coefficient": model.coef_[0].astype(float).tolist(),
        "intercept": float(model.intercept_[0]),
        "audit_report": str(audit_path.resolve()),
        "audit_report_sha256": _sha256(audit_path),
        "training_policy": (
            "Official-public CC-BY-4.0 successful routes; no parametric or "
            "Skyfall records."
        ),
        "claim_boundary": (
            "Goal-aware component-click prior only; background-click "
            "candidates are not covered."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    exported = RouteClickModel.load(output)
    expected = model.predict_proba(normalized)[:, 1]
    actual = exported.predict(all_x)
    parity = float(np.max(np.abs(expected - actual)))
    if parity > 1e-9:
        raise RuntimeError(f"export parity failure: {parity}")
    return {
        "output": str(output),
        "output_sha256": _sha256(output),
        "file_bytes": output.stat().st_size,
        "audit": audit,
        "grouped_cv": cv,
        "fixed_split": fixed,
        "parity_max_abs_error": parity,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()
    print(
        json.dumps(
            train(
                args.dataset.resolve(),
                output=args.output.resolve(),
                audit_path=args.audit.resolve(),
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
