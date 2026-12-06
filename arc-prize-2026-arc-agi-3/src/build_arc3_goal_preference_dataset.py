"""Build a game-disjoint ARC3 action-preference dataset without training."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_state_evidence import (
    _background_color,
    _click_targets,
    _component_at_grid_point,
    _mouse_coordinate,
    _normalize_action_display,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _available_control_names,
    _replay_route,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_OUTPUT = ROOT / "datasets" / "arc3_goal_preference_v1"
SPLIT_SEED = 20261025
VALIDATION_GAMES = 8
CONTROL_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT", "ACTION7")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _board_hash(board: Any) -> str:
    return hashlib.blake2b(
        np.asarray(board, dtype=np.int16).tobytes(),
        digest_size=12,
    ).hexdigest()


def game_split(games: list[str]) -> dict[str, str]:
    shuffled = sorted(games)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    validation = set(shuffled[:VALIDATION_GAMES])
    return {
        game: "validation" if game in validation else "train"
        for game in games
    }


def _context(
    frames: list[np.ndarray],
    actions: list[str],
    index: int,
) -> dict[str, Any]:
    start = max(1, index - 8)
    return {
        "board_ascii": "\n".join(
            "".join(chr(ord("A") + int(value)) for value in row)
            for row in frames[index]
        ),
        "recent_actions": actions[start:index],
        "last_transition_board_changed": bool(
            index > 0
            and not np.array_equal(frames[index], frames[index - 1])
        ),
    }


def collect_optimal_preferences(
    dataset: Path,
    split: dict[str, str],
) -> list[dict[str, Any]]:
    routes = json.loads(
        (dataset / "all_25_optimal_routes.json").read_text(encoding="utf-8")
    )
    records = []
    for game, route in sorted(routes.items()):
        replay = _replay_route(route, dataset, set())
        frames = replay["frames"]
        actions = replay["actions"]
        valid_controls = _available_control_names(route)
        for index in range(1, len(actions) - 1):
            chosen = _normalize_action_display(actions[index])
            board = frames[index]
            coordinate = _mouse_coordinate(chosen)
            rejected = None
            modality = "control"
            if coordinate is not None:
                modality = "click"
                chosen_component = _component_at_grid_point(
                    board,
                    coordinate[0],
                    coordinate[1],
                    _background_color(board),
                )
                alternatives = [
                    target
                    for target in _click_targets(board)
                    if not chosen_component
                    or target["bbox"] != chosen_component["bbox"]
                ]
                if alternatives:
                    target = min(
                        alternatives,
                        key=lambda item: (
                            abs(item["center"][0] - coordinate[0])
                            + abs(item["center"][1] - coordinate[1]),
                            item["bbox"],
                        ),
                    )
                    rejected = (
                        f"MOUSE(row={target['center'][0]},"
                        f"col={target['center'][1]})"
                    )
            else:
                alternatives = [
                    action
                    for action in CONTROL_ORDER
                    if action in valid_controls and action != chosen
                ]
                if alternatives:
                    rejected = alternatives[0]
            if rejected is None or rejected == chosen:
                continue
            records.append(
                {
                    "kind": "preference",
                    "source": "optimal_route",
                    "split": split[game],
                    "game": game,
                    "game_id": route["game_id"],
                    "level": int(replay["levels"][index]),
                    "action_index": index,
                    "state_hash": _board_hash(board),
                    "modality": modality,
                    "chosen_action": chosen,
                    "rejected_action": rejected,
                    **_context(frames, actions, index),
                }
            )
    return records


def collect_noop_negatives(
    events_dir: Path,
    split: dict[str, str],
) -> list[dict[str, Any]]:
    records = []
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        game = path.name.split("-", 1)[0]
        if game not in split:
            continue
        initial = None
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("type") == "initial":
                initial = row
            elif row.get("type") == "action":
                rows.append(row)
        if not rows:
            continue
        boards = [initial["board"]] + [row["board"] for row in rows]
        actions = [""] + [
            _normalize_action_display(
                row.get("action_display") or row.get("action_name")
            )
            for row in rows
        ]
        for index, row in enumerate(rows, start=1):
            if row.get("board_changed") is not False:
                continue
            context = _context(boards, actions, index)
            records.append(
                {
                    "kind": "negative_noop",
                    "source": "tufa_p0",
                    "split": split[game],
                    "game": game,
                    "level": int(row.get("level") or 1),
                    "action_index": index,
                    "state_hash": _board_hash(boards[index - 1]),
                    "modality": (
                        "click"
                        if actions[index].startswith("MOUSE(")
                        else "control"
                    ),
                    "rejected_action": actions[index],
                    **context,
                }
            )
    return records


def build_dataset(
    dataset: Path = DEFAULT_DATASET,
    events_dir: Path = DEFAULT_EVENTS,
    output_dir: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    routes = json.loads(
        (dataset / "all_25_optimal_routes.json").read_text(encoding="utf-8")
    )
    games = sorted(routes)
    split = game_split(games)
    optimal = collect_optimal_preferences(dataset, split)
    noops = collect_noop_negatives(events_dir, split)
    records = optimal + noops
    records.sort(
        key=lambda row: (
            row["split"],
            row["game"],
            row["level"],
            row["action_index"],
            row["kind"],
        )
    )
    train_games = sorted(game for game, part in split.items() if part == "train")
    validation_games = sorted(
        game for game, part in split.items() if part == "validation"
    )
    if set(train_games) & set(validation_games):
        raise RuntimeError("train/validation game overlap")
    if len(validation_games) != VALIDATION_GAMES:
        raise RuntimeError("unexpected validation game count")
    counts = Counter(
        (row["split"], row["kind"], row["modality"]) for row in records
    )
    if counts[("train", "preference", "control")] < 100:
        raise RuntimeError("too few train control preferences")
    if counts[("validation", "preference", "control")] < 30:
        raise RuntimeError("too few validation control preferences")
    if counts[("train", "negative_noop", "control")] < 10:
        raise RuntimeError("too few train no-op controls")
    keys = [
        (
            row["game"],
            row["level"],
            row["action_index"],
            row["kind"],
        )
        for row in records
    ]
    duplicate_keys = len(keys) - len(set(keys))
    invalid_split = sum(
        row["split"] != split[row["game"]]
        for row in records
    )
    invalid_preference = sum(
        row["kind"] == "preference"
        and row["chosen_action"] == row["rejected_action"]
        for row in records
    )
    invalid_board = sum(
        len(row["board_ascii"].splitlines()) != 64
        or any(
            len(line) != 64
            for line in row["board_ascii"].splitlines()
        )
        for row in records
    )
    if duplicate_keys or invalid_split or invalid_preference or invalid_board:
        raise RuntimeError(
            "dataset integrity failure: "
            f"duplicates={duplicate_keys}, invalid_split={invalid_split}, "
            f"invalid_preference={invalid_preference}, "
            f"invalid_board={invalid_board}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    record_path = output_dir / "records.jsonl"
    record_path.write_text(
        "".join(
            json.dumps(row, sort_keys=True) + "\n"
            for row in records
        ),
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "split_seed": SPLIT_SEED,
        "split_policy": "game-disjoint",
        "games": {
            "train": train_games,
            "validation": validation_games,
        },
        "counts": {
            f"{split_name}:{kind}:{modality}": count
            for (split_name, kind, modality), count in sorted(counts.items())
        },
        "records": len(records),
        "integrity": {
            "duplicate_keys": duplicate_keys,
            "invalid_split": invalid_split,
            "invalid_preference": invalid_preference,
            "invalid_board": invalid_board,
            "train_validation_game_overlap": 0,
        },
        "sources": {
            "optimal_routes": {
                "path": str(dataset / "all_25_optimal_routes.json"),
                "sha256": _sha256(dataset / "all_25_optimal_routes.json"),
            },
            "tufa_events": {
                "path": str(events_dir),
                "files": len(list(events_dir.glob("*_p0_events.jsonl"))),
            },
        },
        "claim_boundary": (
            "Successful-route preferences and real no-op negatives only. "
            "Alternative actions are not counterfactually proven to be bad. "
            "This dataset is not a hidden-score validation set."
        ),
        "training_started": False,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "README.md").write_text(
        "# ARC3 Goal Preference Dataset v1\n\n"
        f"- Records: `{len(records)}`\n"
        f"- Train games: `{len(train_games)}`\n"
        f"- Validation games: `{len(validation_games)}`\n"
        "- Split: game-disjoint, seed `20261025`\n"
        "- Positive source: verified optimal public routes\n"
        "- Hard-negative source: real Tufa p0 no-op actions\n\n"
        "The alternative action in a preference pair is a plausible legal "
        "action, not a counterfactually proven failure. Training has not "
        "started.\n",
        encoding="utf-8",
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(
        json.dumps(
            build_dataset(args.dataset, args.events_dir, args.output_dir),
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
