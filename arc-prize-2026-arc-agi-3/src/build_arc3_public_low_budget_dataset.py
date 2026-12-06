"""Build exact public low-budget decision states from recorded event logs.

The source is a set of official-public event traces.  Each recorded action is
replayed against the exact public environment.  At states where a visible
edge meter gives a high-confidence estimate of at most ten remaining actions,
legal primitive controls are counterfactually probed once.  The result is an
evaluation dataset for budget-reminder prompt tests, not training data.
"""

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
from src.audit_arc3_budget_sensor import (
    CounterTrack,
    MIN_PREFIX_FRAMES,
    pick_counter_track,
)
from src.audit_arc3_budget_sensor_public import (
    DETECTION_PREFIX,
    LOW_BUDGET_THRESHOLD,
    MIN_CONFIDENCE,
    _remaining_from_track,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET as DEFAULT_ROUTES,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.build_arc3_public_noop_direction_dataset import (
    DISPLAY_MAP,
    PRIMITIVE_ORDER,
    _action_input,
    _board_rle,
    _board_runtime,
)
from src.build_arc3_counterfactual_direction_dataset import _prompt


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = ROOT / "remote_outputs"
DEFAULT_OUTPUT = ROOT / "datasets" / "arc3_public_low_budget_v1"
DEFAULT_TRIGGER_REPORT = ROOT / "research" / "ARC3_BUDGET_SENSOR_PUBLIC_20261031.json"
CONTROL_IDS = {
    "UP": 1,
    "DOWN": 2,
    "LEFT": 3,
    "RIGHT": 4,
    "SPACE": 5,
    "ACTION7": 7,
}


def _stable_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def _candidate_controls(available_ids: set[int]) -> list[str]:
    return [
        action
        for action in PRIMITIVE_ORDER + ("ACTION7",)
        if CONTROL_IDS[action] in available_ids
    ]


def _events(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _probe_controls(
    game: Any,
    *,
    before: np.ndarray,
    controls: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    errors = []
    for action in controls:
        try:
            trial = copy.deepcopy(game)
            result = _perform_action_with_timeout(
                trial,
                _action_input(action),
                2.0,
            )
            grid = _result_grid(result)
            if grid is None:
                raise RuntimeError("probe returned no frame")
            after = np.asarray(grid, dtype=np.int16)
            transition = _transition_evidence(before, after)
            state = str(getattr(result, "state", "")).upper()
            rows.append(
                {
                    "action": action,
                    "effect_class": transition["effect"],
                    "changed_cells": int(transition["changed_cells"]),
                    "state": state,
                    "game_over": "GAME_OVER" in state,
                }
            )
        except Exception as exc:
            errors.append({"action": action, "error": repr(exc)})
    return rows, errors


def build(
    events_root: Path,
    routes_dir: Path,
    output: Path,
    *,
    trigger_paths: set[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    output = output.resolve()
    if output.exists() and not force:
        raise RuntimeError(f"output already exists: {output}")
    routes = json.loads(
        (routes_dir / "all_25_optimal_routes.json").read_text(
            encoding="utf-8"
        )
    )
    files = sorted(events_root.rglob("artifacts/*_p0_events.jsonl"))
    if trigger_paths is not None:
        files = [
            path
            for path in files
            if str(path.resolve()) in trigger_paths
        ]
    records_by_key: dict[tuple[Any, ...], dict[str, Any]] = {}
    replay_errors = []
    probe_errors = []
    seen_trigger_states = 0
    for path in files:
        game = path.name.split("-", 1)[0]
        if game not in routes:
            replay_errors.append({"game": game, "error": "missing route"})
            continue
        rows = _events(path)
        if not rows:
            continue
        try:
            game_state = _instantiate(routes[game], routes_dir)
            reset_result = _perform_action_with_timeout(
                game_state,
                _action_input("RESET"),
                5.0,
            )
            reset_grid = _result_grid(reset_result)
            if reset_grid is None:
                raise RuntimeError("RESET returned no frame")
        except Exception as exc:
            replay_errors.append(
                {
                    "path": str(path),
                    "game": game,
                    "error": f"instantiate: {exc!r}",
                }
            )
            continue
        initial = next(
            (row for row in rows if row.get("type") == "initial"),
            None,
        )
        if initial is None:
            continue
        if not np.array_equal(
            np.asarray(initial["board"], dtype=np.int16),
            np.asarray(reset_grid, dtype=np.int16),
        ):
            replay_errors.append(
                {
                    "path": str(path),
                    "game": game,
                    "error": "initial board mismatch",
                }
            )
            continue

        attempt_frames = [
            np.asarray(reset_grid, dtype=np.int16).copy()
        ]
        recent_actions: list[str] = []
        level = int(initial.get("level", 1) or 1)
        action_count = 0
        budget_track: CounterTrack | None = None
        detection_attempts = 0
        last_remaining: int | None = None
        for event in rows:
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
                    raise RuntimeError("action returned no frame")
                observed = np.asarray(grid, dtype=np.int16)
            except Exception as exc:
                replay_errors.append(
                    {
                        "path": str(path),
                        "game": game,
                        "action": raw_action,
                        "error": f"replay: {exc!r}",
                    }
                )
                break
            logged = np.asarray(event["board"], dtype=np.int16)
            if not np.array_equal(observed, logged):
                replay_errors.append(
                    {
                        "path": str(path),
                        "game": game,
                        "action": raw_action,
                        "error": "replayed frame mismatch",
                    }
                )
                break
            display_action = DISPLAY_MAP.get(
                raw_action.upper(),
                raw_action.upper(),
            )
            recent_actions.append(display_action)
            recent_actions = recent_actions[-12:]
            current_level = int(event.get("level", level) or level)
            level_changed = current_level != level
            terminal = bool(
                event.get("game_over")
                or event.get("level_completed")
                or event.get("run_complete")
            )
            reset = raw_action.upper() == "RESET"
            if not level_changed and not terminal and not reset:
                attempt_frames.append(observed.copy())
                if (
                    budget_track is None
                    and len(attempt_frames) in {5, 8, 12}
                    and detection_attempts < 3
                ):
                    detection_attempts += 1
                    budget_track = pick_counter_track(
                        attempt_frames[:DETECTION_PREFIX]
                    )
                if budget_track is not None:
                    estimate = _remaining_from_track(
                        attempt_frames,
                        budget_track,
                        len(attempt_frames) - 1,
                    )
                    if (
                        estimate is not None
                        and estimate["remaining_actions"]
                        <= LOW_BUDGET_THRESHOLD
                        and estimate["confidence"] >= MIN_CONFIDENCE
                        and estimate["remaining_actions"] != last_remaining
                    ):
                        seen_trigger_states += 1
                        available_ids = {
                            int(value)
                            for value in getattr(
                                game_state,
                                "_available_actions",
                                [],
                            )
                        }
                        controls = _candidate_controls(available_ids)
                        if len(controls) >= 2:
                            board_ascii = _board_runtime(observed)
                            state_key_text = (
                                f"{game}|{level}|{board_ascii}|"
                                f"{estimate['remaining_actions']}|"
                                + "|".join(recent_actions)
                            )
                            key = (
                                game,
                                level,
                                hashlib.sha256(
                                    board_ascii.encode("utf-8")
                                ).hexdigest(),
                                estimate["remaining_actions"],
                            )
                            if key not in records_by_key:
                                probe_rows, errors = _probe_controls(
                                    game_state,
                                    before=observed,
                                    controls=controls,
                                )
                                probe_errors.extend(
                                    {
                                        "game": game,
                                        "path": str(path),
                                        **error,
                                    }
                                    for error in errors
                                )
                                positives = sorted(
                                    {
                                        row["action"]
                                        for row in probe_rows
                                        if row["effect_class"]
                                        not in {"noop", "unknown", "hud_only"}
                                        and not row["game_over"]
                                    },
                                    key=(PRIMITIVE_ORDER + ("ACTION7",)).index,
                                )
                                if positives:
                                    record = {
                                        "schema_version": 1,
                                        "record_id": _stable_id(state_key_text),
                                        "game": game,
                                        "level": level,
                                        "action_index": action_count,
                                        "board_ascii": board_ascii,
                                        "board_rle": _board_rle(board_ascii),
                                        "recent_actions": recent_actions,
                                        "valid_actions": controls,
                                        "positive_actions": positives,
                                        "negative_actions": [
                                            action
                                            for action in controls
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
                                        "budget": {
                                            **estimate,
                                            "track": budget_track.as_dict(),
                                        },
                                        "source_path": str(path),
                                        "source_family": (
                                            "official_public_exact_replay"
                                        ),
                                        "training_allowed": False,
                                    }
                                    record["prompt"] = _prompt(record)
                                    records_by_key[key] = record
                        last_remaining = estimate["remaining_actions"]
            if level_changed or terminal or reset:
                attempt_frames = [observed.copy()]
                budget_track = None
                detection_attempts = 0
                last_remaining = None
                level = current_level

    records = sorted(
        records_by_key.values(),
        key=lambda row: (
            row["game"],
            row["level"],
            row["action_index"],
            row["record_id"],
        ),
    )
    output.mkdir(parents=True, exist_ok=True)
    with (output / "records.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(events_root.resolve()),
        "event_files": len(files),
        "source_event_files_total": len(
            list(events_root.rglob("artifacts/*_p0_events.jsonl"))
        ),
        "trigger_states_seen": seen_trigger_states,
        "eligible_unique_states": len(records),
        "games": sorted({record["game"] for record in records}),
        "levels": dict(
            sorted(
                collections.Counter(
                    record["game"] for record in records
                ).items()
            )
        ),
        "positive_count_histogram": dict(
            sorted(
                collections.Counter(
                    len(record["positive_actions"]) for record in records
                ).items()
            )
        ),
        "replay_errors": replay_errors,
        "probe_errors": probe_errors,
        "training_allowed": False,
        "claim_boundary": (
            "Exact official-public low-budget states from recorded runs. "
            "Immediate board change is not complete-game progress; the "
            "dataset is frozen for prompt evaluation only."
        ),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output / "README.md").write_text(
        "# ARC3 public low-budget decision states v1\n\n"
        "Exact replay of recorded official-public events at visible action "
        "budgets of at most ten estimated actions. Primitive controls were "
        "counterfactually probed from copied engine states.\n\n"
        f"- Eligible unique states: {len(records)}\n"
        f"- Replay errors: {len(replay_errors)}\n"
        f"- Probe errors: {len(probe_errors)}\n"
        "- Training allowed: false; frozen prompt-evaluation dataset\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-root", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--routes-dir", type=Path, default=DEFAULT_ROUTES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--trigger-report",
        type=Path,
        default=DEFAULT_TRIGGER_REPORT,
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    trigger_paths = None
    if args.trigger_report.is_file():
        trigger_report = json.loads(
            args.trigger_report.read_text(encoding="utf-8")
        )
        trigger_paths = {
            str(Path(row["path"]).resolve())
            for row in trigger_report.get("trigger_details", [])
        }
    print(
        json.dumps(
            build(
                args.events_root,
                args.routes_dir,
                args.output,
                trigger_paths=trigger_paths,
                force=args.force,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
