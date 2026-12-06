"""Pure-NumPy inference for a selective ARC3 control-effect tree prior."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_counterfactual_effect import FEATURE_NAMES, extract_features


class CounterfactualEffectTreeModel:
    def __init__(self, payload: dict[str, Any]) -> None:
        if tuple(payload["feature_names"]) != FEATURE_NAMES:
            raise ValueError("counterfactual tree feature schema changed")
        self.payload = payload
        self.trees = payload["trees"]

    @classmethod
    def load(cls, path: Path) -> "CounterfactualEffectTreeModel":
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def predict(self, values: np.ndarray) -> np.ndarray:
        rows = np.asarray(values, dtype=float)
        result = np.zeros(len(rows), dtype=float)
        if not len(rows):
            return result
        for tree in self.trees:
            left = tree["children_left"]
            right = tree["children_right"]
            feature = tree["feature"]
            threshold = tree["threshold"]
            positive = tree["positive"]
            for row_index, row in enumerate(rows):
                node = 0
                while feature[node] != -2:
                    if row[feature[node]] <= threshold[node]:
                        node = left[node]
                    else:
                        node = right[node]
                result[row_index] += positive[node]
        return result / max(1, len(self.trees))


def control_effect_probabilities(
    model: CounterfactualEffectTreeModel,
    board: np.ndarray,
    action_ids: list[int],
    recent_action_ids: list[int],
) -> dict[int, float]:
    if not action_ids:
        return {}
    features = np.asarray(
        [
            extract_features(board, action_id, recent_action_ids)
            for action_id in action_ids
        ],
        dtype=float,
    )
    probabilities = model.predict(features)
    return {
        int(action_id): float(probability)
        for action_id, probability in zip(action_ids, probabilities)
    }
