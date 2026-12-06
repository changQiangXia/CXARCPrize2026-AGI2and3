"""Replay the tree direction advisor on existing ten-game dev event logs.

The replay measures trigger opportunity and primitive-action agreement. It
does not claim that the primary model would follow the advisory line.
"""

from __future__ import annotations

import argparse
import collections
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_counterfactual_effect_trees import CounterfactualEffectTreeModel
from src.arc3_tree_direction_advisor import (
    ACTION_TO_ID,
    ENGINE_TO_MODEL_ACTION,
    PRIMITIVE_ORDER,
    _features,
    _numeric_board,
    _recent_actions,
    _recent_effects,
    _visual_repeat,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = (
    ROOT
    / "remote_outputs"
    / "arc3_h87_qwen_advisor_v7"
    / "artifacts"
)
DEFAULT_MODEL = (
    ROOT
    / "models"
    / "arc3_counterfactual_direction_effect_trees_v4.json"
)
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_TREE_DIRECTION_EVENT_REPLAY_20261030.json"
)


def _normalize_action(value: Any) -> str:
    text = " ".join(str(value or "").split()).upper()
    text = ENGINE_TO_MODEL_ACTION.get(text, text)
    return "SPACE" if text in {"INTERACT", "ACTION5"} else text


def _frame(board: Any, level: int) -> dict[str, Any]:
    return {
        "ascii": str(board),
        "level": int(level),
    }


def _entry(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "action": _normalize_action(event.get("action_display")),
        "frame": _frame(event.get("board_ascii", ""), event.get("level", 1)),
        "result": event,
    }


def _changed(event: dict[str, Any]) -> bool:
    return any(
        bool(event.get(name))
        for name in (
            "board_changed",
            "gameplay_changed",
            "level_completed",
            "game_over",
            "run_complete",
            "done",
        )
    )


def _rank(
    model: CounterfactualEffectTreeModel,
    board: np.ndarray,
    history_ids: list[int],
) -> tuple[list[str], dict[str, float], float]:
    actions = list(PRIMITIVE_ORDER)
    matrix = np.asarray(
        [
            _features(board, ACTION_TO_ID[action], history_ids)
            for action in actions
        ],
        dtype=float,
    )
    probabilities = model.predict(matrix)
    scores = {
        action: float(probability)
        for action, probability in zip(actions, probabilities)
    }
    ranked = sorted(
        actions,
        key=lambda action: (-scores[action], actions.index(action)),
    )
    margin = scores[ranked[0]] - scores[ranked[1]]
    return ranked, scores, margin


def _safe_rank(
    ranked: list[str],
    *,
    last_action: str,
    evidence_effects: dict[str, set[str]],
) -> list[str]:
    return [
        action
        for action in ranked
        if action != last_action
        and not (
            evidence_effects.get(action, set())
            & {"noop", "game_over"}
        )
    ][:2]


def replay_game(
    path: Path,
    model: CounterfactualEffectTreeModel,
    thresholds: list[float],
    *,
    batch_boundaries_only: bool = False,
) -> dict[str, Any]:
    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not events or events[0].get("type") != "initial":
        raise RuntimeError(f"missing initial event: {path}")
    initial = events[0]
    action_events = [event for event in events[1:] if event.get("type") == "action"]
    history = [_entry(initial)]
    call_rows = []
    accepted_counts = {threshold: 0 for threshold in thresholds}
    game_calls = {threshold: 0 for threshold in thresholds}
    level_calls = {
        threshold: collections.Counter() for threshold in thresholds
    }
    cache = {threshold: set() for threshold in thresholds}
    advise_calls = 0
    for event_index, event in enumerate(action_events):
        if batch_boundaries_only:
            next_event = (
                action_events[event_index + 1]
                if event_index + 1 < len(action_events)
                else None
            )
            at_boundary = (
                next_event is None
                or next_event.get("analysis_step")
                != event.get("analysis_step")
            )
            if not at_boundary:
                history.append(_entry(event))
                continue
        advise_calls += 1
        level = int(history[-1]["frame"].get("level", 1) or 1)
        current_frame = history[-1]["frame"]
        previous_summary = history[-1].get("result")
        evidence, last_effect = _recent_effects(history)
        evidence_effects: dict[str, set[str]] = {}
        for item in evidence:
            action_name, separator, effect_name = item.partition("=")
            if separator:
                evidence_effects.setdefault(action_name, set()).add(effect_name)
        summary_noop = (
            isinstance(previous_summary, dict)
            and (
                previous_summary.get("board_changed") is False
                or previous_summary.get("gameplay_changed") is False
            )
        )
        repeated = _visual_repeat(history, current_frame)
        triggered = summary_noop or repeated or last_effect == "noop"
        history_actions = _recent_actions(history)
        last_action = history_actions[-1] if history_actions else ""
        history_ids = [
            ACTION_TO_ID[action]
            for action in history_actions
            if action in ACTION_TO_ID
        ]
        board = _numeric_board(str(current_frame["ascii"]))
        ranked, scores, margin = _rank(model, board, history_ids)
        safe = _safe_rank(
            ranked,
            last_action=last_action,
            evidence_effects=evidence_effects,
        )
        actual_action = _normalize_action(event.get("action_display"))
        actual_primitive = actual_action in PRIMITIVE_ORDER
        accepted = {}
        for threshold in thresholds:
            can_accept = triggered and margin >= threshold and bool(safe)
            key = (
                level,
                str(current_frame["ascii"]),
                last_action,
                tuple(evidence),
            )
            if can_accept and key in cache[threshold]:
                accepted[str(threshold)] = True
                accepted_counts[threshold] += 1
                continue
            if not can_accept:
                accepted[str(threshold)] = False
                continue
            if game_calls[threshold] >= 6:
                accepted[str(threshold)] = False
                continue
            if level_calls[threshold][level] >= 2:
                accepted[str(threshold)] = False
                continue
            game_calls[threshold] += 1
            level_calls[threshold][level] += 1
            cache[threshold].add(key)
            accepted_counts[threshold] += 1
            accepted[str(threshold)] = True
        call_rows.append(
            {
                "action_num": event.get("action_num"),
                "level": level,
                "triggered": triggered,
                "summary_noop": summary_noop,
                "visual_repeat": repeated,
                "history_noop": last_effect == "noop",
                "last_action": last_action,
                "actual_action": actual_action,
                "actual_primitive": actual_primitive,
                "actual_changed": _changed(event),
                "ranked": ranked,
                "safe": safe,
                "scores": scores,
                "margin": margin,
                "accepted": accepted,
                "top1_matches_actual": (
                    actual_primitive and ranked[0] == actual_action
                ),
                "top2_matches_actual": (
                    actual_primitive and actual_action in ranked[:2]
                ),
                "safe_top2_matches_actual": (
                    actual_primitive and actual_action in safe
                ),
            }
        )
        history.append(_entry(event))
    triggered_rows = [row for row in call_rows if row["triggered"]]
    primitive_rows = [
        row for row in triggered_rows if row["actual_primitive"]
    ]
    changed_primitive_rows = [
        row for row in primitive_rows if row["actual_changed"]
    ]
    return {
        "game_file": path.name,
        "actions": len(action_events),
        "advise_calls": advise_calls,
        "triggered_calls": len(triggered_rows),
        "summary_noop_calls": sum(row["summary_noop"] for row in triggered_rows),
        "visual_repeat_calls": sum(row["visual_repeat"] for row in triggered_rows),
        "history_noop_calls": sum(row["history_noop"] for row in triggered_rows),
        "actual_primitive_triggered": len(primitive_rows),
        "actual_changed_primitive_triggered": len(changed_primitive_rows),
        "top1_matches_actual_triggered": sum(
            row["top1_matches_actual"] for row in triggered_rows
        ),
        "top2_matches_actual_triggered": sum(
            row["top2_matches_actual"] for row in triggered_rows
        ),
        "safe_top2_matches_actual_triggered": sum(
            row["safe_top2_matches_actual"] for row in triggered_rows
        ),
        "accepted_by_threshold": {
            str(threshold): accepted_counts[threshold]
            for threshold in thresholds
        },
        "trigger_margin_quantiles": (
            {
                "min": min(row["margin"] for row in triggered_rows),
                "p25": float(
                    np.quantile(
                        [row["margin"] for row in triggered_rows],
                        0.25,
                    )
                ),
                "median": statistics.median(
                    row["margin"] for row in triggered_rows
                ),
                "p75": float(
                    np.quantile(
                        [row["margin"] for row in triggered_rows],
                        0.75,
                    )
                ),
                "max": max(row["margin"] for row in triggered_rows),
            }
            if triggered_rows
            else None
        ),
        "triggered_rows": triggered_rows,
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    model = CounterfactualEffectTreeModel.load(args.model)
    paths = sorted(args.events.glob("*_p0_events.jsonl"))
    games = [
        replay_game(
            path,
            model,
            args.thresholds,
            batch_boundaries_only=args.batch_boundaries_only,
        )
        for path in paths
    ]
    action_counts = [game["actions"] for game in games]
    triggered = [game["triggered_calls"] for game in games]
    primitive = [game["actual_primitive_triggered"] for game in games]
    top1 = [game["top1_matches_actual_triggered"] for game in games]
    top2 = [game["top2_matches_actual_triggered"] for game in games]
    accepted = {
        str(threshold): sum(
            game["accepted_by_threshold"][str(threshold)] for game in games
        )
        for threshold in args.thresholds
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "events": str(args.events.resolve()),
        "model": str(args.model.resolve()),
        "thresholds": args.thresholds,
        "summary": {
            "games": len(games),
            "actions": sum(action_counts),
            "advise_calls": sum(game["advise_calls"] for game in games),
            "triggered_calls": sum(triggered),
            "actual_primitive_triggered": sum(primitive),
            "top1_matches_actual_triggered": sum(top1),
            "top2_matches_actual_triggered": sum(top2),
            "top1_agreement_among_primitive_triggered": (
                sum(top1) / sum(primitive) if sum(primitive) else None
            ),
            "top2_agreement_among_primitive_triggered": (
                sum(top2) / sum(primitive) if sum(primitive) else None
            ),
            "accepted_by_threshold": accepted,
            "games_with_any_trigger": sum(value > 0 for value in triggered),
        },
        "games": games,
        "claim_boundary": (
            "The replay uses recorded dev events as a trigger and primitive-"
            "agreement proxy. Event files lack wall-clock timestamps, so the "
            "12-second cooldown is omitted. Agreement with the observed next "
            "action is not proof that advice improves the primary model."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--thresholds",
        type=float,
        nargs="+",
        default=[0.1, 0.15, 0.2, 0.25, 0.3],
    )
    parser.add_argument("--batch-boundaries-only", action="store_true")
    args = parser.parse_args()
    report = run(args)
    print(
        json.dumps(
            {
                "summary": report["summary"],
                "per_game": {
                    game["game_file"]: {
                        "actions": game["actions"],
                        "advise_calls": game["advise_calls"],
                        "triggered": game["triggered_calls"],
                        "primitive": game["actual_primitive_triggered"],
                        "top1": game["top1_matches_actual_triggered"],
                        "top2": game["top2_matches_actual_triggered"],
                        "accepted": game["accepted_by_threshold"],
                        "margins": game["trigger_margin_quantiles"],
                    }
                    for game in report["games"]
                },
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
