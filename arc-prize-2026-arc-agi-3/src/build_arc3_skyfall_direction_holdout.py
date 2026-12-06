"""Build a no-training Skyfall counterfactual direction holdout."""

from __future__ import annotations

import argparse
import collections
import copy
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_lab.skyfall import _game_records
from src.arc3_state_evidence_v2 import _transition_evidence
from src.build_arc3_counterfactual_direction_dataset import _prompt


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPO = ROOT / "external" / "skyfall_arc_agi_3_games"
DEFAULT_OUTPUT = (
    ROOT / "datasets" / "arc3_skyfall_counterfactual_direction_holdout_v1"
)
ACTION_MAP = {
    "UP": "UP",
    "DOWN": "DOWN",
    "LEFT": "LEFT",
    "RIGHT": "RIGHT",
    "INTERACT": "SPACE",
}
PRIMITIVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
COLOR_CHARS = "WwgGcBMPRbSYOrNp"


def _checkpoint_indices(
    action_count: int,
    *,
    start: int,
    stride: int,
    noop_only: bool,
) -> range:
    """Return deterministic restore prefixes without probing the terminal row."""

    if action_count < 1:
        return range(0)
    if noop_only:
        return range(1, action_count)
    if start < 1 or stride < 1:
        raise ValueError("checkpoint start and stride must be positive")
    return range(start, action_count, stride)


def _sha256(value: str) -> str:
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


def _result_grid(result: Any) -> Any | None:
    frames = getattr(result, "frame", None)
    if not frames:
        return None
    if isinstance(frames[0], list) and frames[0] and isinstance(frames[0][0], list):
        return frames[-1]
    return frames


def _action_maps() -> tuple[dict[str, Any], dict[int, str]]:
    from arcengine import GameAction

    by_verb = {
        "UP": GameAction.ACTION1,
        "DOWN": GameAction.ACTION2,
        "LEFT": GameAction.ACTION3,
        "RIGHT": GameAction.ACTION4,
        "INTERACT": GameAction.ACTION5,
        "CLICK": GameAction.ACTION6,
        "ACTION7": GameAction.ACTION7,
        "RESET": GameAction.RESET,
    }
    by_id = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "INTERACT",
        6: "MOUSE",
    }
    return by_verb, by_id


def _action_name(verb: str, payload: dict[str, Any]) -> str:
    if verb == "CLICK":
        return f"MOUSE(row={int(payload['y'])},col={int(payload['x'])})"
    return ACTION_MAP.get(verb, verb)


def _restore_game(item: dict[str, Any], rows: list[dict[str, str]], count: int):
    from arcengine import ActionInput

    from src.arc3_lab.skyfall import _load_game_module

    module = _load_game_module(item["game_source"], item["slug"])
    game = getattr(module, item["class_name"])()
    by_verb, _ = _action_maps()
    for row in rows[:count]:
        verb, payload = json.loads(row["action"])
        result = game.perform_action(
            ActionInput(id=by_verb[verb], data=payload)
        )
        if result is None:
            raise RuntimeError(f"{item['slug']} returned no restore result")
    return game


def build(
    repo: Path,
    output: Path,
    *,
    force: bool = False,
    noop_only: bool = False,
    checkpoint_start: int = 8,
    checkpoint_stride: int = 8,
) -> dict[str, Any]:
    try:
        from arcengine import ActionInput
    except ImportError as exc:
        raise RuntimeError("Skyfall holdout requires Python 3.12 + arcengine") from exc
    output = output.resolve()
    if output.exists() and not force:
        raise RuntimeError(f"output already exists: {output}")
    csv.field_size_limit(10**9)
    by_verb, by_id = _action_maps()
    records = []
    checkpoints = 0
    errors = []
    for item in _game_records(repo.resolve()):
        with item["trajectory_path"].open(newline="", encoding="utf-8") as handle:
            raw_rows = list(csv.DictReader(handle, delimiter="\t"))
        action_rows = [row for row in raw_rows if row.get("action")]
        checkpoint_actions = _checkpoint_indices(
            len(action_rows),
            start=checkpoint_start,
            stride=checkpoint_stride,
            noop_only=noop_only,
        )
        for checkpoint in checkpoint_actions:
            if checkpoint >= len(action_rows):
                continue
            if noop_only and (
                checkpoint == 0
                or raw_rows[checkpoint]["observation"]
                != raw_rows[checkpoint - 1]["observation"]
            ):
                continue
            checkpoints += 1
            game = _restore_game(item, action_rows, checkpoint)
            valid = {
                by_id[action_id]
                for action_id in getattr(game, "_available_actions", [])
                if action_id in by_id
            }
            valid_display = {
                ACTION_MAP[action] for action in valid if action in ACTION_MAP
            }
            if len(valid_display) < 2:
                continue
            last_frame = json.loads(raw_rows[checkpoint]["observation"])
            recent = [
                _action_name(*json.loads(row["action"]))
                for row in action_rows[:checkpoint]
            ][-12:]
            rows = []
            for action, action_id in by_verb.items():
                display = ACTION_MAP.get(action)
                if display is None or display not in valid_display:
                    continue
                try:
                    trial = copy.deepcopy(game)
                    result = trial.perform_action(
                        ActionInput(id=action_id, data={})
                    )
                    grid = _result_grid(result)
                    if grid is None:
                        raise RuntimeError("probe returned no frame")
                    transition = _transition_evidence(
                        np.asarray(last_frame, dtype=np.int16),
                        np.asarray(grid, dtype=np.int16),
                    )
                    rows.append(
                        {
                            "action": display,
                            "effect_class": transition["effect"],
                            "changed_cells": int(transition["changed_cells"]),
                            "error": None,
                        }
                    )
                except Exception as exc:
                    errors.append(
                        {
                            "game": item["slug"],
                            "checkpoint": checkpoint,
                            "action": display,
                            "error": repr(exc),
                        }
                    )
            positives = sorted(
                {
                    row["action"]
                    for row in rows
                    if row["effect_class"]
                    not in {"noop", "unknown", "hud_only"}
                },
                key=PRIMITIVE_ORDER.index,
            )
            if not 1 <= len(positives) <= 3:
                continue
            board_ascii = _board_runtime(last_frame)
            record = {
                "schema_version": 1,
                "record_id": _sha256(
                    f"{item['slug']}|{checkpoint}|{_sha256(board_ascii)}"
                )[:24],
                "game": item["slug"],
                "level": int(action_rows[checkpoint].get("level") or 1),
                "action_index": checkpoint,
                "board_ascii": board_ascii,
                "board_rle": _board_rle(board_ascii),
                "recent_actions": recent,
                "valid_actions": sorted(valid_display, key=PRIMITIVE_ORDER.index),
                "positive_actions": positives,
                "negative_actions": sorted(
                    valid_display - set(positives),
                    key=PRIMITIVE_ORDER.index,
                ),
                "target_action": positives[0],
                "probe_effects": {
                    row["action"]: row["effect_class"] for row in rows
                },
            }
            record["prompt"] = _prompt(record)
            records.append(record)
    output.mkdir(parents=True, exist_ok=True)
    with (output / "records.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "panel": "skyfall_generated",
        "training_allowed": False,
        "intended_use": "out-of-distribution counterfactual direction evaluation",
        "noop_only": noop_only,
        "checkpoint_start": checkpoint_start,
        "checkpoint_stride": checkpoint_stride,
        "checkpoints_examined": checkpoints,
        "eligible_states": len(records),
        "probe_errors": len(errors),
        "games": sorted({record["game"] for record in records}),
        "positive_count_histogram": dict(
            sorted(
                collections.Counter(
                    len(record["positive_actions"]) for record in records
                ).items()
            )
        ),
        "errors": errors,
        "claim_boundary": (
            "Generated-game one-step OOD validation only. No Skyfall data was "
            "used for training, and immediate board change is not a complete-"
            "game score."
        ),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output / "README.md").write_text(
        "# ARC3 Skyfall counterfactual direction holdout\n\n"
        "No-training OOD panel of generated ARC-AGI-3 games. Equal primitive "
        "controls were executed from restored canonical checkpoints and labeled "
        "by immediate observable effect.\n\n"
        f"- Checkpoints: {checkpoints}\n"
        f"- Eligible states: {len(records)}\n"
        f"- Probe errors: {len(errors)}\n"
        f"- Games: {len(manifest['games'])}\n\n"
        "This panel is evaluation-only and may not be used for training.\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--noop-only", action="store_true")
    parser.add_argument("--checkpoint-start", type=int, default=8)
    parser.add_argument("--checkpoint-stride", type=int, default=8)
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                args.repo,
                args.output,
                force=args.force,
                noop_only=args.noop_only,
                checkpoint_start=args.checkpoint_start,
                checkpoint_stride=args.checkpoint_stride,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
