"""Measure within-turn exact repeat-state action loops in ARC3 dev logs."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_episodic_controller import grid_digest


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS = (
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_startup_hardened_v1" / "artifacts",
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_adaptive_floor_v1" / "artifacts",
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_REPEAT_STATE_GUARD_EXPOSURE_20261030.json"
)


def _actions(events_path: Path) -> list[dict[str, Any]]:
    return [
        row
        for row in (
            json.loads(line)
            for line in events_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if row.get("type") == "action"
    ]


def audit_run(run_dir: Path) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    games = []
    total_groups = 0
    total_repeated_occurrences = 0
    first_repeat_groups = 0
    potential_tail_actions = 0
    for path in sorted(run_dir.glob("*_p0_events.jsonl")):
        actions = _actions(path)
        groups: dict[int, list[tuple[int, str, str]]] = defaultdict(list)
        previous = None
        for row in actions:
            if previous is not None:
                board = previous.get("board")
                action = " ".join(
                    str(row.get("action_display") or "").split()
                ).upper()
                if board and action:
                    groups[int(row.get("analysis_step") or 0)].append(
                        (
                            int(row.get("level") or 1),
                            grid_digest(board),
                            action,
                        )
                    )
            previous = row
        game_groups = 0
        game_occurrences = 0
        game_first_repeat = 0
        game_tail = 0
        examples = []
        for step, keys in sorted(groups.items()):
            if not keys:
                continue
            game_groups += 1
            seen = set()
            first_repeat_index = None
            for index, key in enumerate(keys):
                if key in seen:
                    game_occurrences += 1
                    if first_repeat_index is None:
                        first_repeat_index = index
                else:
                    seen.add(key)
            if first_repeat_index is not None:
                saved_tail = len(keys) - first_repeat_index - 1
                game_first_repeat += 1
                game_tail += saved_tail
                examples.append(
                    {
                        "analysis_step": step,
                        "batch_actions_visible": len(keys),
                        "first_repeat_position": first_repeat_index + 1,
                        "actions_after_first_repeat": saved_tail,
                    }
                )
        total_groups += game_groups
        total_repeated_occurrences += game_occurrences
        first_repeat_groups += game_first_repeat
        potential_tail_actions += game_tail
        games.append(
            {
                "game": path.name.split("-", 1)[0],
                "actions": len(actions),
                "analysis_step_action_groups": game_groups,
                "repeated_state_action_occurrences": game_occurrences,
                "groups_with_first_repeat": game_first_repeat,
                "actions_after_first_repeat": game_tail,
                "examples": examples,
            }
        )
    return {
        "run_dir": str(run_dir),
        "summary": {
            "games": len(games),
            "actions": sum(game["actions"] for game in games),
            "analysis_step_action_groups": total_groups,
            "repeated_state_action_occurrences": total_repeated_occurrences,
            "groups_with_first_repeat": first_repeat_groups,
            "actions_after_first_repeat": potential_tail_actions,
            "affected_games": sum(
                game["groups_with_first_repeat"] > 0 for game in games
            ),
        },
        "per_game": games,
    }


def build_report(
    run_dirs: tuple[Path, ...] = DEFAULT_RUNS,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "runs": {
            run_dir.parent.name: audit_run(run_dir) for run_dir in run_dirs
        },
        "claim_boundary": (
            "Within-analysis-step proxy from recorded action events. One "
            "analysis step can contain more than one Python snippet, so the "
            "tail count is an upper bound on actions the per-snippet guard "
            "could prevent."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report(output=args.output)
    print(
        json.dumps(
            {
                name: run["summary"]
                for name, run in report["runs"].items()
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
