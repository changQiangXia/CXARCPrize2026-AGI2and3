"""Pure-NumPy inference for the compact ARC3 click-effect scorer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from src.build_arc3_public_click_counterfactual import (
    _candidate_features,
    _click_candidates,
    _components,
)

FEATURE_NAMES = (
    "component_found",
    "component_area_fraction",
    "component_height",
    "component_width",
    "component_aspect",
    "relative_row",
    "relative_col",
    "distance_center",
    "same_color_component_count",
    "same_area_component_count",
    "component_count",
    "nearest_component_distance",
    "aligned_component_count",
    "recent_click_count",
)


class ClickEffectModel:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        if tuple(payload["feature_names"]) != FEATURE_NAMES:
            raise ValueError("click model feature schema changed")
        self.trees = payload["trees"]

    @classmethod
    def load(cls, path: Path) -> "ClickEffectModel":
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


def click_feature_row(
    board: np.ndarray,
    row: int,
    col: int,
    *,
    components: list[dict[str, Any]] | None = None,
    recent_actions: Iterable[str] = (),
) -> list[float]:
    values = np.asarray(board, dtype=np.int16)
    component_list = components if components is not None else _components(values)
    raw = _candidate_features(
        values,
        int(row),
        int(col),
        component_list,
        [str(value) for value in recent_actions],
    )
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


def rank_clicks(
    model: ClickEffectModel,
    board: np.ndarray,
    *,
    recent_actions: Iterable[str] = (),
    limit: int = 10,
) -> list[dict[str, Any]]:
    values = np.asarray(board, dtype=np.int16)
    components = _components(values)
    candidates = _click_candidates(
        values,
        actual_next=None,
        limit=max(2, int(limit)),
    )
    history = [str(value) for value in recent_actions]
    rows = [
        click_feature_row(
            values,
            candidate["row"],
            candidate["col"],
            components=components,
            recent_actions=history,
        )
        for candidate in candidates
    ]
    probabilities = model.predict(np.asarray(rows, dtype=float))
    result = [
        {
            **candidate,
            "effective_probability": float(probability),
        }
        for candidate, probability in zip(candidates, probabilities)
    ]
    return sorted(
        result,
        key=lambda item: (
            -item["effective_probability"],
            item["row"],
            item["col"],
        ),
    )
