"""Audit exact replay of recorded ARC3 action streams on public engines."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import warnings
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = ROOT / "remote_outputs" / "safe_noprog_stage0_v3"
DEFAULT_ENVIRONMENTS = ROOT / "input" / "environment_files"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_WINNER_REPLAY_AUDIT.json"
AUDIT_RECORDED_AT = "2026-10-26T04:58:00Z"

_MOUSE_RE = re.compile(
    r"MOUSE\(row=(?P<row>\d+),\s*col=(?P<col>\d+)\)",
    re.IGNORECASE,
)


def _sha256_grid(grid: list[list[int]]) -> str:
    payload = json.dumps(
        grid,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _event_action(event: dict[str, Any]) -> tuple[str, dict[str, int]]:
    name = str(event.get("action_name") or "").strip().upper()
    if not name:
        raise ValueError("action event is missing action_name")
    data: dict[str, int] = {}
    if name == "ACTION6":
        match = _MOUSE_RE.search(str(event.get("action_display") or ""))
        if match is None:
            raise ValueError("MOUSE event has no row/col display")
        data = {
            "y": int(match.group("row")),
            "x": int(match.group("col")),
        }
    return name, data


def _successful_segments(
    actions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    segment_start = 0
    current_level = int(actions[0].get("level") or 1) if actions else 1
    for index, event in enumerate(actions):
        event_level = int(event.get("level") or current_level)
        if event_level != current_level and not event.get("level_completed"):
            current_level = event_level
            segment_start = index
        if event.get("level_completed"):
            segment = actions[segment_start : index + 1]
            segments.append(
                {
                    "level_before": current_level,
                    "level_after": current_level + 1,
                    "actions": len(segment),
                    "start_action_num": int(
                        segment[0].get("action_num") or index + 1
                    ),
                    "end_action_num": int(
                        event.get("action_num") or index + 1
                    ),
                    "last_action": event.get("action_display")
                    or event.get("action_name"),
                    "final_board_sha256": _sha256_grid(
                        event.get("board") or []
                    ),
                }
            )
            current_level = current_level + 1
            segment_start = index + 1
    return segments


def replay_game(
    path: Path,
    *,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    """Replay one event file and compare every settled frame."""

    from arc_agi import Arcade, OperationMode
    from arcengine import GameAction

    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    actions = [event for event in events if event.get("type") == "action"]
    initial = next(
        (event for event in events if event.get("type") == "initial"),
        None,
    )
    if not actions:
        return {
            "game_file": path.name,
            "actions": 0,
            "ok": False,
            "error": "no_action_events",
        }

    game_id = str(
        actions[0].get("game_id")
        or path.name.split("_p", 1)[0]
    )
    warnings.simplefilter("ignore")
    logging.disable(logging.INFO)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environments_dir),
    )
    scorecard = arcade.open_scorecard()
    errors: list[dict[str, Any]] = []
    replayed = 0
    try:
        environment = arcade.make(game_id, scorecard_id=scorecard)
        frame = environment.reset()
        if (
            initial is not None
            and frame.frame[-1].tolist() != initial.get("board")
        ):
            errors.append(
                {
                    "position": 0,
                    "kind": "initial_board_mismatch",
                }
            )
        for position, event in enumerate(actions, start=1):
            action_name, data = _event_action(event)
            try:
                action = GameAction.from_name(action_name)
                frame = environment.step(action, data=data)
            except Exception as exc:
                errors.append(
                    {
                        "position": position,
                        "kind": "step_exception",
                        "error": repr(exc),
                    }
                )
                break
            replayed = position
            board = frame.frame[-1].tolist()
            expected_board = event.get("board")
            if board != expected_board:
                changed = None
                if (
                    isinstance(expected_board, list)
                    and len(board) == len(expected_board)
                ):
                    changed = sum(
                        left != right
                        for row_a, row_b in zip(board, expected_board)
                        for left, right in zip(row_a, row_b)
                    )
                errors.append(
                    {
                        "position": position,
                        "action_num": event.get("action_num"),
                        "kind": "board_mismatch",
                        "changed_cells": changed,
                    }
                )
                break
            actual_levels = int(frame.levels_completed)
            expected_levels = int(event.get("score") or 0)
            if actual_levels != expected_levels:
                errors.append(
                    {
                        "position": position,
                        "action_num": event.get("action_num"),
                        "kind": "level_score_mismatch",
                        "actual": actual_levels,
                        "expected": expected_levels,
                    }
                )
                break
            expected_state = str(event.get("state") or "")
            if frame.state.name != expected_state:
                errors.append(
                    {
                        "position": position,
                        "action_num": event.get("action_num"),
                        "kind": "state_mismatch",
                        "actual": frame.state.name,
                        "expected": expected_state,
                    }
                )
                break
        final_board = frame.frame[-1].tolist()
        final_levels = int(frame.levels_completed)
        final_state = frame.state.name
    finally:
        arcade.close_scorecard(scorecard)

    segments = _successful_segments(actions)
    return {
        "game_file": path.name,
        "game_id": game_id,
        "actions": len(actions),
        "actions_replayed": replayed,
        "level_completion_events": sum(
            bool(event.get("level_completed")) for event in actions
        ),
        "successful_segments": segments,
        "final_levels_completed": final_levels,
        "final_state": final_state,
        "final_board_sha256": _sha256_grid(final_board),
        "errors": errors,
        "ok": not errors and replayed == len(actions),
    }


def audit(
    run_dir: Path = DEFAULT_RUN_DIR,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    paths = sorted((run_dir / "artifacts").glob("*_p0_events.jsonl"))
    if not paths:
        raise FileNotFoundError(f"no event streams under {run_dir}")
    games = [
        replay_game(path, environments_dir=environments_dir)
        for path in paths
    ]
    effects = Counter()
    for game in games:
        effects["actions"] += int(game.get("actions") or 0)
        effects["actions_replayed"] += int(
            game.get("actions_replayed") or 0
        )
        effects["level_completions"] += int(
            game.get("level_completion_events") or 0
        )
    return {
        "schema_version": 1,
        "created_at": AUDIT_RECORDED_AT,
        "run_dir": str(run_dir.resolve()),
        "environments_dir": str(environments_dir.resolve()),
        "games_found": len(games),
        "games_exact": sum(bool(game.get("ok")) for game in games),
        **dict(effects),
        "successful_segments": sum(
            len(game.get("successful_segments") or [])
            for game in games
        ),
        "rules": {
            "second_run_max_aggregation_confirmed": False,
            "reason": (
                "The archived official-rule audit confirms daily submission "
                "limits and host-calculated scores but does not explicitly "
                "establish a second-run maximum aggregation contract."
            ),
        },
        "eligible_to_integrate": False,
        "games": games,
        "ok": (
            bool(games)
            and all(bool(game.get("ok")) for game in games)
        ),
        "claim_boundary": (
            "This proves deterministic replay of recorded public transitions. "
            "It does not prove that a second run is allowed to replace or "
            "increase a scorecard result."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument(
        "--environments-dir",
        type=Path,
        default=DEFAULT_ENVIRONMENTS,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.run_dir, args.environments_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
