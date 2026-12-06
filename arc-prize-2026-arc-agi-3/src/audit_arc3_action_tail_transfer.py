"""Audit cross-level action-tail transfer on verified public routes."""

from __future__ import annotations

import argparse
import copy
import json
import random
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.arc3_episodic_controller import effect_class
from src.arc3_runtime_postprocess import action_signature
from src.audit_arc3_optimal_route_rankings import (
    ACTION_NAMES,
    DEFAULT_DATASET,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ACTION_TAIL_TRANSFER.json"
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$",
    re.IGNORECASE,
)
SUCCESS_EFFECTS = {"gameplay_change", "level_completed"}
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025


def route_action_name(action: dict[str, Any]) -> str:
    action_id = int(action["action_id"])
    if action_id == 6:
        data = action.get("data") or {}
        return action_signature(
            f"MOUSE(row={int(data['y'])},col={int(data['x'])})"
        )
    return action_signature(ACTION_NAMES[action_id])


def legal_controls(route: dict[str, Any]) -> list[str]:
    names = []
    for action_id in route.get("available_actions") or []:
        if int(action_id) == 6:
            continue
        name = action_signature(ACTION_NAMES[int(action_id)])
        if name not in {"RESET", "MOUSE"}:
            names.append(name)
    return list(dict.fromkeys(names))


def ranked_actions(
    actions: Sequence[str],
    legal: Sequence[str],
) -> list[str]:
    legal_set = set(legal)
    counts = Counter(
        action
        for action in actions
        if action in legal_set
    )
    last_index = {
        action: index
        for index, action in enumerate(actions)
        if action in legal_set
    }
    return sorted(
        counts,
        key=lambda action: (
            -counts[action],
            -last_index[action],
            legal.index(action),
        ),
    )


def memory_actions(
    *,
    previous_actions: Sequence[str],
    all_previous_actions: Sequence[str],
    legal: Sequence[str],
    tail_size: int,
) -> dict[str, list[str]]:
    tail = list(previous_actions[-tail_size:])
    tail_control = [action for action in tail if action in legal]
    all_control = [
        action
        for action in all_previous_actions
        if action in legal
    ]
    return {
        "repeat_last": tail_control[-1:],
        "previous_tail_frequency": ranked_actions(tail_control, legal),
        "all_history_frequency": ranked_actions(all_control, legal),
    }


def _bootstrap_lower(
    by_game: dict[str, list[float]],
) -> float:
    games = list(by_game)
    if not games:
        return 0.0
    rng = random.Random(BOOTSTRAP_SEED)
    samples = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        chosen = [rng.choice(games) for _ in range(len(games))]
        values = [
            value
            for game in chosen
            for value in by_game[game]
        ]
        samples.append(statistics.mean(values))
    samples.sort()
    return samples[int(0.025 * (len(samples) - 1))]


def summarize_rows(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    policies = (
        "repeat_last",
        "previous_tail_frequency",
        "all_history_frequency",
    )
    result: dict[str, Any] = {
        "transitions": len(rows),
        "games": len({row["game"] for row in rows}),
        "control_leading_transitions": sum(
            row["route_first"] in row["legal"]
            for row in rows
        ),
    }
    control_rows = [
        row for row in rows
        if row["route_first"] in row["legal"]
    ]
    for policy in policies:
        top1_matches = [
            bool(row["route_first_match"])
            and row[f"{policy}_top1"] == row["route_first"]
            for row in rows
        ]
        result[f"{policy}_top1_match_rate"] = (
            statistics.mean(top1_matches) if rows else 0.0
        )
        result[f"{policy}_control_route_match_rate"] = (
            statistics.mean(
                row[f"{policy}_top1"] == row["route_first"]
                for row in control_rows
            )
            if control_rows
            else 0.0
        )
        result[f"{policy}_top1_effect_rate"] = statistics.mean(
            bool(row[f"{policy}_effect"] in SUCCESS_EFFECTS)
            for row in rows
        ) if rows else 0.0
        result[f"{policy}_top3_effect_rate"] = (
            statistics.mean(
                any(
                    row["effects"].get(action) in SUCCESS_EFFECTS
                    for action in row[f"{policy}_top3"]
                )
                for row in rows
            )
            if rows
            else 0.0
        )
        result[f"{policy}_top3_contains_route"] = (
            statistics.mean(
                bool(row["route_first_match"])
                and row["route_first"] in row[f"{policy}_top3"]
                for row in rows
            )
            if rows
            else 0.0
        )
        result[f"{policy}_control_route_top3_recall"] = (
            statistics.mean(
                row["route_first"] in row[f"{policy}_top3"]
                for row in control_rows
            )
            if control_rows
            else 0.0
        )
    result["random_effect_rate"] = statistics.mean(
        float(row["random_effect_rate"])
        for row in rows
    ) if rows else 0.0
    result["random_control_route_match_rate"] = statistics.mean(
        1.0 / max(1, len(row["legal"]))
        for row in control_rows
    ) if control_rows else 0.0
    by_game: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        delta = float(row["previous_tail_frequency_effect"] in SUCCESS_EFFECTS)
        delta -= float(row["random_effect_rate"])
        by_game[str(row["game"])].append(delta)
    result["tail_effect_minus_random"] = statistics.mean(
        value
        for values in by_game.values()
        for value in values
    ) if by_game else 0.0
    result["tail_effect_minus_random_game_bootstrap_lower"] = (
        _bootstrap_lower(by_game)
    )
    return result


def support_gate_summary(
    rows: Sequence[dict[str, Any]],
    thresholds: Sequence[int] = (20, 30, 40, 50, 60, 80, 100),
) -> dict[str, dict[str, Any]]:
    control_rows = [
        row for row in rows
        if (
            row["route_first"] in row["legal"]
            and "history_controls" in row
        )
    ]
    result = {}
    for threshold in thresholds:
        eligible = [
            row for row in control_rows
            if int(row["history_controls"]) >= int(threshold)
        ]
        result[str(threshold)] = {
            "transitions": len(eligible),
            "games": len({row["game"] for row in eligible}),
            "top1_match_rate": statistics.mean(
                row["all_history_frequency_top1"] == row["route_first"]
                for row in eligible
            ) if eligible else 0.0,
            "top3_recall": statistics.mean(
                row["route_first"]
                in row["all_history_frequency_top3"]
                for row in eligible
            ) if eligible else 0.0,
            "top1_effect_rate": statistics.mean(
                row["effects"].get(
                    row["all_history_frequency_top1"]
                )
                in SUCCESS_EFFECTS
                for row in eligible
            ) if eligible else 0.0,
        }
    return result


def agreement_summary(
    rows: Sequence[dict[str, Any]],
    *,
    minimum_history: int = 30,
) -> dict[str, dict[str, Any]]:
    eligible = [
        row for row in rows
        if (
            row["route_first"] in row["legal"]
            and int(row.get("history_controls") or 0) >= minimum_history
        )
    ]
    result = {}
    for overlap in (0, 1, 2, 3):
        selected = [
            row for row in eligible
            if len(
                set(row["previous_tail_frequency_top3"])
                & set(row["all_history_frequency_top3"])
            )
            == overlap
        ]
        result[str(overlap)] = {
            "transitions": len(selected),
            "games": len({row["game"] for row in selected}),
            "all_history_top1_match_rate": statistics.mean(
                row["all_history_frequency_top1"]
                == row["route_first"]
                for row in selected
            ) if selected else 0.0,
            "all_history_top3_recall": statistics.mean(
                row["route_first"]
                in row["all_history_frequency_top3"]
                for row in selected
            ) if selected else 0.0,
            "all_history_top1_effect_rate": statistics.mean(
                row["effects"].get(
                    row["all_history_frequency_top1"]
                )
                in SUCCESS_EFFECTS
                for row in selected
            ) if selected else 0.0,
        }
    return result


def gate_vs_ungated_summary(
    rows: Sequence[dict[str, Any]],
    thresholds: Sequence[int] = (20, 30, 40, 60),
) -> dict[str, dict[str, Any]]:
    control_rows = [
        row for row in rows
        if row["route_first"] in row["legal"]
    ]
    by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in control_rows:
        by_game[str(row["game"])].append(row)
    result = {}
    for threshold in thresholds:
        recall_deltas = []
        effect_deltas = []
        per_game = {}
        covered = 0
        total = 0
        for game, game_rows in sorted(by_game.items()):
            gated = [
                row for row in game_rows
                if int(row.get("history_controls") or 0) >= threshold
            ]
            total += len(game_rows)
            covered += len(gated)
            if not gated:
                per_game[game] = {
                    "ungated_transitions": len(game_rows),
                    "gated_transitions": 0,
                    "recall_delta": 0.0,
                    "effect_delta": 0.0,
                }
                continue

            def recall(items):
                return statistics.mean(
                    row["route_first"]
                    in row["all_history_frequency_top3"]
                    for row in items
                )

            def effect(items):
                return statistics.mean(
                    row["effects"].get(
                        row["all_history_frequency_top1"]
                    )
                    in SUCCESS_EFFECTS
                    for row in items
                )

            recall_delta = recall(gated) - recall(game_rows)
            effect_delta = effect(gated) - effect(game_rows)
            recall_deltas.append(recall_delta)
            effect_deltas.append(effect_delta)
            per_game[game] = {
                "ungated_transitions": len(game_rows),
                "gated_transitions": len(gated),
                "recall_delta": recall_delta,
                "effect_delta": effect_delta,
            }
        result[str(threshold)] = {
            "transitions": total,
            "gated_transitions": covered,
            "coverage": covered / total if total else 0.0,
            "games_with_gated_rows": sum(
                row["gated_transitions"] > 0
                for row in per_game.values()
            ),
            "recall_mean_delta": (
                statistics.mean(recall_deltas)
                if recall_deltas
                else 0.0
            ),
            "recall_wins_ties_losses": [
                sum(value > 0 for value in recall_deltas),
                sum(value == 0 for value in recall_deltas),
                sum(value < 0 for value in recall_deltas),
            ],
            "effect_mean_delta": (
                statistics.mean(effect_deltas)
                if effect_deltas
                else 0.0
            ),
            "effect_wins_ties_losses": [
                sum(value > 0 for value in effect_deltas),
                sum(value == 0 for value in effect_deltas),
                sum(value < 0 for value in effect_deltas),
            ],
            "per_game": per_game,
        }
    return result


def _action_input(action: str):
    from arcengine import ActionInput, GameAction

    match = MOUSE_RE.fullmatch(action)
    if match:
        return ActionInput(
            id=GameAction.ACTION6,
            data={
                "y": int(match.group(1)),
                "x": int(match.group(2)),
            },
        )
    model_to_id = {
        action_signature(name): action_id
        for action_id, name in ACTION_NAMES.items()
    }
    model_to_id["UNDO"] = 7
    if action == "RESET":
        return ActionInput(id=GameAction.RESET, data={})
    return ActionInput(
        id=GameAction.from_id(model_to_id[action]),
        data={},
    )


def _render(game: Any) -> list[list[int]]:
    return np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    ).tolist()


def branch_effect(snapshot: Any, action: str) -> str:
    before = _render(snapshot)
    level_before = int(snapshot._score) + 1
    try:
        result = _perform_action_with_timeout(
            snapshot,
            _action_input(action),
            2.0,
        )
        after = _result_grid(result)
        if after is None:
            after = _render(snapshot)
        level_after = int(snapshot._score) + 1
        return str(
            effect_class(
                before,
                np.asarray(after, dtype=np.int16).tolist(),
                level_before=level_before,
                level_after=level_after,
                result={"level_completed": level_after > level_before},
            )["effect"]
        )
    except Exception as exc:
        return f"error:{type(exc).__name__}"


def build_report(dataset: Path = DEFAULT_DATASET) -> dict[str, Any]:
    rows = []
    replay_errors = []
    route_paths = sorted((dataset / "routes").glob("*_route.json"))
    for route_path in route_paths:
        route = json.loads(route_path.read_text(encoding="utf-8"))
        game = _instantiate(route, dataset)
        legal = legal_controls(route)
        actions_by_level = [
            [route_action_name(action) for action in level]
            for level in route.get("actions_by_level") or []
        ]
        all_previous: list[str] = []
        for level_index, current_actions in enumerate(actions_by_level):
            if level_index:
                route_first = current_actions[0] if current_actions else ""
                previous = actions_by_level[level_index - 1]
                memory = memory_actions(
                    previous_actions=previous,
                    all_previous_actions=all_previous,
                    legal=legal,
                    tail_size=30,
                )
                branch_effects = {
                    action: branch_effect(copy.deepcopy(game), action)
                    for action in legal
                }
                random_effects = list(branch_effects.values())
                random_effect_rate = (
                    sum(
                        effect in SUCCESS_EFFECTS
                        for effect in random_effects
                    )
                    / len(random_effects)
                    if random_effects
                    else 0.0
                )
                legal_set = set(legal)
                history_controls = [
                    action
                    for action in all_previous
                    if action in legal_set
                ]
                history_counts = Counter(history_controls)
                row = {
                    "game": route["game_name"],
                    "level": level_index + 1,
                    "route_first": route_first,
                    "legal": legal,
                    "route_first_match": route_first in legal,
                    "history_actions": len(all_previous),
                    "history_controls": len(history_controls),
                    "history_unique_controls": len(history_counts),
                    "history_dominant_share": (
                        max(history_counts.values(), default=0)
                        / len(history_controls)
                        if history_controls
                        else 0.0
                    ),
                    "random_effect_rate": random_effect_rate,
                    "effects": branch_effects,
                }
                for policy, ranked in memory.items():
                    top1 = ranked[0] if ranked else ""
                    row[f"{policy}_top1"] = top1
                    row[f"{policy}_top3"] = ranked[:3]
                    row[f"{policy}_effect"] = branch_effects.get(top1, "")
                rows.append(row)
            try:
                for action in current_actions:
                    _perform_action_with_timeout(
                        game,
                        _action_input(action),
                        2.0,
                    )
                all_previous.extend(current_actions)
            except Exception as exc:
                replay_errors.append(
                    {
                        "game": route["game_name"],
                        "level": level_index + 1,
                        "error": repr(exc),
                    }
                )
                break
    summary = summarize_rows(rows)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "summary": summary,
        "support_gates": support_gate_summary(rows),
        "support_gate_game_comparison": gate_vs_ungated_summary(rows),
        "exploratory_agreement": agreement_summary(rows),
        "transition_rows": rows,
        "decision": {
            "status": "candidate_set_prior_only",
            "reason": (
                "Previous-tail and all-history top1 action matching is weak, "
                "while top3 route recall is materially higher. Do not force "
                "a single remembered action; retain action history as a "
                "compact candidate-set prior pending model evaluation."
            ),
        },
        "per_game": {
            game: summarize_rows(
                [row for row in rows if row["game"] == game]
            )
            for game in sorted({row["game"] for row in rows})
        },
        "replay_errors": replay_errors,
        "claim_boundary": (
            "Verified public-route start states only. Route-first matching and "
            "immediate gameplay change are proxies, not hidden score or "
            "complete-game RHAE."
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
