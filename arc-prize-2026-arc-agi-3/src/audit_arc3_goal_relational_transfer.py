"""Audit cross-level transfer of observable relational goal predicates.

Earlier goal-boundary features were global pixel summaries.  This audit adds
colour-specific object geometry and pairwise relations, then asks whether a
threshold predicate that exactly fits two or more earlier levels also remains
exact on the next level of the same game.

Public optimal routes are replayed exactly.  No game id is available to a
predicate, and no target-level information is used to synthesize it.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from scipy import ndimage

from src.audit_arc3_goal_boundary_features import (
    frame_features,
)
from src.audit_arc3_goal_predicate_prefix import (
    evaluate_candidates,
    perfect_threshold_candidates,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.audit_arc3_goal_boundary_features import (
    _action_input,
    _render,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_GOAL_RELATIONAL_TRANSFER_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_GOAL_RELATIONAL_TRANSFER_20261031.md"
)
EDGE = 4


def _bbox(mask: np.ndarray) -> tuple[float, float, float, float]:
    height, width = mask.shape
    coordinates = np.argwhere(mask)
    if not len(coordinates):
        return 0.0, 0.0, 0.0, 0.0
    top, left = coordinates.min(axis=0)
    bottom, right = coordinates.max(axis=0)
    return (
        float(top) / max(1, height - 1),
        float(left) / max(1, width - 1),
        float(bottom) / max(1, height - 1),
        float(right) / max(1, width - 1),
    )


def _centroid(mask: np.ndarray) -> tuple[float, float]:
    coordinates = np.argwhere(mask)
    if not len(coordinates):
        return 0.0, 0.0
    height, width = mask.shape
    row, column = coordinates.mean(axis=0)
    return (
        float(row) / max(1, height - 1),
        float(column) / max(1, width - 1),
    )


def _touch_count(left: np.ndarray, right: np.ndarray) -> int:
    return int(
        np.count_nonzero(left[1:, :] & right[:-1, :])
        + np.count_nonzero(left[:-1, :] & right[1:, :])
        + np.count_nonzero(left[:, 1:] & right[:, :-1])
        + np.count_nonzero(left[:, :-1] & right[:, 1:])
    )


def _bbox_inside_fraction(
    mask: np.ndarray,
    bbox: tuple[float, float, float, float],
) -> float:
    height, width = mask.shape
    top = int(round(bbox[0] * max(1, height - 1)))
    left = int(round(bbox[1] * max(1, width - 1)))
    bottom = int(round(bbox[2] * max(1, height - 1)))
    right = int(round(bbox[3] * max(1, width - 1)))
    if not mask.any():
        return 0.0
    inside = mask[top : bottom + 1, left : right + 1]
    return float(inside.sum() / max(1, int(mask.sum())))


def relational_frame_features(
    grid: Sequence[Sequence[int]],
) -> list[float]:
    """Return colour-specific object and pairwise relation features."""
    array = np.asarray(grid, dtype=np.int16)
    if array.ndim != 2:
        raise ValueError("grid must be two-dimensional")
    if array.shape[0] > 2 * EDGE and array.shape[1] > 2 * EDGE:
        array = array[EDGE:-EDGE, EDGE:-EDGE]
    height, width = array.shape
    ring = np.concatenate(
        [
            array[0, :],
            array[-1, :],
            array[:, 0],
            array[:, -1],
        ]
    )
    background = int(Counter(ring.tolist()).most_common(1)[0][0])
    masks = [array == color for color in range(16)]
    counts = [int(mask.sum()) for mask in masks]
    total = max(1, height * width)
    features: list[float] = []
    bboxes = []
    centroids = []
    component_counts = []
    maximum_components = []
    for color, mask in enumerate(masks):
        count = counts[color]
        bbox = _bbox(mask)
        centroid = _centroid(mask)
        bboxes.append(bbox)
        centroids.append(centroid)
        labels, component_count = ndimage.label(mask)
        sizes = (
            np.bincount(labels.ravel())[1:]
            if component_count
            else np.asarray([], dtype=int)
        )
        component_counts.append(int(component_count))
        maximum_components.append(
            float(sizes.max() / max(1, count)) if sizes.size else 0.0
        )
        bbox_height = bbox[2] - bbox[0]
        bbox_width = bbox[3] - bbox[1]
        bbox_area = bbox_height * bbox_width
        features.extend(
            [
                float(color != background and count > 0),
                count / total,
                *bbox,
                bbox_height,
                bbox_width,
                bbox_area,
                *centroid,
                math.log1p(component_count) / 6.0,
                maximum_components[-1],
                count / max(1e-9, total * bbox_area)
                if count and bbox_area
                else 0.0,
            ]
        )

    for left_color in range(16):
        for right_color in range(left_color + 1, 16):
            left = masks[left_color]
            right = masks[right_color]
            left_count = counts[left_color]
            right_count = counts[right_color]
            minimum = min(left_count, right_count)
            maximum = max(left_count, right_count)
            left_top, left_left, left_bottom, left_right = bboxes[left_color]
            right_top, right_left, right_bottom, right_right = bboxes[right_color]
            overlap_height = max(
                0.0,
                min(left_bottom, right_bottom)
                - max(left_top, right_top),
            )
            overlap_width = max(
                0.0,
                min(left_right, right_right)
                - max(left_left, right_left),
            )
            overlap = overlap_height * overlap_width
            left_area = max(
                1e-9,
                (left_bottom - left_top) * (left_right - left_left),
            )
            right_area = max(
                1e-9,
                (right_bottom - right_top) * (right_right - right_left),
            )
            centroid_distance = math.sqrt(
                (centroids[left_color][0] - centroids[right_color][0]) ** 2
                + (centroids[left_color][1] - centroids[right_color][1]) ** 2
            )
            features.extend(
                [
                    minimum / max(1, maximum),
                    float(left_count == right_count and minimum > 0),
                    _touch_count(left, right) / max(1, minimum),
                    overlap / max(1e-9, min(left_area, right_area)),
                    centroid_distance,
                    abs(centroids[left_color][0] - centroids[right_color][0]),
                    abs(centroids[left_color][1] - centroids[right_color][1]),
                    _bbox_inside_fraction(right, bboxes[left_color]),
                    _bbox_inside_fraction(left, bboxes[right_color]),
                    abs(component_counts[left_color] - component_counts[right_color])
                    / max(
                        1,
                        component_counts[left_color] + component_counts[right_color],
                    ),
                ]
            )
    foreground_colors = [
        color
        for color in range(16)
        if color != background and counts[color] > 0
    ]
    foreground_components = sum(
        component_counts[color] for color in foreground_colors
    )
    features.extend(
        [
            len(foreground_colors) / 15.0,
            math.log1p(foreground_components) / 7.0,
            math.log1p(sum(counts[color] for color in foreground_colors))
            / math.log1p(total),
            float(
                sum(
                    _touch_count(masks[left], masks[right]) > 0
                    for left in foreground_colors
                    for right in foreground_colors
                    if left < right
                )
            )
            / max(1, len(foreground_colors) * (len(foreground_colors) - 1) / 2),
        ]
    )
    return features


def _collect(dataset: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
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
                        "static": frame_features(before),
                        "relational": relational_frame_features(before),
                    }
                )
    for row in rows:
        row["combined"] = [*row["static"], *row["relational"]]
    return rows, errors


def _with_features(
    rows: Sequence[dict[str, Any]],
    family: str,
) -> list[dict[str, Any]]:
    return [
        {
            "game": row["game"],
            "level": row["level"],
            "label": row["label"],
            "features": row[family],
        }
        for row in rows
    ]


def evaluate_family(
    rows: Sequence[dict[str, Any]],
    family: str,
    *,
    min_train_boundaries: int = 2,
    min_train_negatives: int = 11,
) -> dict[str, Any]:
    grouped = _with_features(rows, family)
    levels: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in grouped:
        levels[str(row["game"])][int(row["level"])].append(row)
    targets = []
    for game in sorted(levels):
        for target_level in sorted(levels[game]):
            train = [
                row
                for level, items in levels[game].items()
                if level < target_level
                for row in items
            ]
            target = levels[game][target_level]
            train_boundaries = sum(int(row["label"]) for row in train)
            train_negatives = len(train) - train_boundaries
            target_boundaries = sum(int(row["label"]) for row in target)
            if (
                train_boundaries < min_train_boundaries
                or train_negatives < min_train_negatives
                or target_boundaries != 1
            ):
                continue
            candidates = perfect_threshold_candidates(train)
            results = (
                evaluate_candidates(candidates, target)
                if candidates
                else []
            )
            exact = sum(item["exact"] for item in results)
            targets.append(
                {
                    "game": game,
                    "target_level": target_level,
                    "train_boundaries": train_boundaries,
                    "train_negatives": train_negatives,
                    "candidates": len(candidates),
                    "future_exact_candidates": exact,
                    "future_exact_rate": exact / len(candidates)
                    if candidates
                    else 0.0,
                    "any_future_exact": bool(exact),
                    "candidate_details": results,
                }
            )
    eligible = [target for target in targets if target["candidates"]]
    candidate_count = sum(target["candidates"] for target in eligible)
    exact_count = sum(
        target["future_exact_candidates"] for target in eligible
    )
    successful_games = sorted(
        {
            target["game"]
            for target in eligible
            if target["any_future_exact"]
        }
    )
    return {
        "feature_count": len(rows[0][family]) if rows else 0,
        "eligible_targets": len(targets),
        "targets_with_candidates": len(eligible),
        "target_coverage": len(eligible) / max(1, len(targets)),
        "candidates": candidate_count,
        "future_exact_candidates": exact_count,
        "candidate_weighted_exact_rate": exact_count
        / max(1, candidate_count),
        "targets_with_any_exact": sum(
            target["any_future_exact"] for target in eligible
        ),
        "target_any_exact_rate": sum(
            target["any_future_exact"] for target in eligible
        )
        / max(1, len(eligible)),
        "successful_games": successful_games,
        "successful_game_count": len(successful_games),
        "details": targets,
    }


def build_report(dataset: Path) -> dict[str, Any]:
    rows, errors = _collect(dataset)
    families = {
        family: evaluate_family(rows, family)
        for family in ("static", "relational", "combined")
    }
    relational = families["relational"]
    static = families["static"]
    decision = "reject_relational_goal_transfer"
    if (
        relational["successful_game_count"] >= 5
        and relational["candidate_weighted_exact_rate"]
        >= static["candidate_weighted_exact_rate"] + 0.10
        and relational["targets_with_any_exact"] >= 10
    ):
        decision = "relational_goal_signal_promising"
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "rows": len(rows),
        "games": len({row["game"] for row in rows}),
        "replay_errors": errors,
        "protocol": {
            "source": "exact public optimal routes",
            "training": "prior levels of the same game only",
            "target": "next unobserved level",
            "minimum_prior_boundaries": 2,
            "minimum_prior_negatives": 11,
            "predicate_family": "one-feature threshold with structural edges",
            "game_id_used_by_predicate": False,
        },
        "families": families,
        "decision": decision,
        "claim_boundary": (
            "Exact public-route transfer audit. It measures whether generic "
            "observable threshold predicates remain exact on the next level; "
            "it is not a complete goal policy, hidden-game result, or score "
            "estimate."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 relational goal-transfer audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Protocol",
        "",
        f"- rows: `{report['rows']}`",
        f"- games: `{report['games']}`",
        "- condition: at least two prior level boundaries and eleven negatives",
        "- train and select predicate using prior levels of the same game only",
        "- evaluate the untouched next level",
        "- no game id, actions, future frame, or hidden data in a predicate",
        "",
        "## Results",
        "",
        "| Feature family | Features | Eligible | Candidate targets | Candidates | Exact transfer | Any exact target | Games with success |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for family, row in report["families"].items():
        lines.append(
            f"| `{family}` | {row['feature_count']} | "
            f"{row['eligible_targets']} | {row['targets_with_candidates']} | "
            f"{row['candidates']} | "
            f"{row['candidate_weighted_exact_rate']:.4f} | "
            f"{row['targets_with_any_exact']} | "
            f"{row['successful_game_count']} |"
        )
    lines.extend(
        [
            "",
            f"Decision: `{report['decision']}`.",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.dataset)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "families": {
                    family: {
                        key: row[key]
                        for key in (
                            "feature_count",
                            "eligible_targets",
                            "targets_with_candidates",
                            "candidates",
                            "candidate_weighted_exact_rate",
                            "targets_with_any_exact",
                            "successful_games",
                        )
                    }
                    for family, row in report["families"].items()
                },
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
