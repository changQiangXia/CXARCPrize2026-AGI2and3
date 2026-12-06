"""Game-disjoint preflight for a small ARC3 completion-hazard model."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import effect_class, grid_digest


DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"


@dataclass(frozen=True)
class Sample:
    game: str
    level: int
    action_index: int
    features: tuple[float, ...]
    label: int


FEATURE_NAMES = (
    "level",
    "level_actions_20",
    "recent8_effective",
    "recent8_noop_hud",
    "recent8_unique_state",
    "recent16_effective",
    "recent32_effective",
    "same_action_streak_10",
    "recent16_control_fraction",
    "recent16_click_fraction",
    "recent16_action_diversity",
)


def _grid(event: dict[str, Any]) -> list[list[int]]:
    value = event.get("board") or []
    if not isinstance(value, list):
        return []
    return [
        [int(cell) if isinstance(cell, (int, float)) else 0 for cell in row]
        for row in value
        if isinstance(row, list)
    ]


def _action(event: dict[str, Any]) -> str:
    return str(
        event.get("action_display")
        or event.get("action_name")
        or ""
    ).strip().upper()


def _events(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _segments(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    actions = [
        event
        for event in events
        if str(event.get("type") or "").lower() == "action"
        and _action(event)
    ]
    segments: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    previous_event: dict[str, Any] | None = None
    for event in actions:
        before = _grid(previous_event) if previous_event is not None else []
        after = _grid(event)
        before_level = int(
            (previous_event or {}).get("level")
            or event.get("level")
            or 1
        )
        after_level = int(event.get("level") or before_level)
        if current is None or current["level"] != before_level:
            current = {
                "level": before_level,
                "transitions": [],
                "completed": False,
            }
            segments.append(current)
        effect = effect_class(
            before,
            after,
            level_before=before_level,
            level_after=after_level,
            result={
                "board_changed": event.get("board_changed"),
                "gameplay_changed": event.get("gameplay_changed"),
                "level_completed": event.get("level_completed"),
            },
        )
        current["transitions"].append(
            {
                "action": _action(event),
                "effect": effect["effect"],
                "gameplay_changed": effect["gameplay_changed"],
                "state_hash": grid_digest(after),
                "level_completed": bool(event.get("level_completed")),
            }
        )
        if event.get("level_completed"):
            current["completed"] = True
            current = None
        previous_event = event
    return [segment for segment in segments if segment["transitions"]]


def _same_streak(transitions: list[dict[str, Any]]) -> int:
    if not transitions:
        return 0
    action = transitions[-1]["action"]
    streak = 0
    for item in reversed(transitions):
        if item["action"] != action:
            break
        streak += 1
    return streak


def _sample_features(
    level: int,
    transitions: list[dict[str, Any]],
) -> tuple[float, ...]:
    recent8 = transitions[-8:]
    recent16 = transitions[-16:]
    recent32 = transitions[-32:]

    def effective(items: list[dict[str, Any]]) -> float:
        return sum(bool(item["gameplay_changed"]) for item in items) / max(
            1, len(items)
        )

    noop_hud = sum(
        item["effect"] in {"noop", "hud_only"} for item in recent8
    ) / max(1, len(recent8))
    unique8 = len({item["state_hash"] for item in recent8}) / max(
        1, len(recent8)
    )
    control = sum(
        item["action"].startswith(
            ("UP", "DOWN", "LEFT", "RIGHT", "SPACE", "INTERACT")
        )
        for item in recent16
    ) / max(1, len(recent16))
    click = sum(
        item["action"].startswith(("MOUSE", "CLICK"))
        for item in recent16
    ) / max(1, len(recent16))
    diversity = len({item["action"] for item in recent16}) / max(
        1, len(recent16)
    )
    return (
        float(level),
        len(transitions) / 20.0,
        effective(recent8),
        noop_hud,
        unique8,
        effective(recent16),
        effective(recent32),
        _same_streak(recent16) / 10.0,
        control,
        click,
        diversity,
    )


def build_samples(events_dir: Path, *, horizon: int = 60) -> list[Sample]:
    samples: list[Sample] = []
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        game = path.name.split("-", 1)[0]
        for segment in _segments(_events(path)):
            transitions = segment["transitions"]
            completion_index = (
                len(transitions)
                if segment["completed"]
                else None
            )
            for index in range(10, len(transitions) + 1, 10):
                label = int(
                    completion_index is not None
                    and 0 <= completion_index - index <= horizon
                )
                samples.append(
                    Sample(
                        game=game,
                        level=int(segment["level"]),
                        action_index=index,
                        features=_sample_features(
                            int(segment["level"]),
                            transitions[:index],
                        ),
                        label=label,
                    )
                )
    return samples


def _auc(labels: np.ndarray, scores: np.ndarray) -> float:
    positives = scores[labels == 1]
    negatives = scores[labels == 0]
    if not len(positives) or not len(negatives):
        return 0.5
    comparisons = (
        (positives[:, None] > negatives[None, :]).astype(float)
        + 0.5 * (positives[:, None] == negatives[None, :])
    )
    return float(comparisons.mean())


def _sigmoid(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-value))


def _fit_logistic(
    features: np.ndarray,
    labels: np.ndarray,
    *,
    epochs: int = 700,
    learning_rate: float = 0.08,
    l2: float = 0.02,
) -> tuple[np.ndarray, float]:
    mean = features.mean(axis=0)
    std = features.std(axis=0)
    std[std < 1e-8] = 1.0
    normalized = (features - mean) / std
    design = np.concatenate(
        [np.ones((len(normalized), 1)), normalized],
        axis=1,
    )
    weights = np.zeros(design.shape[1], dtype=float)
    positives = max(1, int(labels.sum()))
    negatives = max(1, len(labels) - positives)
    sample_weights = np.where(
        labels > 0,
        len(labels) / (2.0 * positives),
        len(labels) / (2.0 * negatives),
    )
    for _ in range(epochs):
        probabilities = _sigmoid(design @ weights)
        gradient = (
            design.T @ ((probabilities - labels) * sample_weights)
            / len(labels)
        )
        gradient[1:] += l2 * weights[1:]
        weights -= learning_rate * gradient
    return weights, mean


def _predict(
    features: np.ndarray,
    weights: np.ndarray,
    mean: np.ndarray,
    std: np.ndarray,
) -> np.ndarray:
    normalized = (features - mean) / std
    design = np.concatenate(
        [np.ones((len(normalized), 1)), normalized],
        axis=1,
    )
    return _sigmoid(design @ weights)


def evaluate(samples: list[Sample]) -> dict[str, Any]:
    if not samples:
        raise SystemExit("no hazard samples were produced")
    games = sorted({sample.game for sample in samples})
    x = np.asarray([sample.features for sample in samples], dtype=float)
    y = np.asarray([sample.label for sample in samples], dtype=int)
    group = np.asarray([sample.game for sample in samples])
    predictions = np.full(len(samples), np.nan)
    fold_rows = []
    for held_out in games:
        train = group != held_out
        test = group == held_out
        if train.sum() < 20 or not test.any():
            continue
        weights, mean = _fit_logistic(x[train], y[train])
        std = x[train].std(axis=0)
        std[std < 1e-8] = 1.0
        predictions[test] = _predict(x[test], weights, mean, std)
        fold_rows.append(
            {
                "game": held_out,
                "train": int(train.sum()),
                "test": int(test.sum()),
                "test_positives": int(y[test].sum()),
                "auc": _auc(y[test], predictions[test]),
            }
        )
    valid = np.isfinite(predictions)
    baseline = x[valid, :2].copy()
    baseline_predictions = np.zeros(int(valid.sum()))
    baseline_group = group[valid]
    baseline_y = y[valid]
    baseline_x = baseline
    cursor = 0
    for held_out in games:
        test = baseline_group == held_out
        train = ~test
        if train.sum() < 20 or not test.any():
            continue
        model_x = baseline_x[train]
        weights, mean = _fit_logistic(model_x, baseline_y[train])
        std = model_x.std(axis=0)
        std[std < 1e-8] = 1.0
        fold_prediction = _predict(
            baseline_x[test],
            weights,
            mean,
            std,
        )
        baseline_predictions[cursor : cursor + int(test.sum())] = (
            fold_prediction
        )
        cursor += int(test.sum())
    use_baseline = cursor == int(valid.sum())
    final_weights, final_mean = _fit_logistic(x, y)
    final_std = x.std(axis=0)
    final_std[final_std < 1e-8] = 1.0
    holdout_auc = _auc(y[valid], predictions[valid])
    baseline_auc = (
        _auc(baseline_y, baseline_predictions)
        if use_baseline
        else None
    )
    return {
        "samples": len(samples),
        "games": len(games),
        "positives": int(y.sum()),
        "positive_rate": float(y.mean()),
        "holdout_auc": holdout_auc,
        "baseline_auc": baseline_auc,
        "folds": fold_rows,
        "final_weights": {
            name: float(value)
            for name, value in zip(
                ("intercept", *FEATURE_NAMES),
                final_weights,
            )
        },
        "feature_mean": dict(zip(FEATURE_NAMES, final_mean.tolist())),
        "feature_std": dict(zip(FEATURE_NAMES, final_std.tolist())),
        "decision": (
            "candidate_signal"
            if holdout_auc >= 0.65
            and baseline_auc is not None
            and holdout_auc > baseline_auc + 0.01
            else "reject_no_increment_over_level_action_baseline"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--horizon", type=int, default=60)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_HAZARD_MODEL_AUDIT.json",
    )
    args = parser.parse_args()
    samples = build_samples(args.events, horizon=args.horizon)
    report = evaluate(samples)
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "task": "predict level completion within horizon",
        "horizon_actions": max(1, int(args.horizon)),
        "source": str(args.events.resolve()),
        "source_hashes": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(args.events.glob("*_p0_events.jsonl"))
        },
        "feature_names": FEATURE_NAMES,
        "report": report,
        "claim_boundary": (
            "Game-disjoint public pass-0 preflight only. The model is not "
            "integrated into the scored candidate and cannot stop or reset a "
            "level from this evidence."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report | {"folds": len(report["folds"])}, indent=2))


if __name__ == "__main__":
    main()
