"""Build control counterfactuals on exact public no-op states."""

from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_state_evidence_v2 import _transition_evidence
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.build_arc3_counterfactual_direction_dataset import _prompt


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_OUTPUT = (
    ROOT / "datasets" / "arc3_public_noop_direction_v1"
)
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
CONTROL_IDS = {
    "UP": 1,
    "DOWN": 2,
    "LEFT": 3,
    "RIGHT": 4,
    "INTERACT": 5,
}
DISPLAY_MAP = {
    "UP": "UP",
    "DOWN": "DOWN",
    "LEFT": "LEFT",
    "RIGHT": "RIGHT",
    "INTERACT": "SPACE",
}
PRIMITIVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _board_runtime(grid: Any) -> str:
    values = np.asarray(grid, dtype=np.int16)
    return "\n".join(
        "".join(
            COLOR_CHARS[int(value)]
            if 0 <= int(value) < len(COLOR_CHARS)
            else "?"
            for value in row
        )
        for row in values
    )


def _board_rle(text: str) -> str:
    output = []
    for row_index, row in enumerate(text.splitlines()):
        groups = []
        start = 0
        while start < len(row):
            end = start + 1
            while end < len(row) and row[end] == row[start]:
                end += 1
            groups.append(f"{row[start]}x{end - start}")
            start = end
        output.append(f"{row_index}:{','.join(groups)}")
    return "\n".join(output)


def _action_input(action: str):
    from arcengine import ActionInput, GameAction

    normalized = " ".join(str(action or "").split()).upper()
    if normalized.startswith("MOUSE"):
        numbers = [
            int(value)
            for value in __import__("re").findall(r"-?\d+", normalized)
        ]
        if len(numbers) != 2:
            raise ValueError(f"cannot parse mouse action: {action!r}")
        return ActionInput(
            id=GameAction.ACTION6,
            data={"x": numbers[1], "y": numbers[0]},
        )
    if normalized in {"SPACE", "INTERACT"}:
        return ActionInput(id=GameAction.ACTION5, data={})
    if normalized in {"ACTION7", "UNDO"}:
        return ActionInput(id=GameAction.ACTION7, data={})
    if normalized == "RESET":
        return ActionInput(id=GameAction.RESET, data={})
    if normalized in CONTROL_IDS:
        return ActionInput(id=GameAction.from_id(CONTROL_IDS[normalized]), data={})
    raise ValueError(f"unsupported event action: {action!r}")


def build(
    events_dir: Path,
    routes_dir: Path,
    output: Path,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output = output.resolve()
    if output.exists() and not force:
        raise RuntimeError(f"output already exists: {output}")
    routes = json.loads(
        (routes_dir / "all_25_optimal_routes.json").read_text(encoding="utf-8")
    )
    records = []
    probe_errors = []
    replay_errors = []
    noop_states = 0
    for event_path in sorted(events_dir.glob("*.jsonl")):
        game = event_path.name.split("-", 1)[0]
        if game not in routes:
            replay_errors.append({"game": game, "error": "missing route"})
            continue
        event_rows = [
            json.loads(line)
            for line in event_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not event_rows or "board" not in event_rows[0]:
            replay_errors.append({"game": game, "error": "missing initial board"})
            continue
        game_state = _instantiate(routes[game], routes_dir)
        previous = np.asarray(event_rows[0]["board"], dtype=np.int16)
        recent_actions: list[str] = []
        action_count = 0
        seen_states: set[tuple[int, str, tuple[str, ...]]] = set()
        for event in event_rows[1:]:
            if event.get("type") != "action":
                continue
            raw_action = str(event.get("action_display") or "")
            if not raw_action:
                continue
            action_count += 1
            try:
                result = _perform_action_with_timeout(
                    game_state,
                    _action_input(raw_action),
                    5.0,
                )
                grid = _result_grid(result)
                if grid is None:
                    raise RuntimeError("event action returned no frame")
            except Exception as exc:
                replay_errors.append(
                    {
                        "game": game,
                        "action": raw_action,
                        "error": repr(exc),
                    }
                )
                break
            observed = np.asarray(event["board"], dtype=np.int16)
            if not np.array_equal(grid, observed):
                replay_errors.append(
                    {
                        "game": game,
                        "action": raw_action,
                        "error": "replayed frame does not match event frame",
                    }
                )
                break
            display = (
                "SPACE"
                if raw_action.upper() == "INTERACT"
                else raw_action.upper()
            )
            recent_actions.append(display)
            recent_actions = recent_actions[-16:]
            if np.array_equal(previous, observed):
                noop_states += 1
                level = int(event.get("level", 1) or 1)
                board_ascii = _board_runtime(observed)
                state_key = (
                    level,
                    _sha(board_ascii),
                    tuple(recent_actions[-3:]),
                )
                if state_key in seen_states:
                    previous = observed
                    continue
                seen_states.add(state_key)
                valid_ids = {
                    int(value)
                    for value in getattr(game_state, "_available_actions", [])
                }
                candidate_actions = [
                    display_name
                    for action_id, display_name in (
                        (1, "UP"),
                        (2, "DOWN"),
                        (3, "LEFT"),
                        (4, "RIGHT"),
                        (5, "SPACE"),
                    )
                    if action_id in valid_ids
                ]
                if len(candidate_actions) < 2:
                    previous = observed
                    continue
                probe_rows = []
                for candidate in candidate_actions:
                    try:
                        trial = copy.deepcopy(game_state)
                        probe_result = _perform_action_with_timeout(
                            trial,
                            _action_input(candidate),
                            5.0,
                        )
                        probe_grid = _result_grid(probe_result)
                        if probe_grid is None:
                            raise RuntimeError("probe returned no frame")
                        transition = _transition_evidence(
                            observed,
                            np.asarray(probe_grid, dtype=np.int16),
                        )
                        probe_state = str(
                            getattr(probe_result, "state", "")
                        ).upper()
                        probe_rows.append(
                            {
                                "action": candidate,
                                "effect_class": transition["effect"],
                                "changed_cells": int(transition["changed_cells"]),
                                "state": probe_state,
                                "game_over": "GAME_OVER" in probe_state,
                            }
                        )
                    except Exception as exc:
                        probe_errors.append(
                            {
                                "game": game,
                                "action": candidate,
                                "error": repr(exc),
                            }
                        )
                positives = sorted(
                    {
                        row["action"]
                        for row in probe_rows
                        if row["effect_class"]
                        not in {"noop", "unknown", "hud_only"}
                        and not row["game_over"]
                    },
                    key=PRIMITIVE_ORDER.index,
                )
                if 1 <= len(positives) <= 3:
                    record = {
                        "schema_version": 1,
                        "record_id": _sha(
                            f"{game}|{action_count}|{board_ascii}|"
                            + "|".join(recent_actions[-12:])
                        )[:24],
                        "game": game,
                        "level": level,
                        "action_index": action_count,
                        "board_ascii": board_ascii,
                        "board_rle": _board_rle(board_ascii),
                        "recent_actions": recent_actions[-12:],
                        "valid_actions": candidate_actions,
                        "positive_actions": positives,
                        "negative_actions": [
                            action
                            for action in candidate_actions
                            if action not in positives
                        ],
                        "target_action": positives[0],
                        "probe_effects": {
                            row["action"]: row["effect_class"]
                            for row in probe_rows
                        },
                        "fatal_actions": [
                            row["action"]
                            for row in probe_rows
                            if row["game_over"]
                        ],
                        "source_family": "official_public_environment",
                        "training_allowed": True,
                    }
                    record["prompt"] = _prompt(record)
                    records.append(record)
            previous = observed
    output.mkdir(parents=True, exist_ok=True)
    with (output / "records.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": "Tufa Duck public traces + official public environments",
        "training_allowed": True,
        "noop_states_seen": noop_states,
        "eligible_states": len(records),
        "games": sorted({record["game"] for record in records}),
        "positive_count_histogram": dict(
            sorted(
                collections.Counter(
                    len(record["positive_actions"]) for record in records
                ).items()
            )
        ),
        "replay_errors": replay_errors,
        "probe_errors": probe_errors,
        "claim_boundary": (
            "Exact official-public no-op-state one-step controls only. "
            "Immediate board change is not a complete-game score."
        ),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output / "README.md").write_text(
        "# ARC3 public no-op direction dataset v1\n\n"
        "Control counterfactuals executed on exact public states immediately "
        "following an observed no-op.\n\n"
        f"- No-op states seen: {noop_states}\n"
        f"- Eligible states: {len(records)}\n"
        f"- Replay errors: {len(replay_errors)}\n"
        f"- Probe errors: {len(probe_errors)}\n\n"
        "Training is allowed because only official-public environments and "
        "public Tufa traces are used.\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--routes-dir", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                args.events_dir,
                args.routes_dir,
                args.output,
                force=args.force,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
