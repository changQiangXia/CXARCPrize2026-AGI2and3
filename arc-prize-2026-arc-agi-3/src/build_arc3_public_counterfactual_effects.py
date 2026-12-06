"""Build one-step counterfactual control labels on official public ARC3 games.

The builder uses only the public environment API and the CC-BY-4.0 successful
route dataset.  It does not inspect game source semantics and does not use the
evaluation-only parametric or Skyfall panels.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import effect_class, grid_digest
from src.audit_arc3_optimal_route_rankings import (
    ACTION_NAMES,
    CHECKPOINT_OFFSETS,
    DEFAULT_DATASET,
    _available_control_names,
    _checkpoint_indices,
    _normalize_action,
    _perform_action_with_timeout,
    _render_action,
    _replay_route,
    _result_grid,
)


DEFAULT_OUTPUT = ROOT / "datasets" / "arc3_public_counterfactual_v1"
PREFERENCE_MANIFEST = (
    ROOT / "datasets" / "arc3_goal_preference_v1" / "manifest.json"
)
CONTROL_ACTIONS = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")
CONTROL_IDS = {name: action_id for action_id, name in ACTION_NAMES.items()}
ACTION_RE = re.compile(r"^(UP|DOWN|LEFT|RIGHT|INTERACT)$")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _axis(points: list[tuple[int, int]]) -> float:
    if not points:
        return 0.0
    return float(np.std([point[0] for point in points]) + np.std([point[1] for point in points]))


def _candidate_features(
    board: np.ndarray,
    action: str,
    recent_actions: list[str],
) -> dict[str, Any]:
    """Compact observable features; no game identity or checkpoint coordinates."""

    counts = Counter(int(value) for value in board.flat)
    background = counts.most_common(1)[0][0]
    foreground = board != background
    height, width = board.shape
    interior_board = (
        board[2:-2, 2:-2]
        if height > 4 and width > 4
        else board
    )
    interior = interior_board != background
    ys, xs = np.nonzero(interior)
    action_id = CONTROL_IDS[action]
    history = [
        CONTROL_IDS[value]
        for value in recent_actions
        if value in CONTROL_IDS
    ]
    return {
        "action_id": action_id,
        "action_one_hot": [int(action_id == value) for value in range(1, 6)],
        "recent_action_count": len(history),
        "recent_same": history.count(action_id),
        "recent_same_fraction": history.count(action_id) / max(1, len(history)),
        "recent_unique_actions": len(set(history)),
        "last_same": int(bool(history) and history[-1] == action_id),
        "last_inverse": int(
            bool(history)
            and {
                history[-1],
                action_id,
            }
            in ({1, 2}, {3, 4})
        ),
        "board_shape": [height, width],
        "background_color": background,
        "foreground_cells": int(interior.sum()),
        "foreground_ratio": float(interior.mean()) if interior.size else 0.0,
        "color_count": len(counts),
        "foreground_color_count": len(
            {
                int(value)
                for value in interior_board.flat
                if int(value) != background
            }
        ),
        "foreground_std_x": _axis(list(zip(ys.tolist(), xs.tolist()))),
    }


def _transition_record(
    *,
    route: dict[str, Any],
    checkpoint: dict[str, int],
    replay: dict[str, Any],
    split: str,
    action: str,
    probe_timeout: float,
) -> dict[str, Any]:
    game = copy.deepcopy(replay["snapshots"][checkpoint["action_index"]])
    frame_index = checkpoint["frame_index"]
    before = np.asarray(replay["frames"][frame_index], dtype=np.int16)
    before_level = int(checkpoint["level"])
    level_before_score = int(getattr(game, "_score", 0) or 0)
    start = checkpoint["level_start"]
    recent_actions = [
        str(value)
        for value in replay["actions"][max(1, frame_index - 15) : frame_index + 1]
    ]
    record: dict[str, Any] = {
        "schema_version": 1,
        "record_id": (
            f"{route['game_name']}:{checkpoint['level']}:"
            f"{checkpoint['offset']}:{action}"
        ),
        "game": route["game_name"],
        "game_id": route["game_id"],
        "source_family": "official_public_environment",
        "source_route_license": "CC-BY-4.0",
        "training_allowed": True,
        "split": split,
        "level": before_level,
        "checkpoint_offset": checkpoint["offset"],
        "action_index": checkpoint["action_index"],
        "state_hash_full": grid_digest(before.tolist()),
        "board_ascii": "\n".join(
            "".join(f"{int(value):X}"[-1] for value in row)
            for row in before.tolist()
        ),
        "action": action,
        "available_actions": _available_control_names(route),
        "recent_actions": recent_actions,
        "features": _candidate_features(
            before,
            action,
            recent_actions,
        ),
        "probe_error": None,
        "effect_class": "unknown",
        "changed_cells": None,
        "changed_bbox": None,
        "gameplay_changed": None,
        "level_completed": False,
        "actual_next_action": (
            replay["actions"][frame_index + 1]
            if frame_index + 1 < len(replay["actions"])
            else None
        ),
        "is_route_next_action": False,
    }
    try:
        result = _perform_action_with_timeout(
            game,
            _render_action(action),
            probe_timeout,
        )
        after = _result_grid(result)
        if after is None:
            raise RuntimeError("counterfactual action returned no frame")
        after_level = int(getattr(game, "_score", 0) or 0) + 1
        observed = effect_class(
            before.tolist(),
            after.tolist(),
            level_before=before_level,
            level_after=after_level,
            result={
                "level_completed": after_level > before_level,
            },
        )
        record.update(
            {
                "state_hash_after": grid_digest(after.tolist()),
                "effect_class": observed["effect"],
                "changed_cells": observed["changed_cells"],
                "changed_bbox": observed["bbox"],
                "gameplay_changed": observed["gameplay_changed"],
                "level_completed": after_level > before_level,
                "level_after": after_level,
            }
        )
    except Exception as exc:
        record["probe_error"] = repr(exc)
    record["is_route_next_action"] = (
        record["actual_next_action"] is not None
        and _normalize_action(record["actual_next_action"]) == action
    )
    return record


def _split_map() -> dict[str, str]:
    payload = json.loads(PREFERENCE_MANIFEST.read_text(encoding="utf-8"))
    result = {}
    for split in ("train", "validation"):
        for game in payload["games"][split]:
            result[str(game)] = split
    return result


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def build_game(
    route: dict[str, Any],
    *,
    dataset: Path,
    output: Path,
    offsets: tuple[int, ...],
    probe_timeout: float,
    split: str,
    force: bool,
) -> dict[str, Any]:
    game = str(route["game_name"])
    game_dir = output / "games"
    record_path = game_dir / f"{game}.jsonl"
    manifest_path = game_dir / f"{game}.manifest.json"
    if record_path.exists() and manifest_path.exists() and not force:
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        return existing
    checkpoints = _checkpoint_indices(route, offsets)
    replay = _replay_route(
        route,
        dataset,
        {item["action_index"] for item in checkpoints},
    )
    records = []
    errors = 0
    available_controls = [
        action
        for action in CONTROL_ACTIONS
        if action in {str(value).upper() for value in (_available_control_names(route) or [])}
    ]
    for checkpoint in checkpoints:
        for action in available_controls:
            record = _transition_record(
                route=route,
                checkpoint=checkpoint,
                replay=replay,
                split=split,
                action=action,
                probe_timeout=probe_timeout,
            )
            errors += int(bool(record["probe_error"]))
            records.append(record)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = record_path.with_suffix(".jsonl.tmp")
    temporary.write_text(
        "".join(
            json.dumps(item, sort_keys=True) + "\n"
            for item in records
        ),
        encoding="utf-8",
    )
    temporary.replace(record_path)
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "game": game,
        "game_id": route["game_id"],
        "split": split,
        "checkpoints": len(checkpoints),
        "available_actions": available_controls,
        "records": len(records),
        "probe_errors": errors,
        "record_path": str(record_path),
        "record_sha256": _sha256(record_path),
    }
    _write_json(manifest_path, manifest)
    return manifest


def build_manifest(output: Path) -> dict[str, Any]:
    game_manifests = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((output / "games").glob("*.manifest.json"))
    ]
    records = sum(int(item.get("records") or 0) for item in game_manifests)
    errors = sum(int(item.get("probe_errors") or 0) for item in game_manifests)
    record_ids = set()
    duplicate_ids = 0
    effect_counts: Counter[str] = Counter()
    split_by_game = {
        str(item["game"]): str(item["split"])
        for item in game_manifests
    }
    invalid_splits = 0
    non_control_actions = 0
    for path in sorted((output / "games").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            record_id = str(item.get("record_id") or "")
            duplicate_ids += int(record_id in record_ids)
            record_ids.add(record_id)
            effect_counts[str(item.get("effect_class") or "unknown")] += 1
            invalid_splits += int(
                split_by_game.get(str(item.get("game")))
                != item.get("split")
            )
            non_control_actions += int(
                item.get("action") not in CONTROL_ACTIONS
            )
    train_games = {
        item["game"] for item in game_manifests if item["split"] == "train"
    }
    validation_games = {
        item["game"]
        for item in game_manifests
        if item["split"] == "validation"
    }
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "arc3_public_counterfactual_v1",
        "claim_boundary": (
            "One-step official-public counterfactual effects, not hidden data "
            "or a complete-game score validation set."
        ),
        "source": {
            "environment_files": "official competition public environments",
            "routes": "maoxin123/arc3-25-optimal-solutions",
            "route_license": "CC-BY-4.0",
        },
        "games": game_manifests,
        "counts": {
            "games": len(game_manifests),
            "checkpoints": sum(
                int(item.get("checkpoints") or 0)
                for item in game_manifests
            ),
            "records": records,
            "probe_errors": errors,
        },
        "splits": {
            split: [
                item["game"]
                for item in game_manifests
                if item.get("split") == split
            ]
            for split in ("train", "validation")
        },
        "integrity": {
            "training_allowed": True,
            "hidden_data_used": False,
            "parametric_or_skyfall_training": False,
            "non_counterfactual_negative_assumption": False,
            "duplicate_record_ids": duplicate_ids,
            "invalid_split_records": invalid_splits,
            "train_validation_game_overlap": sorted(
                train_games & validation_games
            ),
            "non_control_actions": non_control_actions,
            "effect_counts": dict(effect_counts),
            "ok": (
                duplicate_ids == 0
                and invalid_splits == 0
                and not (train_games & validation_games)
                and non_control_actions == 0
                and errors == 0
            ),
        },
    }
    _write_json(output / "manifest.json", manifest)
    return manifest


def run(
    *,
    dataset: Path = DEFAULT_DATASET,
    output: Path = DEFAULT_OUTPUT,
    offsets: tuple[int, ...] = CHECKPOINT_OFFSETS,
    probe_timeout: float = 0.5,
    selected_games: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    routes_path = dataset / "all_25_optimal_routes.json"
    routes = json.loads(routes_path.read_text(encoding="utf-8"))
    split_map = _split_map()
    if selected_games:
        missing = sorted(set(selected_games) - set(routes))
        if missing:
            raise ValueError(f"unknown games: {', '.join(missing)}")
        routes = {
            game: routes[game]
            for game in selected_games
        }
    for game, route in sorted(routes.items()):
        split = split_map.get(game)
        if split is None:
            raise ValueError(f"missing split for {game}")
        manifest = build_game(
            route,
            dataset=dataset,
            output=output,
            offsets=offsets,
            probe_timeout=probe_timeout,
            split=split,
            force=force,
        )
        print(
            f"counterfactual {game}: {manifest['records']} records, "
            f"{manifest['probe_errors']} errors",
            file=sys.stderr,
            flush=True,
        )
    return build_manifest(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--offsets",
        type=int,
        nargs="+",
        default=list(CHECKPOINT_OFFSETS),
    )
    parser.add_argument("--probe-timeout", type=float, default=0.5)
    parser.add_argument("--games", nargs="+")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    report = run(
        dataset=args.dataset.resolve(),
        output=args.output.resolve(),
        offsets=tuple(sorted(set(max(1, int(value)) for value in args.offsets))),
        probe_timeout=max(0.05, float(args.probe_timeout)),
        selected_games=args.games,
        force=args.force,
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
