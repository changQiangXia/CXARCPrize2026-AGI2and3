"""Replay action prefixes and attach exact state hashes to event anchors."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_episodic_controller import grid_digest
from src.audit_arc3_optimal_route_rankings import (
    _game_class_name,
    _game_source,
    _load_module,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BANK = ROOT / "research" / "ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json"
DEFAULT_BENCHMARK = ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
DEFAULT_ENVIRONMENTS = ROOT / "input"
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_EVENT_ANCHOR_STATE_REPLAY_P0_20261029.json"
)


class ReplayError(RuntimeError):
    """A benchmark action cannot be replayed deterministically."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _state_grid(game: Any) -> np.ndarray:
    return np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    )


def _action_input(raw: dict[str, Any]):
    from arcengine import ActionInput, GameAction

    action_id = str(raw.get("id") or "")
    data = dict(raw.get("data") or {})
    if action_id == "RESET":
        return ActionInput(id=GameAction.RESET, data=data)
    try:
        action = GameAction[action_id]
    except KeyError as exc:
        raise ReplayError(f"unknown benchmark action: {action_id}") from exc
    return ActionInput(id=action, data=data)


def _event_state_boards(path: Path) -> list[np.ndarray]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    initial = next((row for row in rows if row.get("type") == "initial"), None)
    actions = [row for row in rows if row.get("type") == "action"]
    if initial is None:
        return []
    # Event action boards are post-action frames. State before action i is the
    # initial board for i=0 and action i-1's board otherwise.
    boards = [np.asarray(initial["board"], dtype=np.int16)]
    boards.extend(
        np.asarray(row["board"], dtype=np.int16)
        for row in actions[:-1]
    )
    return boards


def replay(
    *,
    bank_path: Path = DEFAULT_BANK,
    benchmark_path: Path = DEFAULT_BENCHMARK,
    environments: Path = DEFAULT_ENVIRONMENTS,
    events_dir: Path = DEFAULT_EVENTS,
    output: Path = DEFAULT_OUTPUT,
    scope: str = "pass-zero",
) -> dict[str, Any]:
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    anchors_by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for anchor in bank["anchors"]:
        anchors_by_run[str(anchor["id"]).rsplit(":s", 1)[0]].append(anchor)

    pass_counters: Counter[str] = Counter()
    replay_runs = []
    replayed_anchors = []
    started = time.monotonic()
    for run in sorted(
        benchmark["game_runs"],
        key=lambda item: (
            str(item.get("game_id") or ""),
            str(item.get("started_at") or ""),
        ),
    ):
        full_game_id = str(run.get("game_id") or "")
        pass_index = pass_counters[full_game_id]
        pass_counters[full_game_id] += 1
        if scope == "pass-zero" and pass_index != 0:
            continue
        run_id = f"{full_game_id}:p{pass_index:02d}"
        run_anchors = sorted(
            anchors_by_run.get(run_id, []),
            key=lambda item: int(item["action_index"]),
        )
        if not run_anchors:
            continue
        game_name = full_game_id.split("-", 1)[0]
        source = _game_source(environments, game_name)
        class_name = _game_class_name(source)
        module = _load_module(
            source,
            f"anchor_replay_{game_name}_{pass_index}",
        )
        game = getattr(module, class_name)()
        history = run.get("history") or []
        event_boards = (
            _event_state_boards(events_dir / f"{full_game_id}_p0_events.jsonl")
            if pass_index == 0
            else []
        )
        anchor_indexes = {int(item["action_index"]) for item in run_anchors}
        states: dict[int, dict[str, Any]] = {}
        replay_error = None
        try:
            for action_index in range(len(history)):
                if action_index in anchor_indexes:
                    grid = _state_grid(game)
                    event_match = (
                        np.array_equal(grid, event_boards[action_index])
                        if action_index < len(event_boards)
                        else None
                    )
                    states[action_index] = {
                        "state_hash_full": grid_digest(grid.tolist()),
                        "shape": list(grid.shape),
                        "level": int(getattr(game, "_score", 0) or 0) + 1,
                        "event_state_match": event_match,
                    }
                game.perform_action(
                    _action_input(history[action_index]["action"]),
                    raw=True,
                )
        except Exception as exc:
            replay_error = repr(exc)
        for anchor in run_anchors:
            action_index = int(anchor["action_index"])
            state = states.get(action_index)
            replayed_anchors.append(
                {
                    "anchor_id": anchor["id"],
                    "action_index": action_index,
                    "split": anchor["split"],
                    "expected_level": int(anchor["level"]),
                    "state_hash_full": (
                        state["state_hash_full"] if state else None
                    ),
                    "shape": state["shape"] if state else None,
                    "level": state["level"] if state else None,
                    "event_state_match": (
                        state["event_state_match"] if state else None
                    ),
                    "replay_error": replay_error,
                }
            )
        replay_runs.append(
            {
                "run_id": run_id,
                "game_id": game_name,
                "history_events": len(history),
                "anchors": len(run_anchors),
                "states_captured": len(states),
                "event_boards": len(event_boards),
                "event_state_mismatches": sum(
                    state["event_state_match"] is False
                    for state in states.values()
                    if state["event_state_match"] is not None
                ),
                "replay_error": replay_error,
            }
        )

    event_anchor_states = [
        anchor
        for anchor in replayed_anchors
        if anchor["event_state_match"] is not None
    ]
    state_hashes = [
        anchor["state_hash_full"]
        for anchor in replayed_anchors
        if anchor["state_hash_full"] is not None
    ]
    splits_by_state: dict[str, set[str]] = defaultdict(set)
    for anchor in replayed_anchors:
        if anchor["state_hash_full"] is not None:
            splits_by_state[anchor["state_hash_full"]].add(anchor["split"])
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": scope,
        "source": {
            "bank": str(bank_path),
            "bank_sha256": _sha256(bank_path),
            "benchmark": str(benchmark_path),
            "benchmark_sha256": _sha256(benchmark_path),
            "environments": str(environments),
        },
        "summary": {
            "runs_attempted": len(replay_runs),
            "runs_replayed": sum(
                item["replay_error"] is None for item in replay_runs
            ),
            "raw_anchors": len(replayed_anchors),
            "states_captured": sum(
                item["state_hash_full"] is not None
                for item in replayed_anchors
            ),
            "unique_state_hashes": len(set(state_hashes)),
            "duplicate_state_rows": (
                len(state_hashes) - len(set(state_hashes))
            ),
            "cross_split_state_hashes": sum(
                len(splits) > 1 for splits in splits_by_state.values()
            ),
            "level_mismatches": sum(
                item["state_hash_full"] is not None
                and int(item["level"]) != int(item["expected_level"])
                for item in replayed_anchors
            ),
            "event_anchors": len(event_anchor_states),
            "event_state_mismatches": sum(
                item["event_state_match"] is False
                for item in event_anchor_states
            ),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        },
        "runs": replay_runs,
        "anchors": replayed_anchors,
        "claim_boundary": (
            "Exact public-environment state replay for selected anchor indices. "
            "The states remain clustered by game and are not independent score "
            "samples."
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
    parser.add_argument("--bank", type=Path, default=DEFAULT_BANK)
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--environments", type=Path, default=DEFAULT_ENVIRONMENTS)
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--scope",
        choices=("pass-zero", "all"),
        default="pass-zero",
    )
    args = parser.parse_args()
    payload = replay(
        bank_path=args.bank,
        benchmark_path=args.benchmark,
        environments=args.environments,
        events_dir=args.events_dir,
        output=args.output,
        scope=args.scope,
    )
    print(json.dumps(payload["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
