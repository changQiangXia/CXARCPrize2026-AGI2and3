"""Audit replay of the final successful suffix of each completed level."""

from __future__ import annotations

import argparse
import json
import logging
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.audit_arc3_winner_replay import _event_action


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = (
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_adaptive_floor_v1"
)
DEFAULT_ENVIRONMENTS = ROOT / "input" / "environment_files"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_WINNER_SUFFIX_REPLAY_AUDIT.json"


@dataclass(frozen=True)
class SuffixSegment:
    level_before: int
    actions: tuple[dict[str, Any], ...]
    discarded_prefix_actions: int


def load_actions(path: Path) -> list[dict[str, Any]]:
    return [
        payload
        for payload in (
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if payload.get("type") == "action"
    ]


def extract_completed_level_suffixes(
    actions: list[dict[str, Any]],
) -> list[SuffixSegment]:
    """Keep only actions after the final RESET of each completed level."""

    segments: list[SuffixSegment] = []
    current: list[dict[str, Any]] = []
    current_level = int(actions[0].get("level") or 1) if actions else 1
    discarded = 0
    for event in actions:
        event_level = int(event.get("level") or current_level)
        if event_level > current_level and not event.get("level_completed"):
            current_level = event_level
            current = []
            discarded = 0
        name = str(event.get("action_name") or "").strip().upper()
        if name == "RESET":
            discarded += len(current) + 1
            current = []
            continue
        current.append(event)
        if event.get("level_completed"):
            segments.append(
                SuffixSegment(
                    level_before=current_level,
                    actions=tuple(current),
                    discarded_prefix_actions=discarded,
                )
            )
            current_level = event_level
            discarded = 0
            current = []
    if (
        current
        and actions
        and bool(actions[-1].get("run_complete"))
    ):
        segments.append(
            SuffixSegment(
                level_before=current_level,
                actions=tuple(current),
                discarded_prefix_actions=discarded,
            )
        )
    return segments


def _replay(environment: Any, actions: list[dict[str, Any]]) -> Any:
    from arcengine import GameAction

    frame = environment.reset()
    for event in actions:
        name, data = _event_action(event)
        frame = environment.step(
            GameAction.from_name(name),
            data=data,
        )
    return frame


def _environment_runs(
    scorecard: Any,
    game_id: str,
) -> dict[str, Any] | None:
    for environment in scorecard.environments:
        if environment.id.startswith(game_id):
            return {
                "environment_id": environment.id,
                "aggregate_score": environment.score,
                "aggregate_levels": environment.levels_completed,
                "aggregate_actions": environment.actions,
                "runs": [
                    {
                        "score": run.score,
                        "levels": run.levels_completed,
                        "actions": run.actions,
                        "state": run.state.name if run.state else None,
                        "level_actions": run.level_actions,
                    }
                    for run in environment.runs
                ],
            }
    return None


def replay_game(
    path: Path,
    *,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    from arc_agi import Arcade, OperationMode

    actions = load_actions(path)
    if not actions:
        return {
            "game_file": path.name,
            "eligible": False,
            "reason": "no_action_events",
        }
    game_id = str(
        actions[0].get("game_id") or path.name.split("_p", 1)[0]
    )
    segments = extract_completed_level_suffixes(actions)
    replay_actions = [
        event for segment in segments for event in segment.actions
    ]
    total_resets = sum(
        str(event.get("action_name") or "").strip().upper() == "RESET"
        for event in actions
    )
    eligible = (
        bool(segments)
        and total_resets > 0
        and len(replay_actions) < len(actions)
    )
    base = {
        "game_file": path.name,
        "game_id": game_id,
        "original_actions": len(actions),
        "completed_level_segments": len(segments),
        "reset_actions": total_resets,
        "trimmed_actions": len(replay_actions),
        "saved_actions": len(actions) - len(replay_actions),
        "discarded_prefix_actions": sum(
            segment.discarded_prefix_actions for segment in segments
        ),
        "eligible": eligible,
    }
    if not eligible:
        return {
            **base,
            "reason": "no_reset_before_completed_level_suffix",
        }

    warnings.simplefilter("ignore")
    logging.disable(logging.INFO)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environments_dir),
    )
    scorecard_id = arcade.open_scorecard()
    board_mismatches: list[dict[str, Any]] = []
    try:
        original_environment = arcade.make(
            game_id,
            scorecard_id=scorecard_id,
        )
        if original_environment is None:
            raise RuntimeError(f"failed to create original environment {game_id}")
        original_frame = _replay(original_environment, actions)

        replay_environment = arcade.make(
            game_id,
            scorecard_id=scorecard_id,
        )
        if replay_environment is None:
            raise RuntimeError(f"failed to create replay environment {game_id}")
        replay_frame = replay_environment.reset()
        from arcengine import GameAction

        for position, event in enumerate(replay_actions, start=1):
            name, data = _event_action(event)
            replay_frame = replay_environment.step(
                GameAction.from_name(name),
                data=data,
            )
            board = replay_frame.frame[-1].tolist()
            if board != event.get("board"):
                board_mismatches.append(
                    {
                        "position": position,
                        "source_action_num": event.get("action_num"),
                        "source_level": event.get("level"),
                    }
                )
                break
        closed = arcade.close_scorecard(scorecard_id)
        runs = _environment_runs(closed, game_id) if closed else None
    finally:
        logging.disable(logging.NOTSET)

    if runs is None:
        raise RuntimeError(f"scorecard has no environment for {game_id}")
    positive_runs = [
        run for run in runs["runs"] if run["actions"] > 0
    ]
    replay_runs = [
        run for run in positive_runs if run["actions"] == len(replay_actions)
    ]
    original_runs = [
        run for run in positive_runs if run not in replay_runs
    ]
    original_score = max(
        (run["score"] for run in original_runs),
        default=0.0,
    )
    replay_score = max(
        (
            run["score"]
            for run in replay_runs
        ),
        default=0.0,
    )
    return {
        **base,
        "ok": (
            not board_mismatches
            and replay_frame.levels_completed == original_frame.levels_completed
            and runs["aggregate_score"] >= original_score
        ),
        "board_mismatches": board_mismatches,
        "original_end_levels": original_frame.levels_completed,
        "replay_end_levels": replay_frame.levels_completed,
        "original_end_state": original_frame.state.name,
        "replay_end_state": replay_frame.state.name,
        "original_run_score": original_score,
        "suffix_replay_score": replay_score,
        "score_delta": runs["aggregate_score"] - original_score,
        "scorecard": runs,
    }


def audit(
    run_dir: Path = DEFAULT_RUN_DIR,
    *,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    paths = sorted((run_dir / "artifacts").glob("*_p0_events.jsonl"))
    games = [
        replay_game(path, environments_dir=environments_dir)
        for path in paths
    ]
    eligible = [game for game in games if game.get("eligible")]
    return {
        "schema_version": 1,
        "run_dir": str(run_dir.resolve()),
        "environments_dir": str(environments_dir.resolve()),
        "games_found": len(games),
        "eligible_games": len(eligible),
        "ok_games": sum(bool(game.get("ok")) for game in eligible),
        "original_actions": sum(
            int(game.get("original_actions") or 0) for game in eligible
        ),
        "trimmed_actions": sum(
            int(game.get("trimmed_actions") or 0) for game in eligible
        ),
        "saved_actions": sum(
            int(game.get("saved_actions") or 0) for game in eligible
        ),
        "positive_score_gains": sum(
            float(game.get("score_delta") or 0.0) > 0 for game in eligible
        ),
        "total_score_gain": sum(
            float(game.get("score_delta") or 0.0) for game in eligible
        ),
        "max_score_gain": max(
            (float(game.get("score_delta") or 0.0) for game in eligible),
            default=0.0,
        ),
        "games": games,
        "ok": all(bool(game.get("ok")) for game in eligible),
        "claim_boundary": (
            "Exact public-engine replay on recorded action suffixes plus the "
            "arc_agi EnvironmentScoreList max-run contract. This does not "
            "estimate hidden-game score gain."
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
    report = audit(
        args.run_dir,
        environments_dir=args.environments_dir,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
