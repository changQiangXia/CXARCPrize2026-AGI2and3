"""Measure how far a verified route click can move and reach the same state."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import grid_digest
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _perform_action_with_timeout,
    _render_action,
    _replay_route,
    _result_grid,
)


DEFAULT_CLICK_DATA = (
    ROOT / "datasets" / "arc3_public_click_counterfactual_v1" / "games"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_CLICK_TOLERANCE_AUDIT.json"
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$",
    re.IGNORECASE,
)
OFFSETS = (
    (0, 0),
    (-1, 0),
    (1, 0),
    (0, -1),
    (0, 1),
    (-2, 0),
    (2, 0),
    (0, -2),
    (0, 2),
    (-4, 0),
    (4, 0),
    (0, -4),
    (0, 4),
)


def _mouse_coordinate(value: Any) -> tuple[int, int] | None:
    match = MOUSE_RE.fullmatch(str(value or "").strip())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _load_groups(
    dataset: Path,
) -> dict[str, list[tuple[list[dict[str, Any]], tuple[int, int]]]]:
    grouped: dict[tuple[str, int, int, str], list[dict[str, Any]]] = (
        defaultdict(list)
    )
    for path in sorted(dataset.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            key = (
                str(record["game"]),
                int(record["level"]),
                int(record["checkpoint_offset"]),
                str(record["state_hash_full"]),
            )
            grouped[key].append(record)
    by_game = defaultdict(list)
    for records in grouped.values():
        coordinate = _mouse_coordinate(
            records[0].get("actual_next_action")
        )
        if coordinate is None:
            continue
        by_game[str(records[0]["game"])].append((records, coordinate))
    return dict(by_game)


def audit(
    click_data: Path,
    route_dataset: Path,
    *,
    probe_timeout: float,
) -> dict[str, Any]:
    routes = {
        str(route["game_name"]): route
        for route in json.loads(
            (route_dataset / "all_25_optimal_routes.json").read_text(
                encoding="utf-8"
            )
        ).values()
    }
    by_game = _load_groups(click_data)
    totals = {
        offset: {"trials": 0, "state_matches": 0, "probe_errors": 0}
        for offset in OFFSETS
    }
    per_game: dict[str, dict[str, Any]] = {}
    started = time.monotonic()
    for game, items in sorted(by_game.items()):
        route = routes[game]
        snapshots_at = {
            int(records[0]["action_index"])
            for records, _ in items
        }
        replay = _replay_route(route, route_dataset, snapshots_at)
        game_stats = {
            offset: {"trials": 0, "state_matches": 0, "probe_errors": 0}
            for offset in OFFSETS
        }
        for records, coordinate in items:
            expected = next(
                (
                    record.get("state_hash_after")
                    for record in records
                    if record.get("is_route_next_action")
                ),
                None,
            )
            if expected is None:
                continue
            snapshot = replay["snapshots"][
                int(records[0]["action_index"])
            ]
            for offset in OFFSETS:
                row = coordinate[0] + offset[0]
                col = coordinate[1] + offset[1]
                if not (0 <= row < 64 and 0 <= col < 64):
                    continue
                action = f"MOUSE(row={row},col={col})"
                game_stats[offset]["trials"] += 1
                totals[offset]["trials"] += 1
                try:
                    trial = copy.deepcopy(snapshot)
                    result = _perform_action_with_timeout(
                        trial,
                        _render_action(action),
                        probe_timeout,
                    )
                    after = _result_grid(result)
                    if after is None:
                        raise RuntimeError("probe returned no frame")
                    matched = grid_digest(after.tolist()) == expected
                except Exception:
                    matched = False
                    game_stats[offset]["probe_errors"] += 1
                    totals[offset]["probe_errors"] += 1
                if matched:
                    game_stats[offset]["state_matches"] += 1
                    totals[offset]["state_matches"] += 1
        per_game[game] = {
            str(offset): {
                **game_stats[offset],
                "match_rate": (
                    game_stats[offset]["state_matches"]
                    / max(1, game_stats[offset]["trials"])
                ),
            }
            for offset in OFFSETS
        }
    summary = {
        str(offset): {
            **totals[offset],
            "match_rate": (
                totals[offset]["state_matches"]
                / max(1, totals[offset]["trials"])
            ),
        }
        for offset in OFFSETS
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "click_data": str(click_data),
        "route_dataset": str(route_dataset),
        "probe_timeout_seconds": probe_timeout,
        "offsets": [list(offset) for offset in OFFSETS],
        "summary": summary,
        "per_game": per_game,
        "games": len(by_game),
        "states": sum(len(items) for items in by_game.values()),
        "elapsed_seconds": time.monotonic() - started,
        "claim_boundary": (
            "Visible-state equivalence on public route checkpoints only. "
            "It is a click-candidate-generation audit, not a hidden score."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--click-data", type=Path, default=DEFAULT_CLICK_DATA)
    parser.add_argument("--route-dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--probe-timeout", type=float, default=0.2)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(
        args.click_data.resolve(),
        args.route_dataset.resolve(),
        probe_timeout=max(0.05, float(args.probe_timeout)),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
