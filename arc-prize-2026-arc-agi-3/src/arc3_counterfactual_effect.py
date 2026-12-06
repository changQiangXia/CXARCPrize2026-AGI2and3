"""Pure-NumPy inference for the ARC3 counterfactual effect model."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import numpy as np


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


class CounterfactualEffectModel:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.feature_names = tuple(payload["feature_names"])
        if self.feature_names != FEATURE_NAMES:
            raise ValueError("counterfactual model feature schema changed")
        self.mean = np.asarray(payload["mean"], dtype=float)
        self.std = np.asarray(payload["std"], dtype=float)
        self.coefficient = np.asarray(payload["coefficient"], dtype=float)
        self.intercept = float(payload["intercept"])

    @classmethod
    def load(cls, path: Path) -> "CounterfactualEffectModel":
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def predict(self, feature_rows: np.ndarray) -> np.ndarray:
        values = np.asarray(feature_rows, dtype=float)
        normalized = (values - self.mean) / self.std
        logits = normalized @ self.coefficient + self.intercept
        logits = np.clip(logits, -30.0, 30.0)
        return 1.0 / (1.0 + np.exp(-logits))


def extract_features(
    board: np.ndarray,
    action_id: int,
    recent_action_ids: Iterable[int],
) -> list[float]:
    values = np.asarray(board, dtype=np.int16)
    if values.ndim != 2 or not values.size:
        return [0.0] * len(FEATURE_NAMES)
    colors, counts = np.unique(values, return_counts=True)
    background = int(colors[int(np.argmax(counts))])
    foreground = values != background
    height, width = values.shape
    interior_board = (
        values[2:-2, 2:-2]
        if height > 4 and width > 4
        else values
    )
    interior = interior_board != background
    rows, cols = np.nonzero(interior)
    history = [
        int(value)
        for value in recent_action_ids
        if 1 <= int(value) <= 5
    ]
    spread = (
        float(np.std(rows) + np.std(cols))
        if len(rows)
        else 0.0
    )
    same = history.count(int(action_id))
    last = history[-1] if history else None
    inverse = (
        last is not None
        and {last, int(action_id)} in ({1, 2}, {3, 4})
    )
    return [
        *[float(action_id == value) for value in range(1, 6)],
        len(history) / 16.0,
        same / max(1, len(history)),
        len(set(history)) / 5.0,
        float(last == action_id),
        float(inverse),
        float(interior.mean()) if interior.size else 0.0,
        float(len(colors)) / 16.0,
        len(
            {
                int(value)
                for value in interior_board.flat
                if int(value) != background
            }
        )
        / 16.0,
        spread / 64.0,
    ]


def rank_control_actions(
    model: CounterfactualEffectModel,
    board: np.ndarray,
    action_ids: Iterable[int],
    recent_action_ids: Iterable[int],
) -> list[dict[str, Any]]:
    actions = sorted({int(value) for value in action_ids if 1 <= int(value) <= 5})
    history = [int(value) for value in recent_action_ids]
    if not actions:
        return []
    features = np.asarray(
        [
            extract_features(board, action_id, history)
            for action_id in actions
        ],
        dtype=float,
    )
    probabilities = model.predict(features)
    return sorted(
        [
            {
                "action_id": action_id,
                "effective_probability": float(probability),
                "recent_count": history.count(action_id),
            }
            for action_id, probability in zip(actions, probabilities)
        ],
        key=lambda item: (
            -item["effective_probability"],
            item["recent_count"],
            item["action_id"],
        ),
    )
