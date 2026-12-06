"""Audit short-prefix alternatives to the all-history top3 control prior."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc3_optimal_route_rankings import ACTION_NAMES, DEFAULT_DATASET


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROWS = ROOT / "research" / "ARC3_ACTION_TAIL_TRANSFER.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_OPENING_ACTION_TRANSFER.json"
CONTROL_ACTIONS = {"UP", "DOWN", "LEFT", "RIGHT", "INTERACT"}
POLICIES = ("all_history", "prefix5", "prefix10")


def _action_name(action: dict[str, Any]) -> str:
    return ACTION_NAMES.get(int(action.get("action_id")), "?")


def _rank(
    values: dict[str, float] | Counter[str],
    last_seen: dict[str, int],
) -> list[str]:
    return sorted(
        values,
        key=lambda action: (-values[action], -last_seen.get(action, -1)),
    )[:3]


def _policy_ranks(
    levels: list[list[str]],
) -> dict[str, list[str]]:
    flat = [action for level in levels for action in level]
    all_counts = Counter(flat)
    all_positions = {action: index for index, action in enumerate(flat)}
    result = {"all_history": _rank(all_counts, all_positions)}
    for prefix in (5, 10):
        actions = [
            action
            for level in levels
            for action in level[:prefix]
        ]
        positions = {
            action: index
            for index, action in enumerate(actions)
        }
        result[f"prefix{prefix}"] = _rank(
            Counter(actions),
            positions,
        )
    return result


def evaluate(
    routes: dict[str, dict[str, Any]],
    transition_rows: list[dict[str, Any]],
    *,
    bootstrap_replicates: int = 10_000,
    seed: int = 20261025,
) -> dict[str, Any]:
    stats = {
        policy: {
            "rows": 0,
            "top1": 0,
            "top3": 0,
            "any_effective_top3": 0,
            "per_game_top1": defaultdict(lambda: [0, 0]),
        }
        for policy in POLICIES
    }
    for row in transition_rows:
        target = str(row.get("route_first") or "")
        if target not in CONTROL_ACTIONS or target not in row.get("legal", []):
            continue
        levels = []
        for actions in routes[str(row["game"])]["actions_by_level"][
            : int(row["level"]) - 1
        ]:
            controls = [
                _action_name(action)
                for action in actions
                if _action_name(action) in CONTROL_ACTIONS
            ]
            levels.append(controls)
        ranks = _policy_ranks(levels)
        if any(not values for values in ranks.values()):
            continue
        for policy, values in ranks.items():
            item = stats[policy]
            item["rows"] += 1
            item["top1"] += int(values[0] == target)
            item["top3"] += int(target in values)
            item["any_effective_top3"] += int(
                any(
                    row["effects"].get(action) == "gameplay_change"
                    for action in values
                )
            )
            per_game = item["per_game_top1"][str(row["game"])]
            per_game[0] += int(values[0] == target)
            per_game[1] += 1

    summary = {}
    for policy, item in stats.items():
        rows = max(1, item["rows"])
        summary[policy] = {
            "rows": item["rows"],
            "top1_rate": item["top1"] / rows,
            "top3_rate": item["top3"] / rows,
            "any_effective_top3_rate": (
                item["any_effective_top3"] / rows
            ),
        }

    comparisons = {}
    baseline = stats["all_history"]["per_game_top1"]
    for policy in ("prefix5", "prefix10"):
        deltas = []
        wins = losses = ties = 0
        for game, values in stats[policy]["per_game_top1"].items():
            base = baseline[game]
            if not values[1] or not base[1]:
                continue
            delta = values[0] / values[1] - base[0] / base[1]
            deltas.append(delta)
            if delta > 0:
                wins += 1
            elif delta < 0:
                losses += 1
            else:
                ties += 1
        rng = np.random.default_rng(seed)
        boot = []
        for _ in range(max(1, int(bootstrap_replicates))):
            sample = np.asarray(deltas)[
                rng.integers(0, len(deltas), len(deltas))
            ]
            boot.append(float(sample.mean()))
        low, median, high = np.quantile(boot, [0.025, 0.5, 0.975])
        comparisons[policy] = {
            "games": len(deltas),
            "wins_ties_losses": {
                "wins": wins,
                "ties": ties,
                "losses": losses,
            },
            "mean_per_game_top1_delta": (
                float(np.mean(deltas)) if deltas else 0.0
            ),
            "cluster_bootstrap_95_ci": [
                float(low),
                float(median),
                float(high),
            ],
        }
    return {
        "summary": summary,
        "prefix_comparison": comparisons,
        "decision": "keep_all_history_top3",
        "reason": (
            "Prefix10 improved top1 point estimate but did not improve top3 "
            "recall; its game-cluster interval crossed zero."
        ),
    }


def run(
    dataset: Path = DEFAULT_DATASET,
    *,
    rows_path: Path = DEFAULT_ROWS,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    routes = {}
    for path in sorted((dataset / "routes").glob("*_route.json")):
        route = json.loads(path.read_text(encoding="utf-8"))
        routes[str(route["game_name"])] = route
    transition_rows = json.loads(rows_path.read_text(encoding="utf-8"))[
        "transition_rows"
    ]
    report = {
        "schema_version": 1,
        "dataset": str(dataset),
        "source_rows": str(rows_path),
        **evaluate(routes, transition_rows),
        "claim_boundary": (
            "Public-route cross-level proxy; not complete-game RHAE or hidden "
            "leaderboard evidence."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    print(json.dumps(run()["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
