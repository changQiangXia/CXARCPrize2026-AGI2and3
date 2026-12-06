"""Exact-engine evaluation of a deterministic observed-frontier explorer.

Run this module with the isolated parametric environment interpreter:

``external/arc-agi-parametric-25/.venv/bin/python -m src.arc3_frontier_explorer``

The panel is evaluation-only. This script never derives training data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import statistics
import sys
import time
import warnings
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_counterfactual_effect import (
    CounterfactualEffectModel,
    rank_control_actions,
)
from src.arc3_counterfactual_effect_trees import (
    CounterfactualEffectTreeModel,
    control_effect_probabilities,
)
from src.arc3_click_effect import ClickEffectModel, rank_clicks
from src.arc3_click_route_model import RouteClickModel, rank_route_clicks


COUNTERFACTUAL_MODEL_PATH = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL_PATH = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"
COUNTERFACTUAL_TREE_MODEL_PATH = (
    ROOT / "models" / "arc3_counterfactual_effect_extratrees_v1.json"
)
ROUTE_CLICK_MODEL_PATH = (
    ROOT / "models" / "arc3_click_route_equivalence_v1.json"
)


def _grid(frame: Any) -> np.ndarray:
    frames = list(getattr(frame, "frame", []) or [])
    if not frames:
        return np.zeros((0, 0), dtype=np.int8)
    return np.asarray(frames[-1], dtype=np.int8)


def _level(frame: Any) -> int:
    return max(0, int(getattr(frame, "levels_completed", 0) or 0))


def _state_key(grid: np.ndarray, border: int = 2) -> str:
    if grid.ndim != 2 or not grid.size:
        return "empty"
    rows = grid[border:-border] if grid.shape[0] > border * 2 else grid
    cols = border if grid.shape[1] > border * 2 else 0
    end_cols = grid.shape[1] - border if cols else grid.shape[1]
    cropped = np.ascontiguousarray(rows[:, cols:end_cols])
    return hashlib.sha256(cropped.tobytes()).hexdigest()[:20]


def _components(
    grid: np.ndarray,
    *,
    border: int = 2,
    limit: int = 12,
) -> list[tuple[int, int, int, int]]:
    """Return compact foreground component centers ``(row, col, area, color)``."""

    if grid.ndim != 2 or not grid.size:
        return []
    height, width = grid.shape
    values, counts = np.unique(grid, return_counts=True)
    background = int(values[int(np.argmax(counts))])
    seen = np.zeros(grid.shape, dtype=bool)
    found: list[tuple[int, int, int, int]] = []
    for row in range(border, max(border, height - border)):
        for col in range(border, max(border, width - border)):
            if seen[row, col] or int(grid[row, col]) == background:
                continue
            color = int(grid[row, col])
            queue = deque([(row, col)])
            seen[row, col] = True
            cells = []
            while queue:
                current_row, current_col = queue.popleft()
                cells.append((current_row, current_col))
                for next_row, next_col in (
                    (current_row - 1, current_col),
                    (current_row + 1, current_col),
                    (current_row, current_col - 1),
                    (current_row, current_col + 1),
                ):
                    if (
                        0 <= next_row < height
                        and 0 <= next_col < width
                        and not seen[next_row, next_col]
                        and int(grid[next_row, next_col]) == color
                    ):
                        seen[next_row, next_col] = True
                        queue.append((next_row, next_col))
            if not cells:
                continue
            rows = [item[0] for item in cells]
            cols = [item[1] for item in cells]
            if (
                min(rows) < border
                or min(cols) < border
                or max(rows) >= height - border
                or max(cols) >= width - border
            ):
                continue
            center_row = round(sum(rows) / len(rows))
            center_col = round(sum(cols) / len(cols))
            found.append((center_row, center_col, len(cells), color))
    found.sort(key=lambda item: (-item[2], item[0], item[1], item[3]))
    unique = []
    seen_centers = set()
    for item in found:
        key = (item[0], item[1])
        if key in seen_centers:
            continue
        seen_centers.add(key)
        unique.append(item)
        if len(unique) >= limit:
            break
    return unique


def _role_components(
    grid: np.ndarray,
    *,
    border: int = 2,
    limit: int = 24,
) -> list[dict[str, Any]]:
    if grid.ndim != 2 or not grid.size:
        return []
    height, width = grid.shape
    values, counts = np.unique(grid, return_counts=True)
    background = int(values[int(np.argmax(counts))])
    seen = np.zeros(grid.shape, dtype=bool)
    found: list[dict[str, Any]] = []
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
                        0 <= next_row < height
                        and 0 <= next_col < width
                        and not seen[next_row, next_col]
                        and int(grid[next_row, next_col]) == color
                    ):
                        seen[next_row, next_col] = True
                        queue.append((next_row, next_col))
            rows = [item[0] for item in cells]
            cols = [item[1] for item in cells]
            min_row, max_row = min(rows), max(rows)
            min_col, max_col = min(cols), max(cols)
            normalized = tuple(
                sorted(
                    (item[0] - min_row, item[1] - min_col)
                    for item in cells
                )
            )
            found.append(
                {
                    "color": color,
                    "cells": frozenset(cells),
                    "area": len(cells),
                    "bbox": (min_col, min_row, max_col + 1, max_row + 1),
                    "center": (
                        round(sum(rows) / len(rows)),
                        round(sum(cols) / len(cols)),
                    ),
                    "signature": (color, normalized),
                    "border": (
                        min_row < border
                        or min_col < border
                        or max_row >= height - border
                        or max_col >= width - border
                    ),
                }
            )
    found.sort(key=lambda item: (-item["area"], item["center"]))
    return found[:limit]


def _role_movement(
    before: np.ndarray,
    after: np.ndarray,
    action_id: int,
) -> list[dict[str, Any]]:
    direction = {
        1: (-1, 0),
        2: (1, 0),
        3: (0, -1),
        4: (0, 1),
    }.get(action_id)
    if direction is None:
        return []
    expected_row, expected_col = direction
    after_components = _role_components(after)
    matches = []
    for left in _role_components(before):
        for right in after_components:
            if left["signature"] != right["signature"]:
                continue
            row_delta = right["center"][0] - left["center"][0]
            col_delta = right["center"][1] - left["center"][1]
            if not row_delta and not col_delta:
                continue
            if (
                (expected_row and row_delta * expected_row <= 0)
                or (expected_col and col_delta * expected_col <= 0)
            ):
                continue
            shifted = {
                (row + row_delta, col + col_delta)
                for row, col in left["cells"]
            }
            if shifted != set(right["cells"]):
                continue
            matches.append(
                {
                    "signature": left["signature"],
                    "delta": (row_delta, col_delta),
                }
            )
    matches.sort(key=lambda item: abs(item["delta"][0]) + abs(item["delta"][1]))
    return matches


def _candidates(frame: Any) -> list[dict[str, Any]]:
    grid = _grid(frame)
    available = [
        int(value)
        for value in (getattr(frame, "available_actions", []) or [])
    ]
    candidates: list[dict[str, Any]] = []
    for action_id in sorted(available):
        if action_id == 6:
            for row, col, area, color in _components(grid):
                candidates.append(
                    {
                        "action": action_id,
                        "data": {"x": col, "y": row},
                        "key": f"ACTION6:{row}:{col}",
                        "row": row,
                        "col": col,
                        "area": area,
                        "color": color,
                    }
                )
        else:
            candidates.append(
                {
                    "action": action_id,
                    "data": {},
                    "key": f"ACTION{action_id}",
                }
            )
    return candidates


def _panel_games(environment_dir: Path, panel: str) -> set[str]:
    if panel == "parametric":
        manifest = json.loads(
            (environment_dir / "arc3_lab_edition.json").read_text(
                encoding="utf-8"
            )
        )
        return {str(item) for item in manifest.get("games", [])}
    if panel == "skyfall":
        manifest = json.loads(
            (environment_dir / "arc3_lab_edition.json").read_text(
                encoding="utf-8"
            )
        )
        return {
            str(item["base_id"])
            for item in manifest.get("games", [])
        }
    raise ValueError(f"unknown panel: {panel}")


def _frontier_path(
    current: str,
    nodes: dict[str, dict[str, Any]],
    edges: dict[str, list[tuple[str, str]]],
    *,
    max_depth: int = 32,
) -> list[dict[str, Any]] | None:
    queue = deque([(current, [])])
    visited = {current}
    while queue:
        key, path = queue.popleft()
        node = nodes.get(key)
        if node is not None and path:
            if any(
                candidate["key"] not in node["tested"]
                for candidate in node["candidates"]
            ):
                return path
        if len(path) >= max_depth:
            continue
        for action_key, target in edges.get(key, []):
            if target in visited:
                continue
            visited.add(target)
            queue.append(
                (
                    target,
                    [
                        *path,
                        {
                            "action_key": action_key,
                            "target": target,
                        },
                    ],
                )
            )
    return None


def _run_frontier_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
) -> dict[str, Any]:
    from arcengine import GameState

    rng = random.Random(seed)
    frame = environment.reset()
    current_level = _level(frame)
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[str, list[tuple[str, str]]] = defaultdict(list)
    actions = 0
    graph_hits = 0
    graph_paths = 0
    graph_mismatches = 0
    fallbacks = 0
    level_history = [current_level]

    def reset_graph() -> None:
        nodes.clear()
        edges.clear()

    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            level_history.append(level)
            reset_graph()
        grid = _grid(frame)
        key = _state_key(grid)
        node = nodes.get(key)
        if node is None:
            node = {
                "grid": grid.copy(),
                "tested": set(),
                "candidates": _candidates(frame),
            }
            nodes[key] = node
        else:
            node["candidates"] = _candidates(frame)

        untested = [
            item
            for item in node["candidates"]
            if item["key"] not in node["tested"]
        ]
        selected = untested[0] if untested else None
        if selected is None:
            path = _frontier_path(key, nodes, edges)
            if path:
                selected = {
                    "action": int(path[0]["action_key"].split(":", 1)[0][6:]),
                    "data": {},
                    "key": str(path[0]["action_key"]),
                    "graph_path": path,
                }
                if ":" in selected["key"]:
                    _, row, col = selected["key"].split(":")
                    selected["data"] = {"y": int(row), "x": int(col)}
                graph_paths += 1
        if selected is None:
            available = [
                int(value)
                for value in (getattr(frame, "available_actions", []) or [])
            ]
            if not available:
                break
            action_id = available[
                (int(key[:8], 16) + actions) % len(available)
            ]
            data = {}
            if action_id == 6:
                row, col, _, _ = _components(
                    grid,
                    limit=1,
                )[0] if _components(grid, limit=1) else (
                    grid.shape[0] // 2,
                    grid.shape[1] // 2,
                    0,
                    0,
                )
                data = {"x": col, "y": row}
            selected = {
                "action": action_id,
                "data": data,
                "key": (
                    f"ACTION6:{data.get('y')}:{data.get('x')}"
                    if action_id == 6
                    else f"ACTION{action_id}"
                ),
            }
            fallbacks += 1

        node["tested"].add(selected["key"])
        from arcengine import GameAction

        next_frame = environment.step(
            GameAction.from_id(selected["action"]),
            data=dict(selected["data"]),
        )
        actions += 1
        next_key = _state_key(_grid(next_frame))
        if next_key != key:
            graph_hits += int(next_key not in nodes)
        edges[key].append((selected["key"], next_key))
        if "graph_path" in selected and next_key != selected["graph_path"][0]["target"]:
            graph_mismatches += 1
        frame = next_frame

    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "nodes": len(nodes),
        "edges": sum(len(items) for items in edges.values()),
        "graph_paths": graph_paths,
        "graph_mismatches": graph_mismatches,
        "fallbacks": fallbacks,
        "graph_hits": graph_hits,
        "level_history": level_history,
    }


def _run_random_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        candidates = _candidates(frame)
        if not candidates:
            break
        selected = candidates[rng.randrange(len(candidates))]
        frame = environment.step(
            GameAction.from_id(selected["action"]),
            data=dict(selected["data"]),
        )
        actions += 1
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
    }


def _run_tree_veto_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
    model: CounterfactualEffectTreeModel,
    threshold: float,
) -> dict[str, Any]:
    """Apply a rare high-specificity veto on top of the random control."""

    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    recent_action_ids: list[int] = []
    vetoes = 0
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        candidates = _candidates(frame)
        if not candidates:
            break
        selected = candidates[rng.randrange(len(candidates))]
        action_id = int(selected["action"])
        controls = sorted(
            {
                int(item["action"])
                for item in candidates
                if 1 <= int(item["action"]) <= 5
            }
        )
        if action_id in controls and len(controls) > 1:
            probabilities = control_effect_probabilities(
                model,
                _grid(frame),
                controls,
                recent_action_ids,
            )
            if probabilities.get(action_id, 1.0) < threshold:
                safe = [
                    candidate
                    for candidate in controls
                    if probabilities.get(candidate, 1.0) >= threshold
                ]
                if safe:
                    selected = {
                        "action": max(
                            safe,
                            key=lambda candidate: (
                                probabilities[candidate],
                                -candidate,
                            ),
                        ),
                        "data": {},
                        "key": "",
                    }
                    selected["key"] = f"ACTION{int(selected['action'])}"
                    action_id = int(selected["action"])
                    vetoes += 1
        recent_action_ids.append(action_id)
        recent_action_ids[:] = recent_action_ids[-16:]
        frame = environment.step(
            GameAction.from_id(action_id),
            data=dict(selected["data"]),
        )
        actions += 1
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "vetoes": vetoes,
        "veto_threshold": threshold,
        "seed": seed,
    }


def _run_stable_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    frame = environment.reset()
    actions = 0
    candidate_index = 0
    last_action_key: str | None = None
    previous_key = _state_key(_grid(frame))
    previous_level = _level(frame)
    switches = 0
    continuations = 0
    levels = [previous_level]
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        candidates = _candidates(frame)
        if not candidates:
            break
        level = _level(frame)
        if level != previous_level:
            previous_level = level
            candidate_index = 0
            last_action_key = None
            levels.append(level)
        selected = None
        if last_action_key is not None:
            selected = next(
                (
                    item
                    for item in candidates
                    if item["key"] == last_action_key
                ),
                None,
            )
            if selected is not None:
                continuations += 1
        if selected is None:
            selected = candidates[candidate_index % len(candidates)]
            switches += 1
        current_key = _state_key(_grid(frame))
        next_frame = environment.step(
            GameAction.from_id(selected["action"]),
            data=dict(selected["data"]),
        )
        actions += 1
        next_key = _state_key(_grid(next_frame))
        effective = next_key != current_key
        if effective:
            last_action_key = selected["key"]
        else:
            last_action_key = None
            candidate_index += 1
        frame = next_frame
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "continuations": continuations,
        "switches": switches,
        "level_history": levels,
        "seed": seed,
    }


def _run_role_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    current_level = _level(frame)
    previous_grid = _grid(frame)
    previous_action: int | None = None
    active_signature: tuple[Any, ...] | None = None
    target_signature: tuple[Any, ...] | None = None
    tested: dict[str, set[str]] = defaultdict(set)
    movement_support = 0
    target_clicks = 0
    interactions = 0
    fallbacks = 0
    level_history = [current_level]

    def direction_action(
        active_center: tuple[int, int],
        target_center: tuple[int, int],
        available: set[int],
    ) -> int | None:
        row_delta = target_center[0] - active_center[0]
        col_delta = target_center[1] - active_center[1]
        ordered = []
        if abs(row_delta) >= abs(col_delta):
            ordered.extend(
                [
                    (2 if row_delta > 0 else 1, abs(row_delta)),
                    (4 if col_delta > 0 else 3, abs(col_delta)),
                ]
            )
        else:
            ordered.extend(
                [
                    (4 if col_delta > 0 else 3, abs(col_delta)),
                    (2 if row_delta > 0 else 1, abs(row_delta)),
                ]
            )
        return next(
            (
                action_id
                for action_id, delta in ordered
                if delta and action_id in available
            ),
            None,
        )

    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            level_history.append(level)
            active_signature = None
            target_signature = None
            tested.clear()
        grid = _grid(frame)
        components = _role_components(grid)
        if previous_action is not None:
            matches = _role_movement(previous_grid, grid, previous_action)
            if matches:
                active_signature = matches[0]["signature"]
                movement_support += 1
        available = {
            int(value)
            for value in (getattr(frame, "available_actions", []) or [])
        }
        interior = [item for item in components if not item["border"]]
        active = next(
            (
                item
                for item in interior
                if item["signature"] == active_signature
            ),
            None,
        )
        if active is None and interior:
            active = max(interior, key=lambda item: item["area"])
            active_signature = active["signature"]
        targets = [
            item
            for item in interior
            if item is not active
            and item["area"] <= 256
            and item["signature"] != active_signature
        ]
        target = next(
            (
                item
                for item in targets
                if item["signature"] == target_signature
            ),
            None,
        )
        if target is None and active is not None and targets:
            target = min(
                targets,
                key=lambda item: (
                    abs(item["center"][0] - active["center"][0])
                    + abs(item["center"][1] - active["center"][1]),
                    item["area"],
                    item["center"],
                ),
            )
            target_signature = target["signature"]
        selected: dict[str, Any] | None = None
        state_key = _state_key(grid)
        if active is not None and target is not None:
            distance = (
                abs(target["center"][0] - active["center"][0])
                + abs(target["center"][1] - active["center"][1])
            )
            if distance <= 1 and 5 in available:
                selected = {
                    "action": 5,
                    "data": {},
                    "key": "ACTION5",
                }
                interactions += 1
            else:
                action_id = direction_action(
                    active["center"],
                    target["center"],
                    available,
                )
                if action_id is not None:
                    selected = {
                        "action": action_id,
                        "data": {},
                        "key": f"ACTION{action_id}",
                    }
                elif 6 in available:
                    row, col = target["center"]
                    selected = {
                        "action": 6,
                        "data": {"x": col, "y": row},
                        "key": f"ACTION6:{row}:{col}",
                    }
                    target_clicks += 1
        if selected is None or selected["key"] in tested[state_key]:
            options = [
                item
                for item in _candidates(frame)
                if item["key"] not in tested[state_key]
            ]
            if options:
                selected = options[
                    (int(state_key[:8], 16) + actions + rng.randrange(len(options)))
                    % len(options)
                ]
                fallbacks += 1
            else:
                tested[state_key].clear()
                options = _candidates(frame)
                if not options:
                    break
                selected = options[rng.randrange(len(options))]
                fallbacks += 1
        tested[state_key].add(selected["key"])
        previous_grid = grid
        previous_action = int(selected["action"])
        frame = environment.step(
            GameAction.from_id(int(selected["action"])),
            data=dict(selected["data"]),
        )
        actions += 1
        if _state_key(_grid(frame)) == state_key:
            target_signature = None

    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "movement_support": movement_support,
        "target_clicks": target_clicks,
        "interactions": interactions,
        "fallbacks": fallbacks,
        "level_history": level_history,
        "seed": seed,
    }


def _run_counterfactual_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
    model: CounterfactualEffectModel,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    recent_action_ids: list[int] = []
    tested: dict[str, set[str]] = defaultdict(set)
    control_steps = 0
    fallback_steps = 0
    mean_probability = []
    previous_state = _state_key(_grid(frame))
    previous_action: int | None = None
    level_history = [_level(frame)]
    current_level = _level(frame)
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            level_history.append(level)
            tested.clear()
        grid = _grid(frame)
        state_key = _state_key(grid)
        available = {
            int(value)
            for value in (getattr(frame, "available_actions", []) or [])
        }
        controls = sorted(available & {1, 2, 3, 4, 5})
        selected: dict[str, Any] | None = None
        if controls:
            ranked = rank_control_actions(
                model,
                grid,
                controls,
                recent_action_ids,
            )
            ranked = [
                item
                for item in ranked
                if f"ACTION{item['action_id']}" not in tested[state_key]
            ]
            if ranked:
                top = ranked[0]
                selected = {
                    "action": int(top["action_id"]),
                    "data": {},
                    "key": f"ACTION{int(top['action_id'])}",
                }
                mean_probability.append(
                    float(top["effective_probability"])
                )
                control_steps += 1
        if selected is None:
            options = [
                item
                for item in _candidates(frame)
                if item["key"] not in tested[state_key]
            ]
            if not options:
                tested[state_key].clear()
                options = _candidates(frame)
            if not options:
                break
            selected = options[rng.randrange(len(options))]
            fallback_steps += 1
        tested[state_key].add(selected["key"])
        previous_action = int(selected["action"])
        recent_action_ids.append(previous_action)
        recent_action_ids[:] = recent_action_ids[-16:]
        frame = environment.step(
            GameAction.from_id(previous_action),
            data=dict(selected["data"]),
        )
        actions += 1
        next_state = _state_key(_grid(frame))
        if next_state == previous_state:
            # Preserve a one-shot retry through a different candidate.
            tested[state_key].add(selected["key"])
        previous_state = next_state
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "control_steps": control_steps,
        "fallback_steps": fallback_steps,
        "mean_effective_probability": (
            statistics.mean(mean_probability)
            if mean_probability
            else None
        ),
        "level_history": level_history,
        "seed": seed,
    }


def _run_counterfactual_guarded_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
    model: CounterfactualEffectModel,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    recent_action_ids: list[int] = []
    tested: dict[str, set[str]] = defaultdict(set)
    vetoes = 0
    fallbacks = 0
    level_history = [_level(frame)]
    current_level = _level(frame)
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            level_history.append(level)
            tested.clear()
        grid = _grid(frame)
        state_key = _state_key(grid)
        candidates = [
            item
            for item in _candidates(frame)
            if item["key"] not in tested[state_key]
        ]
        if not candidates:
            tested[state_key].clear()
            candidates = _candidates(frame)
        if not candidates:
            break
        selected = candidates[rng.randrange(len(candidates))]
        controls = sorted(
            {
                int(item["action"])
                for item in _candidates(frame)
                if 1 <= int(item["action"]) <= 5
            }
        )
        if selected["action"] in controls and len(controls) > 1:
            ranked = rank_control_actions(
                model,
                grid,
                controls,
                recent_action_ids,
            )
            probability = {
                int(item["action_id"]): float(item["effective_probability"])
                for item in ranked
            }
            chosen_probability = probability.get(int(selected["action"]), 0.0)
            best = ranked[0]
            if (
                chosen_probability < 0.5
                and float(best["effective_probability"])
                > chosen_probability + 0.05
            ):
                selected = {
                    "action": int(best["action_id"]),
                    "data": {},
                    "key": f"ACTION{int(best['action_id'])}",
                }
                vetoes += 1
        if selected["key"] in tested[state_key]:
            fallbacks += 1
        tested[state_key].add(selected["key"])
        recent_action_ids.append(int(selected["action"]))
        recent_action_ids[:] = recent_action_ids[-16:]
        frame = environment.step(
            GameAction.from_id(int(selected["action"])),
            data=dict(selected["data"]),
        )
        actions += 1
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "effect_vetoes": vetoes,
        "fallbacks": fallbacks,
        "level_history": level_history,
        "seed": seed,
    }


def _run_click_model_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
    model: ClickEffectModel,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    click_reranks = 0
    fallbacks = 0
    tested: dict[str, set[str]] = defaultdict(set)
    recent_actions: list[str] = []
    level_history = [_level(frame)]
    current_level = _level(frame)
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            level_history.append(level)
            tested.clear()
        grid = _grid(frame)
        state_key = _state_key(grid)
        candidates = [
            item
            for item in _candidates(frame)
            if item["key"] not in tested[state_key]
        ]
        if not candidates:
            tested[state_key].clear()
            candidates = _candidates(frame)
        if not candidates:
            break
        selected = candidates[rng.randrange(len(candidates))]
        if int(selected["action"]) == 6:
            ranked = rank_clicks(
                model,
                grid,
                recent_actions=recent_actions,
                limit=10,
            )
            ranked = [
                item
                for item in ranked
                if f"ACTION6:{item['row']}:{item['col']}"
                not in tested[state_key]
            ]
            if ranked:
                top = ranked[0]
                updated = {
                    "action": 6,
                    "data": {"x": int(top["col"]), "y": int(top["row"])},
                    "key": f"ACTION6:{int(top['row'])}:{int(top['col'])}",
                }
                if updated["key"] != selected["key"]:
                    click_reranks += 1
                selected = updated
        if selected["key"] in tested[state_key]:
            fallbacks += 1
        tested[state_key].add(selected["key"])
        action_id = int(selected["action"])
        recent_actions.append(
            "MOUSE" if action_id == 6 else f"ACTION{action_id}"
        )
        recent_actions[:] = recent_actions[-16:]
        frame = environment.step(
            GameAction.from_id(action_id),
            data=dict(selected["data"]),
        )
        actions += 1
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "click_reranks": click_reranks,
        "fallbacks": fallbacks,
        "level_history": level_history,
        "seed": seed,
    }


def _run_route_click_model_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
    model: RouteClickModel,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    click_reranks = 0
    fallbacks = 0
    tested: dict[str, set[str]] = defaultdict(set)
    recent_actions: list[str] = []
    level_history = [_level(frame)]
    current_level = _level(frame)
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            tested.clear()
            level_history.append(level)
        grid = _grid(frame)
        state_key = _state_key(grid)
        candidates = [
            item
            for item in _candidates(frame)
            if item["key"] not in tested[state_key]
        ]
        if not candidates:
            tested[state_key].clear()
            candidates = _candidates(frame)
        if not candidates:
            break
        selected = candidates[rng.randrange(len(candidates))]
        if int(selected["action"]) == 6:
            ranked = rank_route_clicks(
                model,
                grid,
                recent_actions=recent_actions,
                limit=32,
            )
            ranked = [
                item
                for item in ranked
                if f"ACTION6:{item['row']}:{item['col']}"
                not in tested[state_key]
            ]
            if ranked:
                top = ranked[0]
                updated = {
                    "action": 6,
                    "data": {"x": int(top["col"]), "y": int(top["row"])},
                    "key": f"ACTION6:{int(top['row'])}:{int(top['col'])}",
                }
                if updated["key"] != selected["key"]:
                    click_reranks += 1
                selected = updated
        if selected["key"] in tested[state_key]:
            fallbacks += 1
        tested[state_key].add(selected["key"])
        action_id = int(selected["action"])
        recent_actions.append(
            "MOUSE" if action_id == 6 else f"ACTION{action_id}"
        )
        recent_actions[:] = recent_actions[-16:]
        frame = environment.step(
            GameAction.from_id(action_id),
            data=dict(selected["data"]),
        )
        actions += 1
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "click_reranks": click_reranks,
        "fallbacks": fallbacks,
        "level_history": level_history,
        "seed": seed,
    }


def _run_model_routed_game(
    environment: Any,
    *,
    max_actions: int,
    seed: int,
    control_model: CounterfactualEffectModel,
    click_model: ClickEffectModel,
) -> dict[str, Any]:
    from arcengine import GameAction, GameState

    rng = random.Random(seed)
    frame = environment.reset()
    actions = 0
    recent_action_ids: list[int] = []
    recent_actions: list[str] = []
    tested: dict[str, set[str]] = defaultdict(set)
    control_vetoes = 0
    click_reranks = 0
    fallbacks = 0
    level_history = [_level(frame)]
    current_level = _level(frame)
    while (
        actions < max_actions
        and frame.state not in (GameState.WIN, GameState.GAME_OVER)
    ):
        level = _level(frame)
        if level != current_level:
            current_level = level
            level_history.append(level)
            tested.clear()
        grid = _grid(frame)
        state_key = _state_key(grid)
        candidates = [
            item
            for item in _candidates(frame)
            if item["key"] not in tested[state_key]
        ]
        if not candidates:
            tested[state_key].clear()
            candidates = _candidates(frame)
        if not candidates:
            break
        selected = candidates[rng.randrange(len(candidates))]
        action_id = int(selected["action"])
        controls = sorted(
            {
                int(item["action"])
                for item in _candidates(frame)
                if 1 <= int(item["action"]) <= 5
            }
        )
        if action_id in controls and len(controls) > 1:
            ranked = rank_control_actions(
                control_model,
                grid,
                controls,
                recent_action_ids,
            )
            probabilities = {
                int(item["action_id"]): float(item["effective_probability"])
                for item in ranked
            }
            chosen_probability = probabilities.get(action_id, 0.0)
            best = ranked[0]
            if (
                chosen_probability < 0.5
                and float(best["effective_probability"])
                > chosen_probability + 0.05
            ):
                selected = {
                    "action": int(best["action_id"]),
                    "data": {},
                    "key": f"ACTION{int(best['action_id'])}",
                }
                action_id = int(selected["action"])
                control_vetoes += 1
        elif action_id == 6:
            ranked = rank_clicks(
                click_model,
                grid,
                recent_actions=recent_actions,
                limit=10,
            )
            ranked = [
                item
                for item in ranked
                if f"ACTION6:{item['row']}:{item['col']}"
                not in tested[state_key]
            ]
            if ranked:
                top = ranked[0]
                updated = {
                    "action": 6,
                    "data": {"x": int(top["col"]), "y": int(top["row"])},
                    "key": f"ACTION6:{int(top['row'])}:{int(top['col'])}",
                }
                if updated["key"] != selected["key"]:
                    click_reranks += 1
                selected = updated
        if selected["key"] in tested[state_key]:
            fallbacks += 1
        tested[state_key].add(selected["key"])
        action_id = int(selected["action"])
        recent_action_ids.append(action_id)
        recent_action_ids[:] = recent_action_ids[-16:]
        recent_actions.append(
            "MOUSE" if action_id == 6 else f"ACTION{action_id}"
        )
        recent_actions[:] = recent_actions[-16:]
        frame = environment.step(
            GameAction.from_id(action_id),
            data=dict(selected["data"]),
        )
        actions += 1
    return {
        "actions": actions,
        "levels_completed": _level(frame),
        "state": str(frame.state),
        "control_vetoes": control_vetoes,
        "click_reranks": click_reranks,
        "fallbacks": fallbacks,
        "level_history": level_history,
        "seed": seed,
    }


def run_policy(
    environment_dir: Path,
    *,
    panel: str,
    policy: str,
    max_actions: int,
    seed: int,
) -> dict[str, Any]:
    from arc_agi import Arcade, OperationMode

    allowed = _panel_games(environment_dir, panel)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environment_dir),
    )
    infos = {
        info.game_id.split("-", 1)[0]: info
        for info in arcade.get_environments()
        if info.game_id.split("-", 1)[0] in allowed
    }
    if not infos:
        raise RuntimeError(f"no {panel} games found")
    card = arcade.open_scorecard()
    games = []
    started = time.monotonic()
    counterfactual_model = (
        CounterfactualEffectModel.load(COUNTERFACTUAL_MODEL_PATH)
        if policy in {"counterfactual", "counterfactual_guarded"}
        else None
    )
    click_model = (
        ClickEffectModel.load(CLICK_MODEL_PATH)
        if policy == "click_model"
        else None
    )
    routed_control_model = (
        CounterfactualEffectModel.load(COUNTERFACTUAL_MODEL_PATH)
        if policy == "model_routed"
        else None
    )
    routed_click_model = (
        ClickEffectModel.load(CLICK_MODEL_PATH)
        if policy == "model_routed"
        else None
    )
    tree_control_model = (
        CounterfactualEffectTreeModel.load(
            COUNTERFACTUAL_TREE_MODEL_PATH
        )
        if policy == "tree_veto"
        else None
    )
    route_click_model = (
        RouteClickModel.load(ROUTE_CLICK_MODEL_PATH)
        if policy == "route_click_model"
        else None
    )
    for index, game_id in enumerate(sorted(infos)):
        environment = arcade.make(
            infos[game_id].game_id,
            scorecard_id=card,
        )
        if policy == "frontier":
            result = _run_frontier_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
            )
        elif policy == "random":
            result = _run_random_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
            )
        elif policy == "stable":
            result = _run_stable_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
            )
        elif policy == "role":
            result = _run_role_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
            )
        elif policy == "counterfactual":
            result = _run_counterfactual_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
                model=counterfactual_model,
            )
        elif policy == "counterfactual_guarded":
            result = _run_counterfactual_guarded_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
                model=counterfactual_model,
            )
        elif policy == "click_model":
            result = _run_click_model_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
                model=click_model,
            )
        elif policy == "model_routed":
            result = _run_model_routed_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
                control_model=routed_control_model,
                click_model=routed_click_model,
            )
        elif policy == "tree_veto":
            result = _run_tree_veto_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
                model=tree_control_model,
                threshold=0.05,
            )
        elif policy == "route_click_model":
            result = _run_route_click_model_game(
                environment,
                max_actions=max_actions,
                seed=seed + index,
                model=route_click_model,
            )
        else:
            raise ValueError(f"unknown policy: {policy}")
        result["game"] = game_id
        games.append(result)
    scorecard = arcade.close_scorecard(card)
    payload = json.loads(str(scorecard)) if scorecard is not None else {}
    environments = {
        str(item.get("id", "")).split("-", 1)[0]: item
        for item in payload.get("environments", [])
    }
    for game in games:
        environment = environments.get(game["game"], {})
        game["score"] = float(environment.get("score") or 0.0)
        game["level_count"] = int(environment.get("level_count") or 0)
    return {
        "panel": panel,
        "policy": policy,
        "max_actions_per_game": max_actions,
        "seed": seed,
        "games": games,
        "games_count": len(games),
        "levels_completed": sum(
            int(game.get("levels_completed") or 0)
            for game in games
        ),
        "mean_score": statistics.mean(
            [game.get("score", 0.0) for game in games]
        ),
        "positive_games": sum(game.get("score", 0.0) > 0 for game in games),
        "elapsed_seconds": time.monotonic() - started,
        "scorecard_total_actions": int(payload.get("total_actions") or 0),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--environment-dir",
        type=Path,
        default=ROOT / "external" / "parametric_env_seed10000",
    )
    parser.add_argument("--panel", choices=("parametric", "skyfall"), default="parametric")
    parser.add_argument(
        "--policy",
        choices=(
            "frontier",
            "stable",
            "role",
            "counterfactual",
            "counterfactual_guarded",
            "click_model",
            "model_routed",
            "tree_veto",
            "route_click_model",
            "random",
            "both",
            "all",
            "role_vs_random",
            "counterfactual_vs_random",
            "counterfactual_guarded_vs_random",
            "click_model_vs_random",
            "model_routed_vs_random",
            "tree_veto_vs_random",
            "route_click_model_vs_random",
        ),
        default="both",
    )
    parser.add_argument("--max-actions", type=int, default=300)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[20261025],
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_FRONTIER_EXPLORER_AUDIT.json",
    )
    args = parser.parse_args()
    warnings.simplefilter("ignore")
    logging.disable(logging.INFO)
    if args.policy == "both":
        policies = ["frontier", "random"]
    elif args.policy == "all":
        policies = ["frontier", "stable", "role", "random"]
    elif args.policy == "role_vs_random":
        policies = ["role", "random"]
    elif args.policy == "counterfactual_vs_random":
        policies = ["counterfactual", "random"]
    elif args.policy == "counterfactual_guarded_vs_random":
        policies = ["counterfactual_guarded", "random"]
    elif args.policy == "click_model_vs_random":
        policies = ["click_model", "random"]
    elif args.policy == "model_routed_vs_random":
        policies = ["model_routed", "random"]
    elif args.policy == "tree_veto_vs_random":
        policies = ["tree_veto", "random"]
    elif args.policy == "route_click_model_vs_random":
        policies = ["route_click_model", "random"]
    else:
        policies = [args.policy]
    runs = [
        run_policy(
            args.environment_dir.resolve(),
            panel=args.panel,
            policy=policy,
            max_actions=max(1, int(args.max_actions)),
            seed=int(seed),
        )
        for seed in args.seeds
        for policy in policies
    ]
    comparisons = {}
    if "random" in policies and len(policies) > 1:
        by_key = {
            (run["policy"], run["seed"], game["game"]): game
            for run in runs
            for game in run["games"]
        }
        for policy in policies:
            if policy == "random":
                continue
            policy_deltas = []
            policy_level_deltas = []
            for seed in args.seeds:
                games = {
                    game["game"]
                    for run in runs
                    if run["seed"] == seed and run["policy"] == policy
                    for game in run["games"]
                }
                for game in sorted(games):
                    treated = by_key[(policy, seed, game)]
                    control = by_key[("random", seed, game)]
                    policy_deltas.append(
                        treated["score"] - control["score"]
                    )
                    policy_level_deltas.append(
                        treated["levels_completed"]
                        - control["levels_completed"]
                    )
            comparisons[policy] = {
                "pairs": len(policy_deltas),
                "mean_score_delta_minus_random": statistics.mean(
                    policy_deltas
                ),
                "mean_level_delta_minus_random": statistics.mean(
                    policy_level_deltas
                ),
                "net_level_delta": sum(policy_level_deltas),
                "score_win_tie_loss": {
                    "win": sum(value > 0 for value in policy_deltas),
                    "tie": sum(value == 0 for value in policy_deltas),
                    "loss": sum(value < 0 for value in policy_deltas),
                },
                "decision": (
                    "candidate_fallback_signal"
                    if (
                        statistics.mean(policy_deltas) > 0
                        and sum(policy_level_deltas) > 0
                    )
                    else "reject_as_standalone_fallback"
                ),
            }
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "environment_dir": str(args.environment_dir.resolve()),
        "training_allowed": False,
        "claim_boundary": (
            "Exact local evaluation panel. Does not estimate hidden Kaggle "
            "score and is not used to train the candidate."
        ),
        "comparisons": comparisons,
        "runs": runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "comparisons": comparisons,
                "runs": [
                    {
                        key: value
                        for key, value in run.items()
                        if key != "games"
                    }
                    for run in runs
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
