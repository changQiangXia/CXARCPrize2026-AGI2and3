"""Pure-NumPy route-equivalence scorer for ARC3 component clicks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from src.arc3_click_effect import (
    FEATURE_NAMES,
    click_feature_row,
)
from src.build_arc3_public_click_counterfactual import _components


class RouteClickModel:
    def __init__(self, payload: dict[str, Any]) -> None:
        if tuple(payload["feature_names"]) != FEATURE_NAMES:
            raise ValueError("route click feature schema changed")
        self.payload = payload
        self.mean = np.asarray(payload["mean"], dtype=float)
        self.std = np.asarray(payload["std"], dtype=float)
        self.coefficient = np.asarray(payload["coefficient"], dtype=float)
        self.intercept = float(payload["intercept"])

    @classmethod
    def load(cls, path: Path) -> "RouteClickModel":
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def predict(self, values: np.ndarray) -> np.ndarray:
        rows = np.asarray(values, dtype=float)
        normalized = (rows - self.mean) / self.std
        logits = normalized @ self.coefficient + self.intercept
        return 1.0 / (1.0 + np.exp(-np.clip(logits, -30.0, 30.0)))


def rank_route_clicks(
    model: RouteClickModel,
    board: np.ndarray,
    *,
    recent_actions: Iterable[str] = (),
    limit: int = 32,
) -> list[dict[str, Any]]:
    values = np.asarray(board, dtype=np.int16)
    components = _components(values)
    history = [str(value) for value in recent_actions]
    candidates = []
    seen = set()
    for component in components:
        if component["border_touch"]:
            continue
        row, col = component["center"]
        if (row, col) in seen:
            continue
        seen.add((row, col))
        candidates.append(
            {
                "row": int(row),
                "col": int(col),
                "candidate_source": "component_center",
            }
        )
        if len(candidates) >= max(2, int(limit)):
            break
    if not candidates:
        return []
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
    return sorted(
        [
            {
                **candidate,
                "route_equivalence_probability": float(probability),
            }
            for candidate, probability in zip(candidates, probabilities)
        ],
        key=lambda item: (
            -item["route_equivalence_probability"],
            item["row"],
            item["col"],
        ),
    )
