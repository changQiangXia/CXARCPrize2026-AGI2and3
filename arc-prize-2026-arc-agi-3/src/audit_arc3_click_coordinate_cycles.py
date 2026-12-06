"""Measure repeated MOUSE-coordinate loops inside recorded analysis steps."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS = (
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_startup_hardened_v1" / "artifacts",
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_adaptive_floor_v1" / "artifacts",
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_CLICK_COORDINATE_CYCLES_20261030.json"
MOUSE_RE = re.compile(
    r"MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)",
    re.IGNORECASE,
)
DEFAULT_CAPS = (3, 4, 6, 8, 10)


def _coordinate(action: Any) -> tuple[int, int] | None:
    match = MOUSE_RE.fullmatch(" ".join(str(action or "").split()))
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def audit_run(run_dir: Path) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    games = []
    cap_totals = {
        str(cap): {
            "groups_hit": 0,
            "actions_after_first_exceed": 0,
            "affected_games": 0,
            "groups_with_completion_after_first_exceed": 0,
        }
        for cap in DEFAULT_CAPS
    }
    for path in sorted(run_dir.glob("*_p0_events.jsonl")):
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        groups: dict[int, list[tuple[tuple[int, int], dict[str, Any]]]] = (
            defaultdict(list)
        )
        action_count = 0
        mouse_count = 0
        for row in rows:
            if row.get("type") != "action":
                continue
            action_count += 1
            coordinate = _coordinate(row.get("action_display"))
            if coordinate is not None:
                mouse_count += 1
                groups[int(row.get("analysis_step") or 0)].append(
                    (coordinate, row)
                )
        game_result = {
            "game": path.name.split("-", 1)[0],
            "actions": action_count,
            "mouse_actions": mouse_count,
            "caps": {},
        }
        for cap in DEFAULT_CAPS:
            hit_groups = []
            for step, coordinates in sorted(groups.items()):
                seen: Counter[tuple[int, int]] = Counter()
                hit_index = None
                for index, (coordinate, _row) in enumerate(coordinates):
                    seen[coordinate] += 1
                    if seen[coordinate] == cap + 1:
                        hit_index = index
                        break
                if hit_index is None:
                    continue
                hit_groups.append(
                    {
                        "analysis_step": step,
                        "mouse_actions": len(coordinates),
                        "first_over_cap_position": hit_index + 1,
                        "actions_after_first_exceed": (
                            len(coordinates) - hit_index - 1
                        ),
                        "max_same_coordinate": max(seen.values()),
                        "level_completed_after_first_exceed": any(
                            bool(row.get("level_completed"))
                            for _coordinate, row in coordinates[hit_index + 1 :]
                        ),
                    }
                )
            actions_after = sum(
                group["actions_after_first_exceed"] for group in hit_groups
            )
            game_result["caps"][str(cap)] = {
                "groups_hit": len(hit_groups),
                "actions_after_first_exceed": actions_after,
                "groups": hit_groups,
            }
            cap_totals[str(cap)]["groups_hit"] += len(hit_groups)
            cap_totals[str(cap)]["actions_after_first_exceed"] += actions_after
            cap_totals[str(cap)]["affected_games"] += int(bool(hit_groups))
            cap_totals[str(cap)][
                "groups_with_completion_after_first_exceed"
            ] += sum(
                bool(group["level_completed_after_first_exceed"])
                for group in hit_groups
            )
        games.append(game_result)
    return {
        "run_dir": str(run_dir),
        "summary": {
            "games": len(games),
            "actions": sum(game["actions"] for game in games),
            "mouse_actions": sum(game["mouse_actions"] for game in games),
            "caps": cap_totals,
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
            "Within-analysis-step click-frequency proxy. Legitimate repeated "
            "clicks are possible; the guard is snippet-scoped and can be "
            "continued in the next snippet."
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
