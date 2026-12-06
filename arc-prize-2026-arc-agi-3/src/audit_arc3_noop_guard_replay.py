"""Counterfactual exact-state no-op guard replay over recorded game events."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(\d+)\s*,\s*(?:COL\s*=\s*)?(\d+)\s*\)$",
    re.IGNORECASE,
)


def _action_signature(value: Any) -> str:
    text = " ".join(str(value or "").split()).upper()
    match = MOUSE_RE.match(text)
    if match:
        return f"MOUSE({match.group(1)},{match.group(2)})"
    return text


def _state_hash(board: list[list[int]], *, border: int = 0) -> str:
    rows = len(board)
    cols = len(board[0]) if rows else 0
    if border > 0 and rows > 2 * border and cols > 2 * border:
        core = tuple(
            tuple(row[border : cols - border])
            for row in board[border : rows - border]
        )
    else:
        core = tuple(tuple(row) for row in board)
    return hashlib.sha1(repr(core).encode("utf-8")).hexdigest()


def _interior_changed(
    before: list[list[int]] | None,
    after: list[list[int]] | None,
    *,
    border: int = 4,
) -> bool:
    if before is None or after is None or border <= 0:
        return before != after
    rows = len(before)
    cols = len(before[0]) if rows else 0
    if rows != len(after) or any(len(row) != cols for row in after):
        return True
    if rows <= 2 * border or cols <= 2 * border:
        return before != after
    for row_index in range(border, rows - border):
        if (
            before[row_index][border : cols - border]
            != after[row_index][border : cols - border]
        ):
            return True
    return False


def audit_events(
    path: Path,
    *,
    state_border: int = 0,
    noop_border: int = 4,
) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    parse_errors = 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                parse_errors += 1
                continue
            if isinstance(payload, dict):
                events.append(payload)

    previous_board: list[list[int]] | None = None
    previous_level: Any = None
    noop_keys: set[tuple[Any, str, str]] = set()
    actual_noops: list[dict[str, Any]] = []
    repeats: list[dict[str, Any]] = []
    later_success_conflicts: list[dict[str, Any]] = []
    run_key: tuple[Any, str, str] | None = None
    run_repeat_count = 0
    repeat_runs: list[dict[str, Any]] = []

    def finish_run() -> None:
        nonlocal run_key, run_repeat_count
        if run_key is not None and run_repeat_count > 0:
            repeat_runs.append(
                {
                    "key": run_key,
                    "repeats": run_repeat_count,
                    "potential_blocks": math.ceil(run_repeat_count / 2),
                    "maximum_overrides": run_repeat_count // 2,
                }
            )
        run_key = None
        run_repeat_count = 0

    for event in events:
        board = event.get("board")
        level = event.get("level")
        action = _action_signature(event.get("action_display"))
        if (
            not isinstance(board, list)
            or not action
            or action == "RESET"
            or previous_board is None
        ):
            previous_board = board if isinstance(board, list) else previous_board
            previous_level = level
            continue

        state_hash = _state_hash(previous_board, border=state_border)
        key = (previous_level, state_hash, action)
        changed = _interior_changed(
            previous_board,
            board,
            border=noop_border,
        )
        if not changed:
            actual_noops.append(
                {
                    "action": action,
                    "level": previous_level,
                    "action_num": event.get("action_num"),
                    "key": key,
                }
            )

        if key in noop_keys:
            if changed:
                later_success_conflicts.append(
                    {
                        "action": action,
                        "level": previous_level,
                        "action_num": event.get("action_num"),
                    }
                )
                noop_keys.discard(key)
            else:
                repeats.append(
                    {
                        "action": action,
                        "level": previous_level,
                        "action_num": event.get("action_num"),
                    }
                )
                if run_key == key:
                    run_repeat_count += 1
                else:
                    finish_run()
                    run_key = key
                    run_repeat_count = 1
        else:
            finish_run()

        if not changed and previous_level is not None:
            try:
                guard_active = int(previous_level) >= 2
            except (TypeError, ValueError):
                guard_active = True
            if guard_active:
                noop_keys.add(key)

        previous_board = board
        previous_level = level
    finish_run()

    potential_blocks = sum(
        int(run["potential_blocks"]) for run in repeat_runs
    )
    maximum_overrides = sum(
        int(run["maximum_overrides"]) for run in repeat_runs
    )
    return {
        "file": str(path),
        "state_border": state_border,
        "noop_border": noop_border,
        "events": len(events),
        "parse_errors": parse_errors,
        "actual_noop_actions": len(actual_noops),
        "repeated_noop_events": len(repeats),
        "later_success_conflicts": len(later_success_conflicts),
        "repeat_runs": len(repeat_runs),
        "potential_blocked_actions": potential_blocks,
        "maximum_override_actions": maximum_overrides,
        "actual_noop_details": actual_noops,
        "repeat_details": repeats,
        "conflict_details": later_success_conflicts,
    }


def audit_run_dirs(
    run_dirs: list[Path],
    *,
    state_border: int = 0,
    noop_border: int = 4,
) -> dict[str, Any]:
    files = sorted(
        {
            path.resolve()
            for run_dir in run_dirs
            for path in run_dir.rglob("*_events.jsonl")
            if path.is_file()
        }
    )
    game_reports = [
        audit_events(
            path,
            state_border=state_border,
            noop_border=noop_border,
        )
        for path in files
    ]
    totals = {
        "events": sum(row["events"] for row in game_reports),
        "actual_noop_actions": sum(
            row["actual_noop_actions"] for row in game_reports
        ),
        "repeated_noop_events": sum(
            row["repeated_noop_events"] for row in game_reports
        ),
        "later_success_conflicts": sum(
            row["later_success_conflicts"] for row in game_reports
        ),
        "potential_blocked_actions": sum(
            row["potential_blocked_actions"] for row in game_reports
        ),
        "maximum_override_actions": sum(
            row["maximum_override_actions"] for row in game_reports
        ),
    }
    per_run: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "games": 0,
            "actual_noop_actions": 0,
            "repeated_noop_events": 0,
            "later_success_conflicts": 0,
            "potential_blocked_actions": 0,
        }
    )
    for path, report in zip(files, game_reports):
        run_dir = path.parent.parent
        row = per_run[str(run_dir)]
        row["games"] += 1
        for key in (
            "actual_noop_actions",
            "repeated_noop_events",
            "later_success_conflicts",
            "potential_blocked_actions",
        ):
            row[key] += report[key]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dirs": [str(path) for path in run_dirs],
        "state_border": state_border,
        "noop_border": noop_border,
        "game_files": len(files),
        "totals": totals,
        "per_run": dict(sorted(per_run.items())),
        "games": game_reports,
        "claim_boundary": (
            "Observed-sequence counterfactual only. A would-block action changes "
            "the model's later trajectory, so this estimates guard exposure and "
            "conflict risk, not actual complete-game gain."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, action="append", required=True)
    parser.add_argument("--state-border", type=int, default=0)
    parser.add_argument("--noop-border", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit_run_dirs(
        [path.resolve() for path in args.run_dir],
        state_border=args.state_border,
        noop_border=args.noop_border,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
