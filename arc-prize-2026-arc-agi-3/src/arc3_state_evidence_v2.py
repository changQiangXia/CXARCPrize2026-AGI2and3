"""Compact, deterministic grid evidence for ARC-AGI-3 checkpoints."""

from __future__ import annotations

import hashlib
import re
from collections import Counter, deque
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

import numpy as np


COLOR_CHARS = "WwgGcBMPRbSYOrNp"


@dataclass(frozen=True)
class EvidenceConfig:
    enabled: bool = True
    max_chars: int = 1_200
    max_components: int = 5
    history_window: int = 8


def _grid(value: Any) -> np.ndarray:
    array = np.asarray(value, dtype=np.int16)
    if array.ndim != 2 or array.size == 0:
        raise ValueError("board must be a non-empty 2-D grid")
    return array


def _interior(grid: np.ndarray) -> np.ndarray:
    if min(grid.shape) <= 2:
        return grid
    return grid[1:-1, 1:-1]


def _bbox(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    rows, cols = np.nonzero(mask)
    if not rows.size:
        return None
    return (
        int(rows.min()),
        int(cols.min()),
        int(rows.max()),
        int(cols.max()),
    )


def _components_for_color(
    grid: np.ndarray,
    color: int,
) -> list[tuple[int, tuple[int, int, int, int], bytes]]:
    mask = grid == int(color)
    seen = np.zeros_like(mask, dtype=bool)
    found = []
    height, width = mask.shape
    for row, col in zip(*np.nonzero(mask)):
        if seen[row, col]:
            continue
        queue = deque([(int(row), int(col))])
        seen[row, col] = True
        pixels = 0
        min_r = max_r = int(row)
        min_c = max_c = int(col)
        while queue:
            current_r, current_c = queue.popleft()
            pixels += 1
            min_r = min(min_r, current_r)
            max_r = max(max_r, current_r)
            min_c = min(min_c, current_c)
            max_c = max(max_c, current_c)
            for next_r, next_c in (
                (current_r - 1, current_c),
                (current_r + 1, current_c),
                (current_r, current_c - 1),
                (current_r, current_c + 1),
            ):
                if (
                    0 <= next_r < height
                    and 0 <= next_c < width
                    and mask[next_r, next_c]
                    and not seen[next_r, next_c]
                ):
                    seen[next_r, next_c] = True
                    queue.append((next_r, next_c))
        bbox = (min_r, min_c, max_r, max_c)
        shape = mask[min_r : max_r + 1, min_c : max_c + 1].tobytes()
        found.append((pixels, bbox, shape))
    return found


def _background_color(grid: np.ndarray) -> int:
    pixels = _interior(grid)
    counts = Counter(int(value) for value in pixels.ravel())
    return min(counts, key=lambda color: (-counts[color], color))


def _object_summary(
    grid: np.ndarray,
    background: int,
    *,
    max_components: int,
) -> tuple[list[dict[str, Any]], tuple[int, int, int, int] | None]:
    colors = sorted(int(value) for value in np.unique(grid) if int(value) != background)
    objects = []
    for color in colors:
        components = _components_for_color(grid, color)
        if not components:
            continue
        largest = max(components, key=lambda item: item[0])
        color_char = (
            COLOR_CHARS[color]
            if 0 <= color < len(COLOR_CHARS)
            else f"#{color}"
        )
        objects.append(
            {
                "color": color_char,
                "count": len(components),
                "largest_pixels": largest[0],
                "largest_bbox": list(largest[1]),
            }
        )
    objects.sort(
        key=lambda item: (
            -int(item["count"]),
            -int(item["largest_pixels"]),
            str(item["color"]),
        )
    )
    largest_objects = sorted(
        objects,
        key=lambda item: (
            -int(item["largest_pixels"]),
            -int(item["count"]),
            str(item["color"]),
        ),
    )[:3]
    foreground = grid != background
    return {
        "by_count": objects[:max_components],
        "largest": largest_objects,
    }, _bbox(foreground)


def _component_moves(
    previous: np.ndarray,
    current: np.ndarray,
    background: int,
) -> list[dict[str, Any]]:
    colors = sorted(
        {
            int(value)
            for value in np.unique(previous)
            if int(value) != background
        }
        | {
            int(value)
            for value in np.unique(current)
            if int(value) != background
        }
    )
    matches = []
    for color in colors:
        old_by_shape: dict[
            bytes,
            list[tuple[int, tuple[int, int, int, int]]],
        ] = {}
        new_by_shape: dict[
            bytes,
            list[tuple[int, tuple[int, int, int, int]]],
        ] = {}
        for pixels, bbox, shape in _components_for_color(previous, color):
            old_by_shape.setdefault(shape, []).append((pixels, bbox))
        for pixels, bbox, shape in _components_for_color(current, color):
            new_by_shape.setdefault(shape, []).append((pixels, bbox))
        for shape in old_by_shape.keys() & new_by_shape.keys():
            old_items = list(old_by_shape[shape])
            new_items = list(new_by_shape[shape])
            while old_items and new_items:
                best = min(
                    (
                        (
                            abs(old_bbox[0] - new_bbox[0])
                            + abs(old_bbox[1] - new_bbox[1]),
                            old_index,
                            new_index,
                        )
                        for old_index, (_, old_bbox) in enumerate(old_items)
                        for new_index, (_, new_bbox) in enumerate(new_items)
                    ),
                    default=None,
                )
                if best is None:
                    break
                distance, old_index, new_index = best
                pixels, old_bbox = old_items.pop(old_index)
                _, new_bbox = new_items.pop(new_index)
                delta = (
                    new_bbox[0] - old_bbox[0],
                    new_bbox[1] - old_bbox[1],
                )
                if delta == (0, 0):
                    continue
                color_char = (
                    COLOR_CHARS[color]
                    if 0 <= color < len(COLOR_CHARS)
                    else f"#{color}"
                )
                matches.append(
                    {
                        "color": color_char,
                        "pixels": pixels,
                        "delta_rc": list(delta),
                        "from_bbox": list(old_bbox),
                        "to_bbox": list(new_bbox),
                        "match_distance": int(distance),
                    }
                )
    matches.sort(
        key=lambda item: (
            -int(item["pixels"]),
            int(item["match_distance"]),
            str(item["color"]),
        )
    )
    return matches[:3]


def _transition_evidence(
    previous: np.ndarray,
    current: np.ndarray,
) -> dict[str, Any]:
    """Classify one visible transition and extract its dominant motion."""

    if previous.shape != current.shape:
        return {
            "changed_cells": None,
            "changed_bbox": None,
            "effect": "shape_change",
            "border_only": False,
            "component_moves": [],
            "dominant_delta_rc": None,
        }
    changed_mask = previous != current
    changed_count = int(changed_mask.sum())
    changed_bbox = _bbox(changed_mask)
    border_mask = np.zeros_like(changed_mask, dtype=bool)
    border_mask[0, :] = True
    border_mask[-1, :] = True
    border_mask[:, 0] = True
    border_mask[:, -1] = True
    border_only = bool(
        changed_count and not (changed_mask & ~border_mask).any()
    )
    if changed_count == 0:
        effect = "noop"
    elif border_only:
        effect = "border_only"
    elif changed_count > changed_mask.size // 4:
        effect = "global_change"
    else:
        effect = "local_change"
    background = _background_color(current)
    component_moves = _component_moves(previous, current, background)
    deltas = Counter(
        tuple(item["delta_rc"])
        for item in component_moves
    )
    dominant_delta = None
    if deltas:
        ranked = deltas.most_common(2)
        if len(ranked) == 1 or ranked[0][1] > ranked[1][1]:
            dominant_delta = list(ranked[0][0])
    return {
        "changed_cells": changed_count,
        "changed_bbox": list(changed_bbox) if changed_bbox else None,
        "effect": effect,
        "border_only": border_only,
        "component_moves": component_moves,
        "dominant_delta_rc": dominant_delta,
    }


def _cycle_period(hashes: Sequence[str]) -> int:
    for period in (1, 2, 3, 4):
        if len(hashes) > period and hashes[-1] == hashes[-1 - period]:
            return period
    return 0


def _interior_state_hash(grid: np.ndarray) -> str:
    interior = _interior(grid)
    return (
        f"{interior.shape}:"
        f"{hashlib.blake2b(interior.tobytes(), digest_size=8).hexdigest()}"
    )


def detect_interior_cycle_period(
    current: Any,
    recent: Iterable[Any] | None = None,
    *,
    config: EvidenceConfig | None = None,
) -> int:
    """Return the current interior cycle period using only recent frames."""

    config = config or EvidenceConfig()
    current_grid = _grid(current)
    recent_grids = [
        _grid(item)
        for item in list(recent or [])[-config.history_window :]
    ]
    if not recent_grids or not np.array_equal(recent_grids[-1], current_grid):
        recent_grids.append(current_grid)
    return _cycle_period([_interior_state_hash(grid) for grid in recent_grids])


def _normalize_action_display(value: Any) -> str:
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    match = re.fullmatch(
        r"(?:MOUSE|CLICK)\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
        r"(?:COL\s*=\s*)?(-?\d+)\s*\)",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"MOUSE({int(match.group(1))},{int(match.group(2))})"
    return text.upper()


def _mouse_coordinate(value: Any) -> tuple[int, int] | None:
    match = re.fullmatch(
        r"(?:MOUSE|CLICK)\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
        r"(?:COL\s*=\s*)?(-?\d+)\s*\)",
        " ".join(str(value or "").split()),
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _component_center(
    bbox: tuple[int, int, int, int],
    shape: bytes,
) -> tuple[int, int]:
    row0, col0, row1, col1 = bbox
    mask = np.frombuffer(shape, dtype=bool).reshape(
        row1 - row0 + 1,
        col1 - col0 + 1,
    )
    rows, cols = np.nonzero(mask)
    target_row = (row0 + row1) // 2
    target_col = (col0 + col1) // 2
    distances = np.abs(rows + row0 - target_row) + np.abs(
        cols + col0 - target_col
    )
    best = int(np.argmin(distances))
    return int(rows[best] + row0), int(cols[best] + col0)


def _border_hud_component(
    bbox: tuple[int, int, int, int],
    grid_shape: tuple[int, int],
) -> bool:
    row0, col0, row1, col1 = bbox
    height, width = grid_shape
    touches_border = (
        row0 == 0
        or col0 == 0
        or row1 == height - 1
        or col1 == width - 1
    )
    if not touches_border:
        return False
    row_span = row1 - row0 + 1
    col_span = col1 - col0 + 1
    return bool(
        row_span >= max(4, height // 4)
        or col_span >= max(4, width // 4)
    )


def _click_targets(grid: np.ndarray) -> list[dict[str, Any]]:
    """Return foreground component click centers excluding border HUD bars."""

    background = _background_color(grid)
    targets = []
    for color in sorted(
        int(value)
        for value in np.unique(grid)
        if int(value) != background
    ):
        for pixels, bbox, shape in _components_for_color(grid, color):
            if _border_hud_component(bbox, grid.shape):
                continue
            targets.append(
                {
                    "color": color,
                    "pixels": int(pixels),
                    "bbox": tuple(int(value) for value in bbox),
                    "shape_hash": hashlib.blake2b(
                        shape,
                        digest_size=8,
                    ).hexdigest(),
                    "center": _component_center(bbox, shape),
                }
            )
    return targets


def _changed_click_targets(
    previous: np.ndarray,
    current: np.ndarray,
    targets: Sequence[dict[str, Any]],
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Rank components by distance from the latest gameplay change."""

    changed = previous != current
    changed_pixels = np.argwhere(changed)
    if not len(changed_pixels) or not targets:
        return []
    ranked = []
    for target in targets:
        row, col = target["center"]
        distance = int(
            np.min(
                np.abs(changed_pixels[:, 0] - row)
                + np.abs(changed_pixels[:, 1] - col)
            )
        )
        ranked.append(
            {
                **target,
                "changed_distance": distance,
            }
        )
    ranked.sort(
        key=lambda item: (
            int(item["changed_distance"]),
            -int(item["pixels"]),
            item["bbox"],
        )
    )
    return ranked[: max(0, int(limit))]


def _component_at_grid_point(
    grid: np.ndarray,
    row: int,
    col: int,
    background: int,
) -> dict[str, Any] | None:
    height, width = grid.shape
    if not (0 <= row < height and 0 <= col < width):
        return None
    color = int(grid[row, col])
    if color == int(background):
        return None
    visited = np.zeros_like(grid, dtype=bool)
    queue = deque([(row, col)])
    visited[row, col] = True
    pixels = 0
    row0 = row1 = row
    col0 = col1 = col
    while queue:
        current_row, current_col = queue.popleft()
        pixels += 1
        row0 = min(row0, current_row)
        row1 = max(row1, current_row)
        col0 = min(col0, current_col)
        col1 = max(col1, current_col)
        for next_row, next_col in (
            (current_row - 1, current_col),
            (current_row + 1, current_col),
            (current_row, current_col - 1),
            (current_row, current_col + 1),
        ):
            if (
                0 <= next_row < height
                and 0 <= next_col < width
                and not visited[next_row, next_col]
                and int(grid[next_row, next_col]) == color
            ):
                visited[next_row, next_col] = True
                queue.append((next_row, next_col))
    bbox = (row0, col0, row1, col1)
    if _border_hud_component(bbox, grid.shape):
        return None
    shape = visited[
        row0 : row1 + 1,
        col0 : col1 + 1,
    ].tobytes()
    return {
        "color": color,
        "pixels": pixels,
        "bbox": bbox,
        "shape_hash": hashlib.blake2b(
            shape,
            digest_size=8,
        ).hexdigest(),
        "center": _component_center(bbox, shape),
    }


def _same_click_component_shape(
    first: dict[str, Any] | None,
    second: dict[str, Any] | None,
) -> bool:
    return bool(
        first
        and second
        and first["color"] == second["color"]
        and first["shape_hash"] == second["shape_hash"]
    )


def summarize_action_effects(
    frames: Sequence[Any],
    actions: Sequence[Any],
    *,
    valid_actions: Sequence[str] | None = None,
    max_observations: int = 32,
    max_controls: int = 6,
    max_mouse: int = 3,
    click_repeat_radius: int | None = None,
) -> dict[str, Any]:
    """Compile recent action/transition history into a compact effect table.

    Each ``actions[i]`` corresponds to the transition from ``frames[i - 1]``
    to ``frames[i]``. Only the most recent ``max_observations`` transitions
    are inspected, so the operator remains bounded on long levels.
    """

    normalized_frames = [_grid(frame) for frame in frames]
    normalized_actions = [
        _normalize_action_display(action)
        for action in actions
    ]
    if len(normalized_frames) != len(normalized_actions):
        raise ValueError("frames and actions must be aligned")
    start = max(1, len(normalized_frames) - max(1, int(max_observations)))
    controls: dict[str, list[dict[str, Any]]] = {}
    mouse: dict[str, list[dict[str, Any]]] = {}
    mouse_events = []
    observed = 0
    for index in range(start, len(normalized_frames)):
        action = normalized_actions[index]
        if not action:
            continue
        previous = normalized_frames[index - 1]
        current = normalized_frames[index]
        if previous.shape != current.shape:
            continue
        transition = _transition_evidence(previous, current)
        observed += 1
        if action.startswith("MOUSE("):
            coordinate = _mouse_coordinate(action)
            target = (
                _component_at_grid_point(
                    current,
                    coordinate[0],
                    coordinate[1],
                    _background_color(current),
                )
                if coordinate is not None
                else None
            )
            transition["click_target"] = target
            mouse_events.append(
                {
                    "action": action,
                    "coordinate": coordinate,
                    "target": target,
                    "effect": transition["effect"],
                }
            )
        target = mouse if action.startswith("MOUSE(") else controls
        target.setdefault(action, []).append(transition)

    control_rows = []
    for action, rows in controls.items():
        effect_counts = Counter(str(row["effect"]) for row in rows)
        delta_counts = Counter(
            tuple(row["dominant_delta_rc"])
            for row in rows
            if row.get("dominant_delta_rc")
        )
        dominant_delta = None
        if delta_counts:
            ranked = delta_counts.most_common(2)
            if len(ranked) == 1 or ranked[0][1] > ranked[1][1]:
                dominant_delta = list(ranked[0][0])
        dominant_effect = sorted(
            effect_counts.items(),
            key=lambda item: (-item[1], item[0]),
        )[0][0]
        control_rows.append(
            {
                "action": action,
                "observations": len(rows),
                "effect": dominant_effect,
                "effect_counts": dict(effect_counts),
                "mixed": len(effect_counts) > 1,
                "dominant_delta_rc": dominant_delta,
            }
        )
    control_rows.sort(
        key=lambda row: (-int(row["observations"]), str(row["action"]))
    )
    control_rows = control_rows[:max(1, int(max_controls))]

    mouse_rows = []
    mouse_limit = max(0, int(max_mouse))
    if mouse_limit:
        for action, rows in reversed(list(mouse.items())):
            latest = rows[-1]
            effect_counts = Counter(str(row["effect"]) for row in rows)
            effective_count = sum(
                effect_counts[name]
                for name in ("local_change", "global_change", "shape_change")
            )
            mouse_rows.append(
                {
                    "action": action,
                    "observations": len(rows),
                    "effect": latest["effect"],
                    "effect_counts": dict(effect_counts),
                    "effective_count": effective_count,
                    "noop_count": effect_counts["noop"],
                    "changed_cells": latest["changed_cells"],
                    "changed_bbox": latest["changed_bbox"],
                    "component": latest.get("click_target"),
                }
            )
            if len(mouse_rows) >= mouse_limit:
                break


    normalized_valid = []
    for action in valid_actions or ():
        normalized = _normalize_action_display(action)
        if normalized and normalized not in normalized_valid:
            normalized_valid.append(normalized)
    mouse_control = "MOUSE" in normalized_valid
    current_grid = normalized_frames[-1]
    current_click_targets = (
        _click_targets(current_grid) if mouse_control else []
    )
    click_continuation = None
    click_successor = None
    if (
        len(mouse_events) >= 2
        and _same_click_component_shape(
            mouse_events[-2]["target"],
            mouse_events[-1]["target"],
        )
    ):
        first = mouse_events[-2]["target"]
        last = mouse_events[-1]["target"]
        first_center = first["center"]
        last_center = last["center"]
        distance = abs(first_center[0] - last_center[0]) + abs(
            first_center[1] - last_center[1]
        )
        repeat_radius = (
            min(16, max(4, min(current_grid.shape) // 4))
            if click_repeat_radius is None
            else max(0, int(click_repeat_radius))
        )
        if distance <= repeat_radius:
            repeat_run_length = 2
            for newer_index in range(len(mouse_events) - 2, 0, -1):
                newer = mouse_events[newer_index]["target"]
                older = mouse_events[newer_index - 1]["target"]
                if not _same_click_component_shape(older, newer):
                    break
                newer_center = newer["center"]
                older_center = older["center"]
                if (
                    abs(newer_center[0] - older_center[0])
                    + abs(newer_center[1] - older_center[1])
                    > repeat_radius
                ):
                    break
                repeat_run_length += 1
            matches = [
                target
                for target in current_click_targets
                if target["color"] == last["color"]
                and target["shape_hash"] == last["shape_hash"]
            ]
            if matches:
                nearest = min(
                    matches,
                    key=lambda target: (
                        abs(target["center"][0] - last_center[0])
                        + abs(target["center"][1] - last_center[1]),
                        target["bbox"],
                    ),
                )
                click_continuation = {
                    "action": (
                        f"MOUSE(row={nearest['center'][0]},"
                        f"col={nearest['center'][1]})"
                    ),
                    "reason": "repeat click target",
                    "target_center_rc": list(nearest["center"]),
                    "source_click": mouse_events[-1]["action"],
                    "source_component_distance": distance,
                    "repeat_run_length": repeat_run_length,
                }
    if mouse_events and mouse_events[-1]["target"] is not None:
        previous_target = mouse_events[-1]["target"]
        matches = [
            target
            for target in current_click_targets
            if target["color"] == previous_target["color"]
            and target["shape_hash"] == previous_target["shape_hash"]
        ]
        if len(matches) == 1:
            successor = matches[0]
            click_successor = {
                "action": (
                    f"MOUSE(row={successor['center'][0]},"
                    f"col={successor['center'][1]})"
                ),
                "reason": "unique same-shape successor",
                "target_center_rc": list(successor["center"]),
                "source_click": mouse_events[-1]["action"],
            }
    recent_click_centers = [
        event["coordinate"]
        for event in mouse_events[-8:]
        if event["coordinate"] is not None
    ]
    last_click_target = None
    if mouse_events and mouse_events[-1]["coordinate"] is not None:
        coordinate = mouse_events[-1]["coordinate"]
        component = _component_at_grid_point(
            current_grid,
            coordinate[0],
            coordinate[1],
            _background_color(current_grid),
        )
        if component is not None:
            last_click_target = {
                "action": (
                    f"MOUSE(row={component['center'][0]},"
                    f"col={component['center'][1]})"
                ),
                "reason": "persist last click coordinate",
                "target_center_rc": list(component["center"]),
                "component": component,
            }
    changed_click_targets = _changed_click_targets(
        normalized_frames[-2],
        current_grid,
        current_click_targets,
        limit=3,
    )
    largest_per_color = []
    seen_click_colors = set()
    for target in sorted(
        current_click_targets,
        key=lambda item: (
            -int(item["pixels"]),
            int(item["color"]),
            item["bbox"],
        ),
    ):
        if target["color"] in seen_click_colors:
            continue
        seen_click_colors.add(target["color"])
        center = target["center"]
        if all(
            abs(center[0] - row) + abs(center[1] - col) > 2
            for row, col in recent_click_centers
        ):
            largest_per_color.append(target)
    coordinate_probes = []
    coordinate_probe_reasons = {}
    if click_continuation:
        center = click_continuation["target_center_rc"]
        coordinate_probes.append([center[0], center[1]])
        coordinate_probe_reasons[f"{center[0]},{center[1]}"] = (
            click_continuation["reason"]
        )
    if click_successor:
        center = click_successor["target_center_rc"]
        if center not in coordinate_probes:
            coordinate_probes.append(center)
            coordinate_probe_reasons[f"{center[0]},{center[1]}"] = (
                click_successor["reason"]
            )
    if last_click_target:
        center = last_click_target["target_center_rc"]
        if center not in coordinate_probes:
            coordinate_probes.append(center)
            coordinate_probe_reasons[f"{center[0]},{center[1]}"] = (
                last_click_target["reason"]
            )
    for target in changed_click_targets:
        center = list(target["center"])
        if center in coordinate_probes:
            continue
        coordinate_probes.append(center)
        coordinate_probe_reasons[f"{center[0]},{center[1]}"] = (
            "nearest gameplay change"
        )
        if len(coordinate_probes) >= 5:
            break
    for target in largest_per_color:
        center = list(target["center"])
        if center in coordinate_probes:
            continue
        coordinate_probes.append(center)
        if len(coordinate_probes) >= 3:
            break
    observed_controls = set(controls)
    opposite_action = {
        "UP": "DOWN",
        "DOWN": "UP",
        "LEFT": "RIGHT",
        "RIGHT": "LEFT",
    }
    inferred_controls = []
    for item in control_rows:
        source = str(item["action"])
        target = opposite_action.get(source)
        delta = item.get("dominant_delta_rc")
        if (
            not target
            or target not in normalized_valid
            or target in observed_controls
            or not delta
            or item.get("mixed")
            or item.get("effect") not in {"local_change", "global_change"}
        ):
            continue
        inferred_controls.append(
            {
                "action": target,
                "source_action": source,
                "expected_delta_rc": [-int(delta[0]), -int(delta[1])],
                "reason": "inverse",
            }
        )
    inferred_actions = {
        item["action"] for item in inferred_controls
    }
    unobserved_controls = [
        action
        for action in normalized_valid
        if action not in {"MOUSE", "RESET", "ACTION7", "UNDO"}
        and action not in observed_controls
        and action not in inferred_actions
    ][:5]
    mixed_controls = [
        item["action"]
        for item in control_rows
        if item.get("mixed")
    ]
    stable_changes = [
        item["action"]
        for item in control_rows
        if not item.get("mixed")
        and item.get("effect") in {"local_change", "global_change"}
    ]
    probe_controls = []
    for action, reason in (
        *((action, "mixed") for action in mixed_controls),
        *((action, "changes") for action in stable_changes),
        *(
            (
                item["action"],
                f"inferred d={item['expected_delta_rc']}",
            )
            for item in inferred_controls
        ),
        *((action, "untried") for action in unobserved_controls),
    ):
        if action not in {item[0] for item in probe_controls}:
            probe_controls.append((action, reason))
        if len(probe_controls) >= 3:
            break
    return {
        "observed_transitions": observed,
        "controls": control_rows,
        "mouse": mouse_rows,
        "click_continuation": click_continuation,
        "click_successor": click_successor,
        "last_click_target": last_click_target,
        "changed_click_targets": changed_click_targets,
        "coordinate_probes_rc": coordinate_probes,
        "coordinate_probe_reasons": coordinate_probe_reasons,
        "inferred_controls": inferred_controls,
        "unobserved_controls": unobserved_controls,
        "mouse_available": mouse_control,
        "valid_actions": normalized_valid,
        "valid_actions_known": bool(normalized_valid),
        "probe_controls": [
            {"action": action, "reason": reason}
            for action, reason in probe_controls
        ],
    }


def render_action_effect_evidence(
    evidence: dict[str, Any],
    *,
    max_chars: int = 520,
    include_probe_rank: bool = True,
) -> str:
    """Render a compact action-effect table for a checkpoint prompt."""

    observed = int(evidence.get("observed_transitions") or 0)
    controls = evidence.get("controls") or []
    mouse = evidence.get("mouse") or []
    inferred = evidence.get("inferred_controls") or []
    unobserved = evidence.get("unobserved_controls") or []
    if not observed and not unobserved and not inferred:
        return ""
    lines = [
        f"Action-effect operator ({observed} moves):"
    ]
    effect_labels = {
        "local_change": "local",
        "global_change": "global",
        "border_only": "border",
        "shape_change": "shape",
        "noop": "noop",
    }
    if controls:
        rendered = []
        for item in controls:
            if item.get("mixed"):
                counts = item.get("effect_counts") or {}
                effect = "mixed(" + ", ".join(
                    f"{effect_labels.get(name, name)}={count}"
                    for name, count in sorted(
                        counts.items(),
                        key=lambda pair: (-pair[1], pair[0]),
                    )
                ) + ")"
            else:
                effect = effect_labels.get(
                    str(item["effect"]),
                    str(item["effect"]),
                )
            delta = item.get("dominant_delta_rc")
            if delta and item["action"] in {
                "UP",
                "DOWN",
                "LEFT",
                "RIGHT",
            }:
                effect += f" d={delta}"
            rendered.append(
                f"`{item['action']}`x{item['observations']} {effect}"
            )
        lines.append("- Controls: " + "; ".join(rendered) + ".")
    if mouse:
        lines.append(
            "- Clicks: "
            + "; ".join(
                f"`{item['action']}` "
                f"{effect_labels.get(str(item['effect']), item['effect'])}"
                for item in mouse[:3]
            )
            + "."
        )
    if inferred:
        lines.append(
            "- Inferred inverse controls (hypotheses): "
            + "; ".join(
                f"`{item['action']}` d={item['expected_delta_rc']} "
                f"from `{item['source_action']}`"
                for item in inferred
            )
            + "."
        )
    if unobserved:
        lines.append(
            "- Unobserved controls: "
            + ", ".join(unobserved)
            + "."
        )
    elif evidence.get("valid_actions_known"):
        lines.append(
            "- Unobserved controls: none."
        )
    probes = evidence.get("probe_controls") or []
    if probes and include_probe_rank:
        lines.append(
            "- Probe rank: "
            + ", ".join(
                f"`{item['action']}`({item['reason']})"
                for item in probes
            )
            + "."
        )
    return "\n".join(lines)[: max(0, int(max_chars))]


def arbitrate_probe_modalities(
    board_evidence: dict[str, Any],
    action_effects: dict[str, Any],
    *,
    max_controls: int = 2,
    max_clicks: int = 1,
    last_click_priority: bool = True,
    expose_click_with_controls: bool = True,
) -> dict[str, Any]:
    """Expose a small, evidence-weighted probe set at a checkpoint."""

    probe_candidates = board_evidence.setdefault("probe_candidates", {})
    ranked_controls = [
        str(item["action"])
        for item in action_effects.get("probe_controls") or []
    ]
    ranked_reasons = {
        str(item["action"]): str(item.get("reason") or "control")
        for item in action_effects.get("probe_controls") or []
    }
    last_action = _normalize_action_display(
        board_evidence.get("last_action")
    )
    last_control = next(
        (
            item
            for item in action_effects.get("controls") or []
            if _normalize_action_display(item.get("action")) == last_action
        ),
        None,
    )
    risky_state = bool(
        board_evidence.get("border_only")
        or int(board_evidence.get("cycle_period") or 0)
        or board_evidence.get("effect") in {"noop", "border_only"}
    )
    if (
        last_control
        and not risky_state
        and not last_control.get("mixed")
        and last_control.get("effect")
        in {"local_change", "global_change"}
    ):
        ranked_controls = [
            last_action,
            *(
                action
                for action in ranked_controls
                if action != last_action
            ),
        ]
        ranked_reasons[last_action] = "continue stable effect"
        action_effects["probe_controls"] = [
            {
                "action": action,
                "reason": ranked_reasons.get(action, "control"),
            }
            for action in ranked_controls
        ]
    observed_controls = bool(action_effects.get("controls"))
    existing_controls = [
        str(item)
        for item in probe_candidates.get("action_probes") or []
    ]
    operator_coordinates = [
        [int(item[0]), int(item[1])]
        for item in action_effects.get("coordinate_probes_rc") or []
    ]
    coordinate_probe_reasons = dict(
        action_effects.get("coordinate_probe_reasons") or {}
    )
    coordinates = [
        [int(item[0]), int(item[1])]
        for item in probe_candidates.get("coordinate_probes_rc") or []
    ]
    if operator_coordinates:
        continuation = action_effects.get("click_continuation") or {}
        continuation_center = continuation.get("target_center_rc")
        if risky_state and continuation_center:
            operator_coordinates = [
                item
                for item in operator_coordinates
                if item != list(continuation_center)
            ]
            coordinate_probe_reasons.pop(
                f"{continuation_center[0]},{continuation_center[1]}",
                None,
            )
        coordinates = operator_coordinates
    first_click_reason = (
        coordinate_probe_reasons.get(
            f"{operator_coordinates[0][0]},{operator_coordinates[0][1]}",
            "",
        )
        if operator_coordinates
        else ""
    )
    if (
        last_action.startswith("MOUSE(")
        and last_click_priority
        and not risky_state
        and operator_coordinates
        and first_click_reason
        in {
            "repeat click target",
            "unique same-shape successor",
        }
        and "INTERACT" not in (
            action_effects.get("valid_actions") or []
        )
    ):
        center = operator_coordinates[0]
        reason = coordinate_probe_reasons.get(
            f"{center[0]},{center[1]}",
            "follow last click",
        )
        probe_candidates["probe_reasons"] = {}
        probe_candidates["coordinate_probe_reasons"] = {
            f"{center[0]},{center[1]}": reason,
        }
        probe_candidates["action_probes"] = []
        probe_candidates["coordinate_probes_rc"] = [
            center
        ][: max(0, int(max_clicks))]
        probe_candidates["primary_modality"] = (
            "click" if max_clicks > 0 else "none"
        )
        return board_evidence
    controls = ranked_controls or existing_controls
    if controls:
        if ranked_controls:
            action_effects["probe_controls"] = (
                action_effects.get("probe_controls") or []
            )[: max(0, int(max_controls))]
            probe_candidates["probe_reasons"] = {
                str(item["action"]): str(item.get("reason") or "control")
                for item in action_effects.get("probe_controls") or []
            }
        else:
            probe_candidates["probe_reasons"] = {}
        probe_candidates["coordinate_probe_reasons"] = {}
        probe_candidates["action_probes"] = controls[
            : max(0, int(max_controls))
        ]
        probe_candidates["coordinate_probes_rc"] = []
        valid_actions = [
            _normalize_action_display(item)
            for item in action_effects.get("valid_actions") or []
        ]
        include_click = bool(
            operator_coordinates
            and max_clicks > 0
            and expose_click_with_controls
            and not risky_state
            and "INTERACT" not in valid_actions
        )
        if include_click:
            selected_clicks = operator_coordinates[
                : max(0, int(max_clicks))
            ]
            probe_candidates["coordinate_probe_reasons"] = {
                f"{click[0]},{click[1]}": coordinate_probe_reasons.get(
                    f"{click[0]},{click[1]}",
                    "mixed-modality click branch",
                )
                for click in selected_clicks
            }
            probe_candidates["coordinate_probes_rc"] = selected_clicks
            probe_candidates["primary_modality"] = "controls+click"
        else:
            probe_candidates["primary_modality"] = "controls"
    elif observed_controls:
        probe_candidates["probe_reasons"] = {}
        probe_candidates["coordinate_probe_reasons"] = {}
        probe_candidates["action_probes"] = []
        probe_candidates["coordinate_probes_rc"] = []
        probe_candidates["primary_modality"] = "none"
    else:
        probe_candidates["probe_reasons"] = {}
        probe_candidates["coordinate_probe_reasons"] = (
            coordinate_probe_reasons
        )
        probe_candidates["action_probes"] = []
        probe_candidates["coordinate_probes_rc"] = coordinates[
            : max(0, int(max_clicks))
        ]
        probe_candidates["primary_modality"] = (
            "click" if coordinates else "none"
        )
    return board_evidence


def _probe_candidates(
    evidence: dict[str, Any],
    valid_actions: Sequence[str] | None,
    last_action: str,
    recent_actions: Sequence[str],
) -> dict[str, Any]:
    normalized = []
    for action in valid_actions or ():
        name = " ".join(str(action).split()).upper()
        if name and name not in normalized:
            normalized.append(name)
    coordinate_probes = []
    if "MOUSE" in normalized:
        centers = [
            [
                (item["largest_bbox"][0] + item["largest_bbox"][2]) // 2,
                (item["largest_bbox"][1] + item["largest_bbox"][3]) // 2,
            ]
            for item in (evidence.get("largest_objects") or [])
        ]
        recent_clicks = []
        for action in recent_actions:
            match = re.fullmatch(
                r"(?:MOUSE|CLICK)\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
                r"(?:COL\s*=\s*)?(-?\d+)\s*\)",
                " ".join(str(action).split()).upper(),
            )
            if match:
                recent_clicks.append(
                    (int(match.group(1)), int(match.group(2)))
                )
        coordinate_probes = [
            center
            for center in centers
            if all(
                abs(center[0] - row) + abs(center[1] - col) > 2
                for row, col in recent_clicks
            )
        ][:3]
    blocked = {"MOUSE", "RESET", "ACTION7", "UNDO"}
    allowed_actions = [
        action
        for action in normalized
        if action not in blocked
    ]
    seen_actions = [" ".join(str(item).split()).upper() for item in recent_actions]
    if last_action:
        seen_actions.append(" ".join(str(last_action).split()).upper())
    unseen = [action for action in allowed_actions if action not in seen_actions]
    seen_recent = [
        action
        for action in reversed(allowed_actions)
        if action in seen_actions and action != last_action.upper()
    ]
    action_probes = (unseen + seen_recent)[:4]
    primary_modality = (
        "controls"
        if action_probes
        else "click"
        if coordinate_probes
        else "none"
    )
    if action_probes and coordinate_probes:
        coordinate_probes = []
    return {
        "coordinate_probes_rc": coordinate_probes,
        "action_probes": action_probes,
        "recent_action_count": len(recent_actions),
        "primary_modality": primary_modality,
    }


def summarize_board_evidence(
    current: Any,
    previous: Any | None = None,
    recent: Iterable[Any] | None = None,
    *,
    config: EvidenceConfig | None = None,
    valid_actions: Sequence[str] | None = None,
    last_action: str = "",
    recent_actions: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Return a compact, model-readable description of visible grid evidence."""

    config = config or EvidenceConfig()
    current_grid = _grid(current)
    previous_grid = _grid(previous) if previous is not None else None
    recent_grids = [
        _grid(item)
        for item in list(recent or [])[-config.history_window :]
    ]
    if previous_grid is None and recent_grids:
        if len(recent_grids) >= 2:
            previous_grid = recent_grids[-2]
    background = _background_color(current_grid)
    object_summary, active_bbox = _object_summary(
        current_grid,
        background,
        max_components=config.max_components,
    )

    changed = None
    effect = "unknown"
    changed_bbox = None
    border_only = None
    component_moves = []
    dominant_delta_rc = None
    if previous_grid is not None and previous_grid.shape == current_grid.shape:
        transition = _transition_evidence(previous_grid, current_grid)
        changed = transition["changed_cells"]
        changed_bbox = transition["changed_bbox"]
        effect = transition["effect"]
        border_only = transition["border_only"]
        component_moves = transition["component_moves"]
        dominant_delta_rc = transition["dominant_delta_rc"]

    state_grids = list(recent_grids)
    if not state_grids or not np.array_equal(state_grids[-1], current_grid):
        state_grids.append(current_grid)
    period = _cycle_period(
        [_interior_state_hash(grid) for grid in state_grids]
    )
    background_char = (
        COLOR_CHARS[background]
        if 0 <= background < len(COLOR_CHARS)
        else f"#{background}"
    )
    evidence = {
        "shape": list(current_grid.shape),
        "background": background_char,
        "objects": object_summary["by_count"],
        "largest_objects": object_summary["largest"],
        "active_bbox": list(active_bbox) if active_bbox else None,
        "changed_cells": changed,
        "changed_bbox": list(changed_bbox) if changed_bbox else None,
        "effect": effect,
        "border_only": border_only,
        "component_moves": component_moves,
        "dominant_delta_rc": dominant_delta_rc,
        "cycle_period": period,
        "history_compared": len(state_grids),
        "last_action": _normalize_action_display(last_action),
    }
    evidence["probe_candidates"] = _probe_candidates(
        evidence,
        valid_actions,
        last_action,
        list(recent_actions or []),
    )
    return evidence


def render_board_evidence(
    evidence: dict[str, Any],
    *,
    config: EvidenceConfig | None = None,
) -> str:
    """Render bounded natural-language evidence for a model prompt."""

    config = config or EvidenceConfig()
    height, width = evidence["shape"]
    lines = [
        "Code-derived visible evidence at this checkpoint:",
        f"- Grid {height}x{width}; background `{evidence['background']}`.",
    ]
    objects = evidence.get("objects") or []
    if objects:
        rendered = ", ".join(
            f"`{item['color']}` x{item['count']} "
            f"(largest={item['largest_pixels']} px)"
            for item in objects
        )
        lines.append("- Foreground components: " + rendered + ".")
    else:
        lines.append("- Foreground components: none detected.")
    largest = evidence.get("largest_objects") or []
    if largest:
        lines.append(
            "- Largest components: "
            + ", ".join(
                f"`{item['color']}` {item['largest_pixels']}px "
                f"at `{item['largest_bbox']}` centered "
                f"`({(item['largest_bbox'][0] + item['largest_bbox'][2]) // 2},"
                f"{(item['largest_bbox'][1] + item['largest_bbox'][3]) // 2})`"
                for item in largest
            )
            + "."
        )
    if evidence.get("active_bbox"):
        lines.append(
            "- Active foreground bbox: "
            f"`{evidence['active_bbox']}` in `[r0,c0,r1,c1]` form."
        )
    if evidence.get("changed_cells") is not None:
        lines.append(
            f"- Last transition effect: `{evidence['effect']}`; "
            f"changed={evidence['changed_cells']}, "
            f"bbox=`{evidence.get('changed_bbox')}`."
        )
        lines.append(
            "- Border-only change: "
            f"`{str(evidence.get('border_only')).lower()}`. "
            "Treat border-only changes as HUD/timer evidence, not gameplay progress."
        )
    moves = evidence.get("component_moves") or []
    if moves:
        lines.append(
            "- Matched component moves: "
            + ", ".join(
                f"`{item['color']}` Δ(r,c)=`{item['delta_rc']}` "
                f"{item['pixels']}px"
                for item in moves
            )
            + "."
        )
    probes = evidence.get("probe_candidates") or {}
    coordinate_probes = probes.get("coordinate_probes_rc") or []
    coordinate_reasons = probes.get("coordinate_probe_reasons") or {}
    action_probes = probes.get("action_probes") or []
    if coordinate_probes or action_probes:
        reasons = probes.get("probe_reasons") or {}
        if action_probes:
            line = "- Primary probes (not commands): controls " + ", ".join(
                (
                    f"{action}({reasons[action]})"
                    if action in reasons
                    else action
                )
                for action in action_probes
            )
            if coordinate_probes:
                line += "; secondary MOUSE centers " + ", ".join(
                    (
                        f"`({r},{c})`({coordinate_reasons[f'{r},{c}']})"
                        if f"{r},{c}" in coordinate_reasons
                        else f"`({r},{c})`"
                    )
                    for r, c in coordinate_probes
                )
            lines.append(line + ".")
        else:
            lines.append(
                "- Primary probes (not commands): MOUSE centers "
                + ", ".join(
                    (
                        f"`({r},{c})`({coordinate_reasons[f'{r},{c}']})"
                        if f"{r},{c}" in coordinate_reasons
                        else f"`({r},{c})`"
                    )
                    for r, c in coordinate_probes
                )
                + "."
            )
    if evidence.get("cycle_period"):
        lines.append(
            f"- Recent interior state repeated with cycle period "
            f"`{evidence['cycle_period']}`."
        )
    else:
        lines.append("- No period-1..4 interior cycle was detected in the recent window.")
    if evidence.get("border_only") or evidence.get("cycle_period"):
        lines.append(
            "- Border-only or cyclic evidence should trigger an alternate probe: "
            "avoid repeating the last action unless you can name a hidden state "
            "variable that the visible board would not show."
        )
    text = "\n".join(lines)
    return text[: config.max_chars]
