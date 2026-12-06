"""Build real one-step click counterfactuals on official public ARC3 games."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import effect_class, grid_digest
from src.audit_arc3_optimal_route_rankings import (
    CHECKPOINT_OFFSETS,
    DEFAULT_DATASET,
    _checkpoint_indices,
    _mouse_coordinate,
    _perform_action_with_timeout,
    _render_action,
    _replay_route,
    _result_grid,
)


DEFAULT_OUTPUT = ROOT / "datasets" / "arc3_public_click_counterfactual_v1"
PREFERENCE_MANIFEST = (
    ROOT / "datasets" / "arc3_goal_preference_v1" / "manifest.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _components(
    grid: np.ndarray,
    *,
    border: int = 2,
    limit: int = 32,
) -> list[dict[str, Any]]:
    if grid.ndim != 2 or not grid.size:
        return []
    height, width = grid.shape
    counts = Counter(int(value) for value in grid.flat)
    background = counts.most_common(1)[0][0]
    seen = np.zeros(grid.shape, dtype=bool)
    result = []
    for row in range(height):
        for col in range(width):
            if seen[row, col] or int(grid[row, col]) == background:
                continue
            color = int(grid[row, col])
            queue = deque([(row, col)])
            seen[row, col] = True
            cells: set[tuple[int, int]] = set()
            while queue:
                current_row, current_col = queue.popleft()
                cells.add((current_row, current_col))
                for next_row, next_col in (
                    (current_row - 1, current_col),
                    (current_row + 1, current_col),
                    (current_row, current_col - 1),
                    (current_row, current_col + 1),
                ):
                    if (
                        next_row < 0
                        or next_row >= height
                        or next_col < 0
                        or next_col >= width
                        or seen[next_row, next_col]
                        or int(grid[next_row, next_col]) != color
                    ):
                        continue
                    seen[next_row, next_col] = True
                    queue.append((next_row, next_col))
            rows = [item[0] for item in cells]
            cols = [item[1] for item in cells]
            min_row, max_row = min(rows), max(rows)
            min_col, max_col = min(cols), max(cols)
            result.append(
                {
                    "color": color,
                    "cells": frozenset(cells),
                    "area": len(cells),
                    "bbox": (min_col, min_row, max_col + 1, max_row + 1),
                    "center": (
                        round(sum(rows) / len(rows)),
                        round(sum(cols) / len(cols)),
                    ),
                    "height": max_row - min_row + 1,
                    "width": max_col - min_col + 1,
                    "border_touch": (
                        min_row < border
                        or min_col < border
                        or max_row >= height - border
                        or max_col >= width - border
                    ),
                }
            )
    result.sort(key=lambda item: (-item["area"], item["center"]))
    return result[:limit]


def _click_candidates(
    board: np.ndarray,
    *,
    actual_next: str | None,
    limit: int,
) -> list[dict[str, Any]]:
    components = _components(board)
    points: list[tuple[int, int, str]] = []
    actual = _mouse_coordinate(actual_next or "")
    if actual is not None:
        points.append((actual[0], actual[1], "route_next_click"))
    for component in components:
        if component["border_touch"]:
            continue
        row, col = component["center"]
        points.append((row, col, "component_center"))
    unique = []
    seen = set()
    for row, col, source in points:
        key = (int(row), int(col))
        if key in seen:
            continue
        seen.add(key)
        unique.append({"row": key[0], "col": key[1], "source": source})
        if len(unique) >= max(2, limit):
            break
    return unique


def _candidate_features(
    board: np.ndarray,
    row: int,
    col: int,
    components: list[dict[str, Any]],
    recent_actions: list[str],
) -> dict[str, Any]:
    height, width = board.shape
    containing = next(
        (item for item in components if (row, col) in item["cells"]),
        None,
    )
    if containing is not None:
        area = containing["area"]
        component_height = containing["height"]
        component_width = containing["width"]
        color = containing["color"]
        center_row, center_col = containing["center"]
        same_color_count = sum(
            item["color"] == color for item in components
        )
        same_area_count = sum(
            item["area"] == area for item in components
        )
        component_count = len(components)
        relative_row = center_row / max(1, height - 1)
        relative_col = center_col / max(1, width - 1)
        nearest = min(
            (
                abs(item["center"][0] - row)
                + abs(item["center"][1] - col)
                for item in components
                if item is not containing
            ),
            default=height + width,
        )
        aligned = sum(
            item["center"][0] == row or item["center"][1] == col
            for item in components
            if item is not containing
        )
    else:
        area = 0
        component_height = 0
        component_width = 0
        color = int(board[row, col])
        same_color_count = int(np.sum(board == color))
        same_area_count = 0
        component_count = len(components)
        relative_row = row / max(1, height - 1)
        relative_col = col / max(1, width - 1)
        nearest = min(
            (
                abs(item["center"][0] - row)
                + abs(item["center"][1] - col)
                for item in components
            ),
            default=height + width,
        )
        aligned = sum(
            item["center"][0] == row or item["center"][1] == col
            for item in components
        )
    click_count = sum(
        str(value).upper().startswith("MOUSE") for value in recent_actions
    )
    return {
        "component_found": int(containing is not None),
        "component_area": area,
        "component_area_fraction": area / max(1, height * width),
        "component_height": component_height,
        "component_width": component_width,
        "component_aspect": component_width / max(1, component_height),
        "relative_row": relative_row,
        "relative_col": relative_col,
        "distance_center": (
            abs(center_row - row) / max(1, height)
            if containing is not None
            else 0.0
        )
        + (
            abs(center_col - col) / max(1, width)
            if containing is not None
            else 0.0
        ),
        "same_color_component_count": same_color_count,
        "same_area_component_count": same_area_count,
        "component_count": component_count,
        "nearest_component_distance": nearest / max(1, height + width),
        "aligned_component_count": aligned,
        "recent_click_count": click_count,
    }


def _record(
    *,
    route: dict[str, Any],
    checkpoint: dict[str, int],
    replay: dict[str, Any],
    split: str,
    candidate: dict[str, Any],
    probe_timeout: float,
) -> dict[str, Any]:
    frame_index = checkpoint["frame_index"]
    before = np.asarray(replay["frames"][frame_index], dtype=np.int16)
    before_level = int(checkpoint["level"])
    actual_next = (
        replay["actions"][frame_index + 1]
        if frame_index + 1 < len(replay["actions"])
        else None
    )
    recent_actions = [
        str(value)
        for value in replay["actions"][max(1, frame_index - 15) : frame_index + 1]
    ]
    components = _components(before)
    action = f"MOUSE(row={candidate['row']},col={candidate['col']})"
    record = {
        "schema_version": 1,
        "record_id": (
            f"{route['game_name']}:{checkpoint['level']}:"
            f"{checkpoint['offset']}:{candidate['row']}:{candidate['col']}"
        ),
        "game": route["game_name"],
        "game_id": route["game_id"],
        "source_family": "official_public_environment",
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
        "row": int(candidate["row"]),
        "col": int(candidate["col"]),
        "candidate_source": str(candidate["source"]),
        "recent_actions": recent_actions,
        "features": _candidate_features(
            before,
            int(candidate["row"]),
            int(candidate["col"]),
            components,
            recent_actions,
        ),
        "probe_error": None,
        "effect_class": "unknown",
        "changed_cells": None,
        "changed_bbox": None,
        "gameplay_changed": None,
        "level_completed": False,
        "actual_next_action": actual_next,
        "is_route_next_action": (
            actual_next is not None
            and _mouse_coordinate(actual_next) == (
                int(candidate["row"]),
                int(candidate["col"]),
            )
        ),
    }
    try:
        game = copy.deepcopy(replay["snapshots"][checkpoint["action_index"]])
        result = _perform_action_with_timeout(
            game,
            _render_action(action),
            probe_timeout,
        )
        after = _result_grid(result)
        if after is None:
            raise RuntimeError("click counterfactual returned no frame")
        after_level = int(getattr(game, "_score", 0) or 0) + 1
        observed = effect_class(
            before.tolist(),
            after.tolist(),
            level_before=before_level,
            level_after=after_level,
            result={"level_completed": after_level > before_level},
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
    return record


def _split_map() -> dict[str, str]:
    payload = json.loads(PREFERENCE_MANIFEST.read_text(encoding="utf-8"))
    return {
        str(game): split
        for split in ("train", "validation")
        for game in payload["games"][split]
    }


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
    max_candidates: int,
    split: str,
    force: bool,
) -> dict[str, Any]:
    game = str(route["game_name"])
    record_path = output / "games" / f"{game}.jsonl"
    manifest_path = output / "games" / f"{game}.manifest.json"
    if record_path.exists() and manifest_path.exists() and not force:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    checkpoints = _checkpoint_indices(route, offsets)
    replay = _replay_route(
        route,
        dataset,
        {item["action_index"] for item in checkpoints},
    )
    records = []
    errors = 0
    for checkpoint in checkpoints:
        frame_index = checkpoint["frame_index"]
        actual_next = (
            replay["actions"][frame_index + 1]
            if frame_index + 1 < len(replay["actions"])
            else None
        )
        board = np.asarray(replay["frames"][frame_index], dtype=np.int16)
        for candidate in _click_candidates(
            board,
            actual_next=actual_next,
            limit=max_candidates,
        ):
            item = _record(
                route=route,
                checkpoint=checkpoint,
                replay=replay,
                split=split,
                candidate=candidate,
                probe_timeout=probe_timeout,
            )
            errors += int(bool(item["probe_error"]))
            records.append(item)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = record_path.with_suffix(".jsonl.tmp")
    temporary.write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in records),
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
    ids = set()
    duplicates = 0
    effects = Counter()
    for path in sorted((output / "games").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            record_id = str(item["record_id"])
            duplicates += int(record_id in ids)
            ids.add(record_id)
            effects[str(item["effect_class"])] += 1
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
        "dataset": "arc3_public_click_counterfactual_v1",
        "claim_boundary": (
            "Executed click effects on official-public restored checkpoints; "
            "not hidden data and not a complete-game score estimate."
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
                int(item["checkpoints"]) for item in game_manifests
            ),
            "records": sum(int(item["records"]) for item in game_manifests),
            "probe_errors": sum(
                int(item["probe_errors"]) for item in game_manifests
            ),
        },
        "integrity": {
            "duplicate_record_ids": duplicates,
            "train_validation_game_overlap": sorted(
                train_games & validation_games
            ),
            "effect_counts": dict(effects),
            "hidden_data_used": False,
            "parametric_or_skyfall_training": False,
            "training_allowed": True,
            "ok": (
                duplicates == 0
                and not (train_games & validation_games)
                and all(item["probe_errors"] == 0 for item in game_manifests)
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
    max_candidates: int = 10,
    selected_games: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    routes = json.loads(
        (dataset / "all_25_optimal_routes.json").read_text(encoding="utf-8")
    )
    routes = {
        game: route
        for game, route in routes.items()
        if 6 in (route.get("available_actions") or [])
    }
    if selected_games:
        routes = {
            game: routes[game]
            for game in selected_games
            if game in routes
        }
    split_map = _split_map()
    for game, route in sorted(routes.items()):
        manifest = build_game(
            route,
            dataset=dataset,
            output=output,
            offsets=offsets,
            probe_timeout=probe_timeout,
            max_candidates=max_candidates,
            split=split_map[game],
            force=force,
        )
        print(
            f"click-counterfactual {game}: {manifest['records']} records, "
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
    parser.add_argument("--max-candidates", type=int, default=10)
    parser.add_argument("--games", nargs="+")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    report = run(
        dataset=args.dataset.resolve(),
        output=args.output.resolve(),
        offsets=tuple(sorted(set(max(1, int(value)) for value in args.offsets))),
        probe_timeout=max(0.05, float(args.probe_timeout)),
        max_candidates=max(2, int(args.max_candidates)),
        selected_games=args.games,
        force=args.force,
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
