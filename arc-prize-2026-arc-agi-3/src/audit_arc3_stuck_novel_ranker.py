"""Game-disjoint learning of safe novel-state scouting actions.

Repeated/no-op states are replayed and counterfactually probed. A gradient-
boosted ranker sees only pre-action relational features, action identity, and
recent action history. Five game-disjoint folds evaluate whether it can choose
one safe action that enters a novel visible state.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from src.arc3_counterfactual_effect_trees import CounterfactualEffectTreeModel
from src.audit_arc3_parametric_tree_ood import DEFAULT_MODEL
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET as DEFAULT_ROUTES,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.audit_arc3_stuck_scouting_alternatives import (
    DEFAULT_ROOT,
    _digest,
    audit_file,
)
from src.build_arc3_public_noop_direction_dataset import _action_input


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_STUCK_NOVEL_RANKER_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_STUCK_NOVEL_RANKER_20261031.md"
ACTION_ORDER = {
    "UP": 1,
    "DOWN": 2,
    "LEFT": 3,
    "RIGHT": 4,
    "SPACE": 5,
    "ACTION7": 7,
}
FOLDS = 5


def _route_action_input(action: dict[str, Any]):
    from arcengine import ActionInput, GameAction

    return ActionInput(
        id=GameAction.from_id(int(action["action_id"])),
        data=dict(action.get("data") or {}),
    )


def _route_state_map(routes_dir: Path) -> dict[tuple[str, int, str], set[str]]:
    routes = json.loads(
        (routes_dir / "all_25_optimal_routes.json").read_text(
            encoding="utf-8"
        )
    )
    output: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    names = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "SPACE",
        6: "MOUSE",
        7: "ACTION7",
    }
    for game, route in routes.items():
        state = _instantiate(route, routes_dir)
        result = _perform_action_with_timeout(
            state,
            _action_input("RESET"),
            5.0,
        )
        frame = _result_grid(result)
        if frame is None:
            continue
        current = np.asarray(frame, dtype=np.int16)
        for level, actions in enumerate(
            route.get("actions_by_level") or [],
            start=1,
        ):
            for action in actions:
                action_id = int(action["action_id"])
                output[(game, level, _digest(current))].add(
                    names.get(action_id, f"ACTION{action_id}")
                )
                result = _perform_action_with_timeout(
                    state,
                    _route_action_input(action),
                    5.0,
                )
                frame = _result_grid(result)
                if frame is None:
                    break
                current = np.asarray(frame, dtype=np.int16)
    return output


def _collect_rows(
    root: Path,
    routes_dir: Path,
    model: CounterfactualEffectTreeModel,
) -> tuple[list[dict[str, Any]], int]:
    files = sorted(root.rglob("artifacts/*_p0_events.jsonl"))
    unique: dict[tuple[Any, ...], dict[str, Any]] = {}
    for path in files:
        report = audit_file(
            path,
            routes_dir,
            model,
            collect_training_rows=True,
        )
        if report is None:
            continue
        for row in report.get("training_rows") or []:
            key = (
                row["game"],
                row["level"],
                row["state_id"],
                row["action"],
            )
            unique.setdefault(key, row)
    return sorted(
        unique.values(),
        key=lambda row: (
            row["game"],
            row["level"],
            row["state_id"],
            ACTION_ORDER[row["action"]],
        ),
    ), len(files)


def _least_recent_action(rows: list[dict[str, Any]]) -> str:
    recent = list(rows[0].get("recent_action_ids") or [])

    def distance(action: str) -> int:
        action_id = ACTION_ORDER[action]
        for offset, value in enumerate(reversed(recent)):
            if int(value) == action_id:
                return offset
        return 10_000

    return max(
        (row["action"] for row in rows),
        key=lambda action: (distance(action), -ACTION_ORDER[action]),
    )


def _metrics(
    selections: list[dict[str, Any]],
) -> dict[str, Any]:
    by_game = defaultdict(list)
    for item in selections:
        by_game[item["game"]].append(item)
    per_game = {
        game: {
            "states": len(items),
            "safe_effective": statistics.mean(
                item["safe_effective"] for item in items
            ),
            "safe_novel": statistics.mean(
                item["safe_novel"] for item in items
            ),
            "game_over": statistics.mean(
                item["game_over"] for item in items
            ),
        }
        for game, items in sorted(by_game.items())
    }
    route_rows = [
        item for item in selections if item.get("route_actions")
    ]
    return {
        "states": len(selections),
        "games": len(by_game),
        "safe_effective_rate": statistics.mean(
            item["safe_effective"] for item in selections
        )
        if selections
        else 0.0,
        "safe_novel_rate": statistics.mean(
            item["safe_novel"] for item in selections
        )
        if selections
        else 0.0,
        "game_over_rate": statistics.mean(
            item["game_over"] for item in selections
        )
        if selections
        else 0.0,
        "route_checked": len(route_rows),
        "route_match_rate": (
            statistics.mean(
                item["selected_action"] in item["route_actions"]
                for item in route_rows
            )
            if route_rows
            else None
        ),
        "per_game": per_game,
    }


def _paired_delta(
    learned: list[dict[str, Any]],
    baseline: list[dict[str, Any]],
) -> dict[str, Any]:
    learned_by = {
        (item["game"], item["level"], item["state_id"], item["selected_action"]): item
        for item in learned
    }
    baseline_by = {
        (item["game"], item["level"], item["state_id"], item["selected_action"]): item
        for item in baseline
    }
    learned_states = {
        (item["game"], item["level"], item["state_id"]): item
        for item in learned
    }
    baseline_states = {
        (item["game"], item["level"], item["state_id"]): item
        for item in baseline
    }
    del learned_by, baseline_by
    deltas = []
    wins = 0
    losses = 0
    for key in sorted(set(learned_states) & set(baseline_states)):
        delta = (
            int(learned_states[key]["safe_novel"])
            - int(baseline_states[key]["safe_novel"])
        )
        deltas.append(delta)
        wins += delta > 0
        losses += delta < 0
    return {
        "states": len(deltas),
        "wins": wins,
        "ties": len(deltas) - wins - losses,
        "losses": losses,
        "safe_novel_delta": statistics.mean(deltas) if deltas else 0.0,
    }


def build_report(
    root: Path,
    routes_dir: Path,
    model_path: Path,
) -> dict[str, Any]:
    model = CounterfactualEffectTreeModel.load(model_path)
    rows, files = _collect_rows(root, routes_dir, model)
    groups: dict[tuple[str, int, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["game"], row["level"], row["state_id"])].append(row)
    games = sorted({row["game"] for row in rows})
    fold_for_game = {
        game: index % FOLDS for index, game in enumerate(games)
    }
    route_map = _route_state_map(routes_dir)
    learned = []
    baseline = []
    details = []
    for fold in range(FOLDS):
        train_groups = [
            items
            for key, items in groups.items()
            if fold_for_game[key[0]] != fold
        ]
        test_groups = [
            (key, items)
            for key, items in groups.items()
            if fold_for_game[key[0]] == fold
        ]
        train_rows = [row for items in train_groups for row in items]
        train_x = np.asarray(
            [row["features"] for row in train_rows],
            dtype=float,
        )
        train_y = np.asarray(
            [int(row["safe_novel"]) for row in train_rows],
            dtype=int,
        )
        classifier = HistGradientBoostingClassifier(
            max_iter=90,
            max_leaf_nodes=15,
            learning_rate=0.07,
            l2_regularization=1.0,
            class_weight="balanced",
            random_state=42,
        )
        classifier.fit(train_x, train_y)
        for key, items in test_groups:
            actions = [row["action"] for row in items]
            probabilities = classifier.predict_proba(
                np.asarray(
                    [row["features"] for row in items],
                    dtype=float,
                )
            )[:, 1]
            selected_index = max(
                range(len(items)),
                key=lambda index: (
                    float(probabilities[index]),
                    -ACTION_ORDER[actions[index]],
                ),
            )
            selected = items[selected_index]
            base_action = _least_recent_action(items)
            base = next(
                row for row in items if row["action"] == base_action
            )
            route_actions = sorted(route_map.get(key, set()))
            common = {
                "game": key[0],
                "level": key[1],
                "state_id": key[2],
                "route_actions": route_actions,
            }
            learned.append(
                {
                    **common,
                    "selected_action": selected["action"],
                    "safe_effective": selected["safe_effective"],
                    "safe_novel": selected["safe_novel"],
                    "game_over": selected["game_over"],
                    "probability": float(probabilities[selected_index]),
                }
            )
            baseline.append(
                {
                    **common,
                    "selected_action": base["action"],
                    "safe_effective": base["safe_effective"],
                    "safe_novel": base["safe_novel"],
                    "game_over": base["game_over"],
                }
            )
            details.append(
                {
                    **common,
                    "learned_action": selected["action"],
                    "baseline_action": base["action"],
                    "actions": actions,
                    "label_safe_novel": {
                        row["action"]: row["safe_novel"]
                        for row in items
                    },
                    "probabilities": {
                        row["action"]: float(probability)
                        for row, probability in zip(items, probabilities)
                    },
                }
            )
    learned_metrics = _metrics(learned)
    baseline_metrics = _metrics(baseline)
    paired = _paired_delta(learned, baseline)
    promotion = bool(
        learned_metrics["safe_novel_rate"] >= 0.60
        and learned_metrics["safe_novel_rate"]
        >= baseline_metrics["safe_novel_rate"] + 0.10
        and (learned_metrics["route_match_rate"] or 0.0) >= 0.50
        and learned_metrics["game_over_rate"] <= 0.05
        and paired["losses"] <= paired["wins"]
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(root),
        "event_files": files,
        "unique_action_rows": len(rows),
        "unique_states": len(groups),
        "games": len(games),
        "model": {
            "path": str(model_path),
            "type": "HistGradientBoostingClassifier",
            "folds": FOLDS,
            "split": "game-disjoint modulo-game folds",
            "features": len(rows[0]["features"]) if rows else 0,
            "label": "safe_effective and after_state not seen in level",
        },
        "learned": learned_metrics,
        "least_recent_baseline": baseline_metrics,
        "paired": paired,
        "decision": (
            "stuck_novel_ranker_promising"
            if promotion
            else "reject_stuck_novel_ranker"
        ),
        "details": details,
        "claim_boundary": (
            "Public exact-engine counterfactual labels and game-disjoint CV. "
            "Novel visible state is not complete-game route progress; no "
            "hidden score or dev authorization is implied."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 stuck-state novel-action ranker",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Protocol",
        "",
        f"- event files: `{report['event_files']}`",
        f"- unique action rows: `{report['unique_action_rows']}`",
        f"- unique states: `{report['unique_states']}`",
        f"- games: `{report['games']}`",
        f"- features: `{report['model']['features']}`",
        f"- folds: `{FOLDS}` game-disjoint",
        "",
        "## Results",
        "",
        "| Arm | Safe effective | Safe novel | Game over | Route match |",
        "|---|---:|---:|---:|---:|",
        f"| learned | {report['learned']['safe_effective_rate']:.4f} | "
        f"{report['learned']['safe_novel_rate']:.4f} | "
        f"{report['learned']['game_over_rate']:.4f} | "
        f"{report['learned']['route_match_rate'] or 0.0:.4f} |",
        f"| least recent | "
        f"{report['least_recent_baseline']['safe_effective_rate']:.4f} | "
        f"{report['least_recent_baseline']['safe_novel_rate']:.4f} | "
        f"{report['least_recent_baseline']['game_over_rate']:.4f} | "
        f"{report['least_recent_baseline']['route_match_rate'] or 0.0:.4f} |",
        "",
        f"Paired safe-novel W/T/L: "
        f"`{report['paired']['wins']}/"
        f"{report['paired']['ties']}/"
        f"{report['paired']['losses']}`.",
        "",
        f"Decision: `{report['decision']}`.",
        "",
        report["claim_boundary"],
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--routes-dir", type=Path, default=DEFAULT_ROUTES)
    parser.add_argument("--tree-model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.root, args.routes_dir, args.tree_model)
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
                "learned": {
                    key: report["learned"][key]
                    for key in (
                        "states",
                        "games",
                        "safe_effective_rate",
                        "safe_novel_rate",
                        "game_over_rate",
                        "route_checked",
                        "route_match_rate",
                    )
                },
                "baseline": {
                    key: report["least_recent_baseline"][key]
                    for key in (
                        "states",
                        "safe_effective_rate",
                        "safe_novel_rate",
                        "game_over_rate",
                        "route_match_rate",
                    )
                },
                "paired": report["paired"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
