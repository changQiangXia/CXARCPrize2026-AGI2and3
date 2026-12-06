"""Audit action IDs versus observed same-shape object motion operators."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _replay_route,
)
from src.arc3_frontier_explorer import _role_movement


DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ACTION_OPERATOR_AUDIT.json"
ACTION_IDS = {"UP": 1, "DOWN": 2, "LEFT": 3, "RIGHT": 4}


def build(route_dataset: Path) -> dict[str, Any]:
    routes_payload = json.loads(
        (route_dataset / "all_25_optimal_routes.json").read_text(
            encoding="utf-8"
        )
    )
    routes = list(routes_payload.values())
    counts = Counter()
    magnitude_counts: Counter[tuple[int, int]] = Counter()
    primary_magnitude_counts: Counter[tuple[int, int]] = Counter()
    per_game_action: dict[
        tuple[str, str], Counter[tuple[int, int]]
    ] = defaultdict(Counter)
    primary_per_game_action: dict[
        tuple[str, str], Counter[tuple[int, int]]
    ] = defaultdict(Counter)
    for route in routes:
        replay = _replay_route(route, route_dataset, set())
        frames = replay["frames"]
        actions = replay["actions"]
        for index, action in enumerate(actions[1:], start=1):
            action_id = ACTION_IDS.get(action)
            if action_id is None:
                continue
            counts["directional_transitions"] += 1
            moves = _role_movement(
                frames[index - 1],
                frames[index],
                action_id,
            )
            counts["same_shape_motion"] += bool(moves)
            counts["multi_object_motion"] += len(moves) > 1
            for move in moves:
                magnitude_counts[tuple(move["delta"])] += 1
                per_game_action[
                    (str(route["game_name"]), action)
                ][tuple(move["delta"])] += 1
            if moves:
                primary = min(
                    {tuple(move["delta"]) for move in moves},
                    key=lambda delta: (
                        abs(delta[0]) + abs(delta[1]),
                        delta,
                    ),
                )
                primary_magnitude_counts[primary] += 1
                primary_per_game_action[
                    (str(route["game_name"]), action)
                ][primary] += 1
    groups = []
    for (game, action), distribution in sorted(
        per_game_action.items()
    ):
        most_common = distribution.most_common(1)[0]
        total = sum(distribution.values())
        groups.append(
            {
                "game": game,
                "action": action,
                "moves": total,
                "dominant_delta_rc": list(most_common[0]),
                "dominant_share": most_common[1] / max(1, total),
                "delta_distribution": {
                    f"{delta[0]},{delta[1]}": count
                    for delta, count in sorted(distribution.items())
                },
            }
        )
    directional = max(1, counts["directional_transitions"])
    dominant_shares = [
        group["dominant_share"]
        for group in groups
        if group["moves"] >= 2
    ]
    primary_groups = []
    for (game, action), distribution in sorted(
        primary_per_game_action.items()
    ):
        most_common = distribution.most_common(1)[0]
        total = sum(distribution.values())
        primary_groups.append(
            {
                "game": game,
                "action": action,
                "moves": total,
                "dominant_delta_rc": list(most_common[0]),
                "dominant_share": most_common[1] / max(1, total),
            }
        )
    primary_shares = [
        group["dominant_share"]
        for group in primary_groups
        if group["moves"] >= 2
    ]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "route_dataset": str(route_dataset),
        "games": len(routes),
        "counts": dict(counts),
        "same_shape_motion_rate": counts["same_shape_motion"]
        / directional,
        "multi_object_motion_rate": counts["multi_object_motion"]
        / directional,
        "observed_component_deltas": len(magnitude_counts),
        "observed_primary_deltas": len(primary_magnitude_counts),
        "game_action_groups": len(groups),
        "variable_game_action_groups": sum(
            group["dominant_share"] < 1.0 for group in groups
        ),
        "median_dominant_delta_share": (
            statistics.median(dominant_shares)
            if dominant_shares
            else 0.0
        ),
        "primary_game_action_groups": len(primary_groups),
        "primary_variable_game_action_groups": sum(
            group["dominant_share"] < 1.0
            for group in primary_groups
        ),
        "primary_median_dominant_delta_share": (
            statistics.median(primary_shares)
            if primary_shares
            else 0.0
        ),
        "top_delta_operators": [
            {
                "delta_rc": list(delta),
                "count": count,
            }
            for delta, count in magnitude_counts.most_common(30)
        ],
        "top_primary_delta_operators": [
            {
                "delta_rc": list(delta),
                "count": count,
            }
            for delta, count in primary_magnitude_counts.most_common(30)
        ],
        "groups": groups,
        "primary_groups": primary_groups,
        "claim_boundary": (
            "Observed successful-route object motion only. The same action ID "
            "does not have a stable step size across games, so action identity "
            "and motion operator must be represented separately."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--route-dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build(args.route_dataset.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "games",
                    "counts",
                    "same_shape_motion_rate",
                    "multi_object_motion_rate",
                    "observed_component_deltas",
                    "observed_primary_deltas",
                    "game_action_groups",
                    "variable_game_action_groups",
                    "median_dominant_delta_share",
                    "primary_game_action_groups",
                    "primary_variable_game_action_groups",
                    "primary_median_dominant_delta_share",
                )
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
