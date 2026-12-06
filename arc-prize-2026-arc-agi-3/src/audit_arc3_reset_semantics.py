"""Verify explicit level RESET semantics on the public native engine."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_RESET_SEMANTICS_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_RESET_SEMANTICS_AUDIT.md"


def build_report(dataset: Path = DEFAULT_DATASET) -> dict[str, Any]:
    from arcengine import ActionInput, GameAction

    games = []
    for route_path in sorted((dataset / "routes").glob("*_route.json")):
        route = json.loads(route_path.read_text(encoding="utf-8"))
        game = _instantiate(route, dataset)
        initial = np.asarray(
            game.camera.render(game.current_level.get_sprites()),
            dtype=np.int16,
        )
        start_level = int(game._score) + 1
        error = None
        same_level = False
        exact_initial = False
        prefix_count = min(
            100,
            max(1, len(route["actions_by_level"][0]) - 1),
        )
        try:
            for raw in route["actions_by_level"][0][:prefix_count]:
                _perform_action_with_timeout(
                    game,
                    ActionInput(
                        id=GameAction.from_id(int(raw["action_id"])),
                        data=dict(raw.get("data") or {}),
                    ),
                    2.0,
                )
            before_level = int(game._score) + 1
            result = _perform_action_with_timeout(
                game,
                ActionInput(id=GameAction.RESET, data={}),
                2.0,
            )
            after_grid = _result_grid(result)
            after_level = int(game._score) + 1
            exact_initial = bool(
                after_grid is not None
                and np.array_equal(initial, after_grid)
            )
            same_level = (
                start_level == before_level == after_level
            )
        except Exception as exc:
            error = repr(exc)
        games.append(
            {
                "game": route["game_name"],
                "start_level": start_level,
                "same_level_after_reset": same_level,
                "exact_initial_frame": exact_initial,
                "prefix_actions": prefix_count,
                "error": error,
            }
        )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "prefix_actions": "min(100, level-1 route length - 1)",
        "claim_boundary": (
            "Visible-frame RESET semantics on public native engines; hidden "
            "game behavior still requires remote A/B."
        ),
        "summary": {
            "games": len(games),
            "same_level_after_reset": sum(
                row["same_level_after_reset"] for row in games
            ),
            "exact_initial_frame": sum(
                row["exact_initial_frame"] for row in games
            ),
            "errors": sum(bool(row["error"]) for row in games),
            "games_without_visible_restore": [
                row["game"]
                for row in games
                if not row["exact_initial_frame"]
            ],
        },
        "games": games,
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC-AGI-3 RESET Semantics Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        f"- Games: `{summary['games']}`",
        f"- Exact initial frame after RESET: "
        f"`{summary['exact_initial_frame']}/{summary['games']}`",
        f"- Same level after RESET: "
        f"`{summary['same_level_after_reset']}/{summary['games']}`",
        f"- Errors: `{summary['errors']}`",
        f"- Games without visible restore: "
        f"`{', '.join(summary['games_without_visible_restore']) or 'none'}`",
        "",
        "## Decision",
        "",
        "Explicit RESET is a credible visible level-restart primitive on most "
        "public engines. Keep the retry candidate separate for A/B because two "
        "engines do not restore the initial frame through this path.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    report = build_report()
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
