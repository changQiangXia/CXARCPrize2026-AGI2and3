"""Leave-one-game-out evaluation of a generic ARC3 click ranker.

The model is a small softmax listwise ranker over visible component features.
It is intentionally evaluated at game granularity to reject coordinate or
within-game memorization.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.arc3_state_evidence import (
    _background_color,
    _click_targets,
    _component_at_grid_point,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _instantiate,
)


FEATURE_NAMES = (
    "same_color_previous",
    "same_shape_previous",
    "same_color_shape_previous",
    "same_bbox_previous",
    "distance_to_previous_component",
    "distance_to_previous_click",
    "log_component_area",
    "relative_component_area",
    "largest_component_of_color",
    "color_frequency",
    "shape_frequency",
    "center_row",
    "center_col",
    "distance_to_layout_edge",
    "touches_border",
    "recently_clicked",
    "height",
    "width",
    "largest_component_overall",
)
ITERATIONS = 500
LEARNING_RATE = 0.25
L2 = 1e-3
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025
STATE_EVIDENCE = Path(__file__).with_name("arc3_state_evidence.py")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _features(
    grid: np.ndarray,
    targets: Sequence[dict[str, Any]],
    previous: dict[str, Any] | None,
    previous_click: tuple[int, int] | None,
    recent_clicks: Sequence[tuple[int, int]],
) -> np.ndarray:
    counts = Counter(target["color"] for target in targets)
    shape_counts = Counter(target["shape_hash"] for target in targets)
    max_area = max((target["pixels"] for target in targets), default=1)
    largest_by_color = {}
    for target in sorted(
        targets,
        key=lambda item: (-item["pixels"], item["color"], item["bbox"]),
    ):
        largest_by_color.setdefault(target["color"], target)
    previous_center = previous["center"] if previous else None
    previous_signature = (
        (previous["color"], previous["shape_hash"]) if previous else None
    )
    height, width = grid.shape
    rows = []
    for target in targets:
        row0, col0, row1, col1 = target["bbox"]
        center_row, center_col = target["center"]
        previous_distance = (
            abs(center_row - previous_center[0])
            + abs(center_col - previous_center[1])
            if previous_center
            else 99
        )
        click_distance = (
            abs(center_row - previous_click[0])
            + abs(center_col - previous_click[1])
            if previous_click
            else 99
        )
        rows.append(
            [
                float(
                    previous is not None
                    and target["color"] == previous["color"]
                ),
                float(
                    previous is not None
                    and target["shape_hash"] == previous["shape_hash"]
                ),
                float(
                    previous is not None
                    and (target["color"], target["shape_hash"])
                    == previous_signature
                ),
                float(
                    previous is not None
                    and target["bbox"] == previous["bbox"]
                ),
                min(previous_distance, 99) / 64,
                min(click_distance, 99) / 64,
                math.log1p(target["pixels"]) / 6,
                target["pixels"] / max(1, max_area),
                float(
                    target["bbox"]
                    == largest_by_color[target["color"]]["bbox"]
                ),
                counts[target["color"]] / max(1, len(targets)),
                shape_counts[target["shape_hash"]] / max(1, len(targets)),
                center_row / height,
                center_col / width,
                min(
                    row0 + 1,
                    col0 + 1,
                    height - row1,
                    width - col1,
                )
                / 32,
                float(
                    row0 == 0
                    or col0 == 0
                    or row1 == height - 1
                    or col1 == width - 1
                ),
                float(
                    any(
                        abs(center_row - click_row)
                        + abs(center_col - click_col)
                        <= 2
                        for click_row, click_col in recent_clicks[-4:]
                    )
                ),
                (row1 - row0 + 1) / 64,
                (col1 - col0 + 1) / 64,
                float(target["pixels"] == max_area),
            ]
        )
    return np.asarray(rows, dtype=float)


def _collect_groups(dataset: Path) -> list[dict[str, Any]]:
    from arcengine import ActionInput, GameAction

    routes = json.loads(
        (dataset / "all_25_optimal_routes.json").read_text(encoding="utf-8")
    )
    groups = []
    for game, route in sorted(routes.items()):
        instance = _instantiate(route, dataset)
        previous_target = None
        click_history = []
        for action_index, action in enumerate(route["flat_actions"]):
            frame = np.asarray(
                instance.camera.render(
                    instance.current_level.get_sprites()
                ),
                dtype=np.int16,
            )
            if int(action["action_id"]) == 6:
                row = int(action["data"]["y"])
                col = int(action["data"]["x"])
                true_target = _component_at_grid_point(
                    frame,
                    row,
                    col,
                    _background_color(frame),
                )
                targets = _click_targets(frame)
                signatures = [
                    (target["color"], target["bbox"])
                    for target in targets
                ]
                true_signature = (
                    (true_target["color"], true_target["bbox"])
                    if true_target is not None
                    else None
                )
                if true_signature in signatures:
                    position = signatures.index(true_signature)
                    features = _features(
                        frame,
                        targets,
                        previous_target,
                        click_history[-1] if click_history else None,
                        click_history,
                    )
                    if len(features) >= 2:
                        groups.append(
                            {
                                "game": game,
                                "action_index": action_index,
                                "X": features,
                                "y": position,
                                "target_center": list(
                                    true_target["center"]
                                ),
                            }
                        )
                previous_target = true_target
                click_history.append((row, col))
            instance.perform_action(
                ActionInput(
                    id=GameAction.from_id(int(action["action_id"])),
                    data=dict(action.get("data") or {}),
                ),
                raw=True,
            )
    return groups


def _stack_groups(
    groups: Sequence[dict[str, Any]],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    features = np.concatenate([group["X"] for group in groups], axis=0)
    starts = []
    lengths = []
    offset = 0
    for group in groups:
        starts.append(offset)
        lengths.append(len(group["X"]))
        offset += len(group["X"])
    return (
        features,
        np.asarray(starts, dtype=np.int64),
        np.asarray(lengths, dtype=np.int64),
    )


def _fit(
    groups: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    features, starts, lengths = _stack_groups(groups)
    mean = features.mean(axis=0)
    scale = features.std(axis=0)
    scale[scale < 1e-6] = 1.0
    normalized = (features - mean) / scale
    labels = np.zeros(len(normalized), dtype=float)
    for group, start in zip(groups, starts):
        labels[start + int(group["y"])] = 1.0
    weights = np.zeros(features.shape[1], dtype=float)
    bias = 0.0
    for _ in range(ITERATIONS):
        logits = normalized @ weights + bias
        group_max = np.maximum.reduceat(logits, starts)
        shifted = logits - np.repeat(group_max, lengths)
        exponent = np.exp(shifted)
        group_sum = np.add.reduceat(exponent, starts)
        probabilities = exponent / np.repeat(group_sum, lengths)
        errors = probabilities - labels
        grad_w = normalized.T @ errors / len(groups) + L2 * weights
        grad_b = float(errors.sum() / len(groups))
        weights -= LEARNING_RATE * grad_w
        bias -= LEARNING_RATE * grad_b
    return {
        "weights": weights.tolist(),
        "bias": bias,
        "mean": mean.tolist(),
        "scale": scale.tolist(),
    }


def _predict(
    model: dict[str, Any],
    group: dict[str, Any],
) -> int:
    normalized = (
        group["X"] - np.asarray(model["mean"])
    ) / np.asarray(model["scale"])
    scores = normalized @ np.asarray(model["weights"]) + model["bias"]
    return int(np.argmax(scores))


def _baseline_predictions(group: dict[str, Any]) -> dict[str, int]:
    x = group["X"]
    return {
        "largest": int(np.argmax(x[:, 7] - 1e-4 * x[:, 4])),
        "nearest_previous": int(np.argmin(x[:, 4])),
        "same_color_nearest": int(
            np.argmax(x[:, 0] * 100 - x[:, 4])
        ),
        "same_shape_nearest": int(
            np.argmax(x[:, 1] * 100 - x[:, 4])
        ),
        "same_color_shape_nearest": int(
            np.argmax(x[:, 2] * 100 - x[:, 4])
        ),
        "production_fallback": int(
            np.argmax(
                np.where(
                    x[:, 2] > 0,
                    100 - x[:, 4],
                    x[:, 8] * 10 + x[:, 7],
                )
            )
        ),
    }


def _bootstrap_lower(
    values_by_game: dict[str, list[float]],
) -> float:
    games = sorted(values_by_game)
    rng = random.Random(BOOTSTRAP_SEED)
    estimates = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        sample = [rng.choice(games) for _ in games]
        values = [
            value
            for game in sample
            for value in values_by_game[game]
        ]
        estimates.append(statistics.mean(values))
    estimates.sort()
    return estimates[int(0.025 * (len(estimates) - 1))]


def run_audit(dataset: Path = DEFAULT_DATASET) -> dict[str, Any]:
    groups = _collect_groups(dataset)
    games = sorted({group["game"] for group in groups})
    fold_results = {}
    predictions = {}
    for game in games:
        training = [group for group in groups if group["game"] != game]
        testing = [group for group in groups if group["game"] == game]
        model = _fit(training)
        rows = []
        for group in testing:
            predicted = _predict(model, group)
            baselines = _baseline_predictions(group)
            rows.append(
                {
                    "y": group["y"],
                    "model": predicted,
                    "baselines": baselines,
                }
            )
            predictions[(game, group["action_index"])] = {
                "model": predicted,
                **baselines,
            }
        fold_results[game] = {
            "groups": len(testing),
            "model_top1": sum(row["model"] == row["y"] for row in rows),
            "baselines": {
                name: sum(
                    row["baselines"][name] == row["y"]
                    for row in rows
                )
                for name in rows[0]["baselines"]
            },
        }
    baselines = sorted(
        next(iter(fold_results.values()))["baselines"]
    )
    summary = {}
    for name in ("model_top1", *baselines):
        values_by_game = {}
        total_hits = 0
        total_groups = 0
        for game, row in fold_results.items():
            if name == "model_top1":
                hits = int(row["model_top1"])
            else:
                hits = int(row["baselines"][name])
            values_by_game[game] = [
                float(hits) / max(1, row["groups"])
            ]
            total_hits += hits
            total_groups += int(row["groups"])
        summary[name] = {
            "hits": total_hits,
            "groups": total_groups,
            "rate": total_hits / total_groups,
            "game_bootstrap_lower": _bootstrap_lower(values_by_game),
        }
    paired = defaultdict(list)
    for game, row in fold_results.items():
        model_hits = int(row["model_top1"])
        baseline_hits = int(row["baselines"]["production_fallback"])
        paired[game].append(
            (model_hits - baseline_hits) / max(1, row["groups"])
        )
    paired_mean = statistics.mean(
        values[0] for values in paired.values()
    )
    final_model = _fit(groups)
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "dataset": str(dataset),
        "routes_sha256": _sha256(
            dataset / "all_25_optimal_routes.json"
        ),
        "state_evidence_sha256": _sha256(STATE_EVIDENCE),
        "games": len(games),
        "groups": len(groups),
        "features": list(FEATURE_NAMES),
        "training": {
            "method": "leave-one-game-out listwise softmax",
            "iterations": ITERATIONS,
            "learning_rate": LEARNING_RATE,
            "l2": L2,
            "final_model": final_model,
        },
        "folds": fold_results,
        "summary": summary,
        "paired_vs_production": {
            "mean_delta": paired_mean,
            "game_bootstrap_lower": _bootstrap_lower(paired),
            "game_wins": sum(
                values[0] > 0 for values in paired.values()
            ),
            "game_losses": sum(
                values[0] < 0 for values in paired.values()
            ),
            "game_ties": sum(
                values[0] == 0 for values in paired.values()
            ),
        },
        "claim_boundary": (
            "Successful public-route component-ranking evidence. It is not a "
            "hidden-score estimate and still requires native-engine and "
            "game-disjoint confirmation."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Generic Click Ranker",
        "",
        f"- Created: `{report['created_at']}`",
        f"- Games/groups: `{report['games']}` / `{report['groups']}`",
        f"- Validation: leave-one-game-out",
        "",
        "| Ranker | Top-1 | Groups | Rate | Game bootstrap lower |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, row in report["summary"].items():
        lines.append(
            f"| {name} | {row['hits']} | {row['groups']} | "
            f"{row['rate']:.3f} | {row['game_bootstrap_lower']:.3f} |"
        )
    paired = report["paired_vs_production"]
    lines.extend(
        [
            "",
            "## Model vs production fallback",
            "",
            f"- Mean game-level delta: `{paired['mean_delta']:+.3f}`",
            f"- Bootstrap lower bound: "
            f"`{paired['game_bootstrap_lower']:+.3f}`",
            f"- Win/loss/tie games: `{paired['game_wins']}/"
            f"{paired['game_losses']}/{paired['game_ties']}`",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-markdown", type=Path)
    args = parser.parse_args()
    report = run_audit(args.dataset)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(text, encoding="utf-8")
    if args.output_markdown:
        args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
        args.output_markdown.write_text(
            render_markdown(report),
            encoding="utf-8",
        )
    print(text, end="")


if __name__ == "__main__":
    main()
