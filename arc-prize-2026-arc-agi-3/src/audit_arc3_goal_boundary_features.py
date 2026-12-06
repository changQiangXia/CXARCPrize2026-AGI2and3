"""Audit whether static observable frame features identify goal boundaries."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.audit_arc3_optimal_route_rankings import (
    ACTION_NAMES,
    DEFAULT_DATASET,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_GOAL_BOUNDARY_FEATURES.json"
SEED = 20261025


def _components(mask: np.ndarray) -> list[int]:
    height, width = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    sizes = []
    for row in range(height):
        for col in range(width):
            if not mask[row, col] or seen[row, col]:
                continue
            queue = deque([(row, col)])
            seen[row, col] = True
            size = 0
            while queue:
                current_row, current_col = queue.popleft()
                size += 1
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr = current_row + dr
                    nc = current_col + dc
                    if (
                        0 <= nr < height
                        and 0 <= nc < width
                        and mask[nr, nc]
                        and not seen[nr, nc]
                    ):
                        seen[nr, nc] = True
                        queue.append((nr, nc))
            sizes.append(size)
    return sizes


def frame_features(grid: Sequence[Sequence[int]]) -> list[float]:
    array = np.asarray(grid, dtype=np.int16)
    height, width = array.shape
    total = max(1, height * width)
    counts = np.bincount(array.reshape(-1), minlength=16)[:16]
    histogram = counts / total
    probabilities = histogram[histogram > 0]
    entropy = -float(
        np.sum(probabilities * np.log2(probabilities))
    ) / 4.0
    border = np.concatenate(
        [
            array[0, :],
            array[-1, :],
            array[:, 0],
            array[:, -1],
        ]
    )
    background = int(Counter(border.tolist()).most_common(1)[0][0])
    active = array != background
    coordinates = np.argwhere(active)
    if coordinates.size:
        top, left = coordinates.min(axis=0)
        bottom, right = coordinates.max(axis=0)
    else:
        top = left = 0
        bottom = height - 1
        right = width - 1
    bbox_height = (bottom - top + 1) / max(1, height)
    bbox_width = (right - left + 1) / max(1, width)
    bbox_area = bbox_height * bbox_width
    active_fraction = float(active.mean())
    border_active = float(
        (
            active[0, :].mean()
            + active[-1, :].mean()
            + active[:, 0].mean()
            + active[:, -1].mean()
        )
        / 4.0
    )
    interior = active[2:-2, 2:-2]
    interior_active = (
        float(interior.mean()) if interior.size else 0.0
    )
    sizes = _components(active)
    largest_share = max(sizes, default=0) / max(1, int(active.sum()))
    component_count = math.log1p(len(sizes)) / 6.0
    mean_component = (
        statistics.mean(sizes) / total if sizes else 0.0
    )
    horizontal_match = float(np.mean(array == np.fliplr(array)))
    vertical_match = float(np.mean(array == np.flipud(array)))
    border_values, border_counts = np.unique(
        border,
        return_counts=True,
    )
    border_entropy = -float(
        np.sum(
            (border_counts / max(1, border_counts.sum()))
            * np.log2(border_counts / max(1, border_counts.sum()))
        )
    ) / 4.0
    return [
        *histogram.tolist(),
        float(len(probabilities)) / 16.0,
        entropy,
        float(histogram.max()),
        top / max(1, height),
        left / max(1, width),
        bottom / max(1, height),
        right / max(1, width),
        bbox_height,
        bbox_width,
        bbox_area,
        active_fraction,
        border_active,
        interior_active,
        component_count,
        largest_share,
        mean_component,
        horizontal_match,
        vertical_match,
        border_entropy,
    ]


def auc_score(labels: Sequence[int], scores: Sequence[float]) -> float:
    positives = [i for i, label in enumerate(labels) if label]
    negatives = [i for i, label in enumerate(labels) if not label]
    if not positives or not negatives:
        return 0.0
    wins = 0.0
    for pos in positives:
        for neg in negatives:
            if scores[pos] > scores[neg]:
                wins += 1.0
            elif scores[pos] == scores[neg]:
                wins += 0.5
    return wins / (len(positives) * len(negatives))


def fit_logistic(
    features: np.ndarray,
    labels: np.ndarray,
    *,
    iterations: int = 450,
    learning_rate: float = 0.12,
    l2: float = 0.02,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    mean = features.mean(axis=0)
    scale = features.std(axis=0)
    scale[scale < 1e-8] = 1.0
    normalized = (features - mean) / scale
    weights = np.zeros(normalized.shape[1], dtype=float)
    bias = 0.0
    positive = max(1, int(labels.sum()))
    negative = max(1, len(labels) - positive)
    positive_weight = len(labels) / (2.0 * positive)
    negative_weight = len(labels) / (2.0 * negative)
    sample_weight = np.where(
        labels > 0,
        positive_weight,
        negative_weight,
    )
    for _ in range(iterations):
        logits = normalized @ weights + bias
        probabilities = 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))
        errors = (probabilities - labels) * sample_weight
        gradient = normalized.T @ errors / len(labels) + l2 * weights
        bias_gradient = float(errors.mean())
        weights -= learning_rate * gradient
        bias -= learning_rate * bias_gradient
    return weights, mean, scale, bias


def predict_logistic(
    features: np.ndarray,
    weights: np.ndarray,
    mean: np.ndarray,
    scale: np.ndarray,
    bias: float,
) -> np.ndarray:
    normalized = (features - mean) / scale
    logits = normalized @ weights + bias
    return 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))


def _render(game: Any) -> list[list[int]]:
    return np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    ).tolist()


def _action_input(action: dict[str, Any]):
    from arcengine import ActionInput, GameAction

    action_id = int(action["action_id"])
    return ActionInput(
        id=GameAction.from_id(action_id),
        data=dict(action.get("data") or {}),
    )


def collect_rows(dataset: Path = DEFAULT_DATASET) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    errors = []
    for path in sorted((dataset / "routes").glob("*_route.json")):
        route = json.loads(path.read_text(encoding="utf-8"))
        game = _instantiate(route, dataset)
        for level_index, actions in enumerate(
            route.get("actions_by_level") or []
        ):
            for step, action in enumerate(actions, start=1):
                before = _render(game)
                level_before = int(game._score) + 1
                try:
                    _perform_action_with_timeout(
                        game,
                        _action_input(action),
                        2.0,
                    )
                    level_after = int(game._score) + 1
                except Exception as exc:
                    errors.append(
                        {
                            "game": route["game_name"],
                            "level": level_index + 1,
                            "step": step,
                            "error": repr(exc),
                        }
                    )
                    break
                rows.append(
                    {
                        "game": route["game_name"],
                        "level": level_index + 1,
                        "step": step,
                        "label": int(level_after > level_before),
                        "goal_step": len(actions),
                        "features": frame_features(before),
                    }
                )
    return rows, errors


def _fit_fold(
    train_rows: Sequence[dict[str, Any]],
    test_rows: Sequence[dict[str, Any]],
    *,
    action_count_only: bool = False,
):
    if action_count_only:
        train_x = np.asarray(
            [[math.log1p(row["step"])] for row in train_rows],
            dtype=float,
        )
        test_x = np.asarray(
            [[math.log1p(row["step"])] for row in test_rows],
            dtype=float,
        )
    else:
        train_x = np.asarray(
            [row["features"] for row in train_rows],
            dtype=float,
        )
        test_x = np.asarray(
            [row["features"] for row in test_rows],
            dtype=float,
        )
    train_y = np.asarray(
        [row["label"] for row in train_rows],
        dtype=float,
    )
    weights, mean, scale, bias = fit_logistic(train_x, train_y)
    return predict_logistic(test_x, weights, mean, scale, bias)


def _rank_summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["game"], row["level"])].append(row)
    top1 = 0
    top3 = 0
    total = 0
    for items in groups.values():
        positives = [row for row in items if row["label"]]
        if len(positives) != 1:
            continue
        total += 1
        positive_score = positives[0]["prediction"]
        rank = 1 + sum(
            row["prediction"] > positive_score
            for row in items
            if not row["label"]
        )
        top1 += rank == 1
        top3 += rank <= 3
    return {
        "levels": total,
        "boundary_top1_rate": top1 / total if total else 0.0,
        "boundary_top3_rate": top3 / total if total else 0.0,
    }


def evaluate(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    games = sorted({row["game"] for row in rows})
    predictions = {"static": [], "action_count": []}
    for game in games:
        train = [row for row in rows if row["game"] != game]
        test = [row for row in rows if row["game"] == game]
        for key, flag in (
            ("static", False),
            ("action_count", True),
        ):
            values = _fit_fold(
                train,
                test,
                action_count_only=flag,
            )
            predictions[key].extend(
                {
                    **row,
                    "prediction": float(value),
                }
                for row, value in zip(test, values)
            )
    labels = [row["label"] for row in rows]
    static_rows = sorted(
        predictions["static"],
        key=lambda row: (row["game"], row["level"], row["step"]),
    )
    action_rows = sorted(
        predictions["action_count"],
        key=lambda row: (row["game"], row["level"], row["step"]),
    )
    per_game_auc = {}
    for game in games:
        items = [row for row in static_rows if row["game"] == game]
        per_game_auc[game] = auc_score(
            [row["label"] for row in items],
            [row["prediction"] for row in items],
        )
    auc_values = list(per_game_auc.values())
    return {
        "static_visual_auc": auc_score(
            [row["label"] for row in static_rows],
            [row["prediction"] for row in static_rows],
        ),
        "action_count_auc": auc_score(
            [row["label"] for row in action_rows],
            [row["prediction"] for row in action_rows],
        ),
        "per_game_static_auc": per_game_auc,
        "mean_per_game_static_auc": (
            statistics.mean(auc_values) if auc_values else 0.0
        ),
        "median_per_game_static_auc": (
            statistics.median(auc_values) if auc_values else 0.0
        ),
        "per_game_static_auc_wins_ties_losses": [
            sum(value > 0.5 for value in auc_values),
            sum(value == 0.5 for value in auc_values),
            sum(value < 0.5 for value in auc_values),
        ],
        "static_boundary_rank": _rank_summary(static_rows),
        "action_count_boundary_rank": _rank_summary(action_rows),
        "positive_rate": statistics.mean(labels),
    }


def build_report(dataset: Path = DEFAULT_DATASET) -> dict[str, Any]:
    rows, errors = collect_rows(dataset)
    metrics = evaluate(rows)
    decision = "reject_static_goal_classifier"
    if (
        metrics["static_visual_auc"] >= 0.70
        and metrics["static_boundary_rank"]["boundary_top1_rate"] >= 0.20
    ):
        decision = "static_signal_promising"
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "frames": len(rows),
        "games": len({row["game"] for row in rows}),
        "metrics": metrics,
        "decision": decision,
        "sanity_note": (
            "A monotonic action-count model ranks the final step first within "
            "a known route by construction. That rank is circular and is not "
            "treated as goal-prediction evidence."
        ),
        "replay_errors": errors,
        "claim_boundary": (
            "Game-disjoint leave-one-game-out static-frame audit. It is not a "
            "complete goal predicate, action policy, completed-level result, "
            "or hidden RHAE estimate."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
