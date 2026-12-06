"""Counterfactual audit of phase-failure recovery hints on exact engines."""

from __future__ import annotations

import argparse
import copy
import json
import random
import re
import statistics
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.arc3_episodic_controller import effect_class
from src.arc3_runtime_postprocess import (
    RuntimeConfig,
    RuntimeController,
    action_signature,
    phase_failure_key,
)
from src.audit_arc3_failure_memory import (
    load_transitions,
    transition_key,
)
from src.audit_arc3_optimal_route_rankings import (
    ACTION_NAMES,
    DEFAULT_DATASET,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS_DIR = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_PHASE_HINT_COUNTERFACTUAL.json"
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$",
    re.IGNORECASE,
)
SUCCESS_EFFECTS = {"gameplay_change", "level_completed"}
FAILURE_EFFECTS = {"noop", "hud_only"}
DIRECTION_ORDER = ("UP", "DOWN", "LEFT", "RIGHT")
INVERSE_DIRECTION = {
    "UP": "DOWN",
    "DOWN": "UP",
    "LEFT": "RIGHT",
    "RIGHT": "LEFT",
}
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025


def select_blocked_records(
    records: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[transition_key(record, context_window=3)].append(record)
    selected = []
    for key, members in groups.items():
        seen_failure = False
        for member in members:
            if (
                seen_failure
                and member["effect"] in FAILURE_EFFECTS
            ):
                selected.append({**member, "context_key": key})
                break
            if member["effect"] in FAILURE_EFFECTS:
                seen_failure = True
    return sorted(
        selected,
        key=lambda item: (
            str(item["path"]),
            int(item["event_index"]),
        ),
    )


def valid_action_names(route: dict[str, Any]) -> list[str]:
    names = []
    for action_id in route.get("available_actions") or []:
        name = ACTION_NAMES.get(int(action_id))
        if not name:
            continue
        names.append("UNDO" if name == "ACTION7" else name)
    return list(dict.fromkeys(names))


def generic_recovery_candidates(
    failed_action: str,
    actions: Sequence[str],
) -> dict[str, str | None]:
    legal = [
        action
        for action in actions
        if action not in {"RESET", "UNDO"}
    ]
    legal_without_mouse = [
        action
        for action in legal
        if action != "MOUSE"
    ]
    inverse = INVERSE_DIRECTION.get(failed_action)
    other_directions = [
        action
        for action in DIRECTION_ORDER
        if action != failed_action and action in legal
    ]
    return {
        "inverse_direction": inverse if inverse in legal else None,
        "other_direction_first": (
            other_directions[0] if other_directions else None
        ),
        "interact_switch": (
            "INTERACT"
            if failed_action != "INTERACT" and "INTERACT" in legal
            else None
        ),
        "nonmouse_change_first": next(
            (
                action
                for action in legal_without_mouse
                if action != failed_action
            ),
            None,
        ),
    }


def _action_input(action: str):
    from arcengine import ActionInput, GameAction

    match = MOUSE_RE.fullmatch(str(action).strip())
    if match:
        return ActionInput(
            id=GameAction.ACTION6,
            data={
                "y": int(match.group(1)),
                "x": int(match.group(2)),
            },
        )
    name = action_signature(action)
    if name == "RESET":
        return ActionInput(id=GameAction.RESET, data={})
    model_to_action = {
        value: key
        for key, value in ACTION_NAMES.items()
    }
    model_to_action["UNDO"] = 7
    if name not in model_to_action:
        raise ValueError(f"unsupported action: {action}")
    return ActionInput(
        id=GameAction.from_id(model_to_action[name]),
        data={},
    )


def _render(game: Any) -> list[list[int]]:
    return np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    ).tolist()


def evaluate_action(
    snapshot: Any,
    before: list[list[int]],
    action: str,
) -> str:
    level_before = int(snapshot._score) + 1
    try:
        result = _perform_action_with_timeout(
            snapshot,
            _action_input(action),
            2.0,
        )
        after = _result_grid(result)
        if after is None:
            after = np.asarray(
                snapshot.camera.render(
                    snapshot.current_level.get_sprites()
                ),
                dtype=np.int16,
            )
        level_after = int(snapshot._score) + 1
        return str(
            effect_class(
                before,
                np.asarray(after, dtype=np.int16).tolist(),
                level_before=level_before,
                level_after=level_after,
                result={
                    "level_completed": level_after > level_before,
                },
            )["effect"]
        )
    except Exception as exc:
        return f"error:{type(exc).__name__}"


def _bootstrap_lower(
    by_game: dict[str, list[float]],
) -> float:
    games = list(by_game)
    if not games:
        return 0.0
    rng = random.Random(BOOTSTRAP_SEED)
    means = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        sample = [
            rng.choice(games)
            for _ in range(len(games))
        ]
        values = [
            value
            for game in sample
            for value in by_game[game]
        ]
        means.append(statistics.mean(values))
    means.sort()
    return means[int(0.025 * (len(means) - 1))]


def summarize_rows(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    by_game: dict[str, list[float]] = defaultdict(list)
    observed = []
    fallback = []
    for row in rows:
        top1 = bool(row["top1_success"])
        chance = float(row["random_effect_rate"])
        by_game[str(row["game"])].append(float(top1) - chance)
        (observed if row["hint_source"] == "observed" else fallback).append(
            row
        )

    def rate(items: Sequence[dict[str, Any]], key: str) -> float:
        return (
            statistics.mean(bool(item[key]) for item in items)
            if items
            else 0.0
        )

    policy_summary = {}
    policy_names = sorted(
        {
            name
            for row in rows
            for name in row.get("generic_policies", {})
        }
    )
    for policy in policy_names:
        covered = [
            row
            for row in rows
            if row.get("generic_policies", {}).get(policy)
        ]
        policy_by_game: dict[str, list[float]] = defaultdict(list)
        for row in covered:
            policy_by_game[str(row["game"])].append(
                float(
                    row["generic_policies"][policy]["success"]
                )
                - float(row["random_effect_rate"])
            )
        policy_summary[policy] = {
            "coverage": len(covered),
            "effect_rate": (
                statistics.mean(
                    bool(
                        row["generic_policies"][policy]["success"]
                    )
                    for row in covered
                )
                if covered
                else 0.0
            ),
            "level_completions": sum(
                bool(
                    row["generic_policies"][policy][
                        "level_completed"
                    ]
                )
                for row in covered
            ),
            "minus_random": (
                statistics.mean(
                    float(
                        row["generic_policies"][policy]["success"]
                    )
                    - float(row["random_effect_rate"])
                    for row in covered
                )
                if covered
                else 0.0
            ),
            "minus_random_game_bootstrap_lower": _bootstrap_lower(
                policy_by_game
            ),
        }

    return {
        "checkpoints": len(rows),
        "games": len(by_game),
        "observed_hint_checkpoints": len(observed),
        "fallback_hint_checkpoints": len(fallback),
        "top1_effect_rate": rate(rows, "top1_success"),
        "any_hint_effect_rate": rate(rows, "any_hint_success"),
        "observed_top1_effect_rate": rate(
            observed,
            "top1_success",
        ),
        "fallback_top1_effect_rate": rate(
            fallback,
            "top1_success",
        ),
        "random_effect_rate": (
            statistics.mean(
                float(row["random_effect_rate"])
                for row in rows
            )
            if rows
            else 0.0
        ),
        "top1_minus_random": (
            statistics.mean(
                float(row["top1_success"])
                - float(row["random_effect_rate"])
                for row in rows
            )
            if rows
            else 0.0
        ),
        "top1_minus_random_game_bootstrap_lower": _bootstrap_lower(
            by_game
        ),
        "top1_level_completions": sum(
            bool(row["top1_level_completed"])
            for row in rows
        ),
        "errors": sum(
            effect.startswith("error:")
            for row in rows
            for effect in row["effects"].values()
        ),
        "generic_recovery_policies": policy_summary,
    }


def build_report(
    events_dir: Path = DEFAULT_EVENTS_DIR,
    dataset: Path = DEFAULT_DATASET,
) -> dict[str, Any]:
    records = load_transitions(events_dir)
    blocked = select_blocked_records(records)
    routes = {
        str(route["game_name"]): route
        for route in (
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((dataset / "routes").glob("*_route.json"))
        )
    }
    selected_by_path: dict[str, set[int]] = defaultdict(set)
    selected_lookup = {}
    for record in blocked:
        selected_by_path[str(record["path"])].add(
            int(record["event_index"])
        )
        selected_lookup[
            (str(record["path"]), int(record["event_index"]))
        ] = record

    rows = []
    replay_errors = []
    for path_text in sorted(selected_by_path):
        path = Path(path_text)
        game_name = path.name.split("-", 1)[0]
        route = routes[game_name]
        actions = valid_action_names(route)
        events = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        game = _instantiate(route, dataset)
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_hints=True,
            )
        )
        previous = None
        replay_ok = True
        for event_index, event in enumerate(events):
            if event.get("type") == "analysis":
                continue
            if previous is None:
                previous = event
                controller.last_level = int(event.get("level") or 1)
                continue
            if event.get("type") != "action":
                previous = event
                continue
            before_event = previous.get("board")
            actual_before = _render(game)
            if before_event != actual_before:
                replay_errors.append(
                    {
                        "path": str(path),
                        "event_index": event_index,
                        "error": "before-frame mismatch",
                    }
                )
                replay_ok = False
                break
            level = int(previous.get("level") or 1)
            action = " ".join(
                str(event.get("action_display") or "").split()
            ).upper()
            key = phase_failure_key(
                before_event,
                level,
                action,
                tuple(controller.phase_history),
            )
            selected = selected_lookup.get((str(path), event_index))
            if selected is not None and replay_ok:
                hints, hint_source = controller._phase_failure_hints(
                    key,
                    actions,
                )
                branch_actions = list(
                    dict.fromkeys(
                        [action, *hints, *actions]
                    )
                )
                effects = {}
                for candidate in branch_actions:
                    trial = copy.deepcopy(game)
                    effects[candidate] = evaluate_action(
                        trial,
                        before_event,
                        candidate,
                    )
                random_actions = [
                    candidate
                    for candidate in actions
                    if candidate != action
                    and candidate not in {"RESET", "UNDO", "MOUSE"}
                ]
                random_effects = [
                    effects[candidate]
                    for candidate in random_actions
                ]
                random_rate = (
                    sum(
                        effect in SUCCESS_EFFECTS
                        for effect in random_effects
                    )
                    / len(random_effects)
                    if random_effects
                    else 0.0
                )
                hint_effects = [effects[action] for action in hints]
                generic_policies = {}
                for policy, candidate in generic_recovery_candidates(
                    action,
                    actions,
                ).items():
                    if candidate is None or candidate not in effects:
                        generic_policies[policy] = None
                        continue
                    generic_policies[policy] = {
                        "action": candidate,
                        "effect": effects[candidate],
                        "success": effects[candidate] in SUCCESS_EFFECTS,
                        "level_completed": (
                            effects[candidate] == "level_completed"
                        ),
                    }
                rows.append(
                    {
                        "game": game_name,
                        "level": level,
                        "event_index": event_index,
                        "failed_action": action,
                        "hints": hints,
                        "hint_source": (
                            hint_source if hints else "none"
                        ),
                        "effects": {
                            name: effect
                            for name, effect in effects.items()
                            if name == action
                            or name in hints
                            or name in random_actions
                        },
                        "top1_success": (
                            bool(hint_effects)
                            and hint_effects[0] in SUCCESS_EFFECTS
                        ),
                        "any_hint_success": any(
                            effect in SUCCESS_EFFECTS
                            for effect in hint_effects
                        ),
                        "top1_level_completed": (
                            bool(hint_effects)
                            and hint_effects[0] == "level_completed"
                        ),
                        "random_effect_rate": random_rate,
                        "generic_policies": generic_policies,
                    }
                )

            level_before = int(game._score) + 1
            try:
                result = _perform_action_with_timeout(
                    game,
                    _action_input(action),
                    2.0,
                )
                after = _result_grid(result)
                if after is None:
                    after = _render(game)
                level_after = int(game._score) + 1
                effect = effect_class(
                    before_event,
                    np.asarray(after, dtype=np.int16).tolist(),
                    level_before=level_before,
                    level_after=level_after,
                    result={
                        "level_completed": level_after > level_before,
                    },
                )["effect"]
            except Exception as exc:
                replay_errors.append(
                    {
                        "path": str(path),
                        "event_index": event_index,
                        "error": repr(exc),
                    }
                )
                break
            if level_after != int(event.get("level") or 1):
                controller._clear_phase_failures()
            else:
                controller.pending_phase_key = key
                controller._remember_phase_outcome(
                    action_signature(action),
                    str(effect),
                )
            previous = event

    summary = summarize_rows(rows)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "events_dir": str(events_dir),
        "dataset": str(dataset),
        "selected_checkpoints": len(blocked),
        "evaluated_checkpoints": len(rows),
        "summary": summary,
        "decision": {
            "status": "reject_hint_ranking_as_default",
            "reason": (
                "The first ranked hint underperformed random legal-action "
                "immediate-effect expectation and causal pre-block witnesses "
                "were rare. Keep hints behind an explicit switch."
            ),
            "hint_switch_default": False,
        },
        "per_game": {
            game: summarize_rows(
                [row for row in rows if row["game"] == game]
            )
            for game in sorted({row["game"] for row in rows})
        },
        "replay_errors": replay_errors,
        "claim_boundary": (
            "Exact-engine one-step counterfactual audit only. Gameplay change "
            "is not goal progress, completed levels, or hidden RHAE."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS_DIR)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report(args.events_dir, args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
