"""Audit the new ARC3 epistemic signals on public pass-0 trajectories."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.audit_arc3_frontier_controller import (
    _action,
    _grid,
    _interior_hash,
    _phase_hash,
)
from src.arc3_episodic_controller import effect_class


DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DIRECTIONS = {
    "UP": (-1, 0),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "RIGHT": (0, 1),
}


def _mask_hash(cells: set[tuple[int, int]]) -> int:
    if not cells:
        return 0
    min_row = min(row for row, _ in cells)
    min_col = min(col for _, col in cells)
    value = 2166136261
    for row, col in sorted(cells):
        value ^= (row - min_row) * 131 + (col - min_col) + 1
        value = (value * 16777619) & 0xFFFFFFFF
    return value


def _components(
    grid: list[list[int]],
    *,
    border: int = 2,
    limit: int = 24,
) -> list[dict[str, Any]]:
    if not grid:
        return []
    height = len(grid)
    width = max((len(row) for row in grid), default=0)
    counts = Counter(value for row in grid for value in row)
    if not counts:
        return []
    background = counts.most_common(1)[0][0]
    seen: set[tuple[int, int]] = set()
    components: list[dict[str, Any]] = []
    for row in range(height):
        for col in range(min(width, len(grid[row]))):
            if (row, col) in seen or int(grid[row][col]) == background:
                continue
            color = int(grid[row][col])
            queue = [(row, col)]
            seen.add((row, col))
            cursor = 0
            cells: set[tuple[int, int]] = set()
            while cursor < len(queue):
                current_row, current_col = queue[cursor]
                cursor += 1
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
                        or next_col >= len(grid[next_row])
                        or (next_row, next_col) in seen
                        or int(grid[next_row][next_col]) != color
                    ):
                        continue
                    seen.add((next_row, next_col))
                    queue.append((next_row, next_col))
            rows = [item[0] for item in cells]
            cols = [item[1] for item in cells]
            min_row, max_row = min(rows), max(rows)
            min_col, max_col = min(cols), max(cols)
            signature = (
                color,
                len(cells),
                max_row - min_row + 1,
                max_col - min_col + 1,
                _mask_hash(cells),
            )
            components.append(
                {
                    "color": color,
                    "cells": frozenset(cells),
                    "area": len(cells),
                    "bbox": [
                        min_col,
                        min_row,
                        max_col + 1,
                        max_row + 1,
                    ],
                    "center": (
                        round(sum(rows) / len(rows)),
                        round(sum(cols) / len(cols)),
                    ),
                    "signature": signature,
                    "border_touch": (
                        min_row < border
                        or min_col < border
                        or max_row >= height - border
                        or max_col >= width - border
                    ),
                }
            )
    components.sort(
        key=lambda item: (
            item["border_touch"],
            -item["area"],
            item["bbox"][1],
            item["bbox"][0],
            item["color"],
        )
    )
    return components[:limit]


def _object_signature(grid: list[list[int]]) -> tuple[Any, ...]:
    return tuple(
        sorted(component["signature"] for component in _components(grid))
    )


def _translations(
    before: list[list[int]],
    after: list[list[int]],
    action: str,
) -> list[dict[str, Any]]:
    direction = DIRECTIONS.get(action)
    if direction is None:
        return []
    expected_row, expected_col = direction
    matches = []
    after_components = _components(after)
    for left in _components(before):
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
                    "delta": [row_delta, col_delta],
                    "area": left["area"],
                }
            )
    return matches


def _records(path: Path) -> list[dict[str, Any]]:
    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    actions = [
        event
        for event in events
        if str(event.get("type") or "").lower() == "action"
        and _action(event)
    ]
    records: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for event in actions:
        after = _grid(event)
        before = _grid(previous) if previous is not None else []
        before_level = int(
            (previous or {}).get("level")
            or event.get("level")
            or 1
        )
        after_level = int(event.get("level") or before_level)
        result = effect_class(
            before,
            after,
            level_before=before_level,
            level_after=after_level,
            result={
                "board_changed": event.get("board_changed"),
                "gameplay_changed": event.get("gameplay_changed"),
                "level_completed": event.get("level_completed"),
            },
        )
        action = _action(event)
        records.append(
            {
                "action_num": int(event.get("action_num") or len(records) + 1),
                "action": action,
                "level_before": before_level,
                "level_after": after_level,
                "before_grid": before,
                "after_grid": after,
                "before_full_hash": _interior_hash(before),
                "before_phase_hash": _phase_hash(before),
                "object_signature": _object_signature(before),
                "effect": str(result["effect"]),
                "gameplay_changed": bool(result["gameplay_changed"]),
                "level_completed": bool(event.get("level_completed")),
                "translations": _translations(before, after, action),
                "phase8": int(event.get("action_num") or len(records) + 1) % 8,
                "previous_effect": (
                    None if previous is None else records[-1]["effect"]
                ),
            }
        )
        previous = event
    return records


def _key_matches(history: dict[str, Any], query: dict[str, Any]) -> dict[str, bool]:
    return {
        "K4_full_phase_action": (
            history["before_full_hash"] == query["before_full_hash"]
            and history["before_phase_hash"] == query["before_phase_hash"]
            and history["phase8"] == query["phase8"]
            and history["action"] == query["action"]
        ),
        "K3_interior_phase_action": (
            history["before_full_hash"] == query["before_full_hash"]
            and history["phase8"] == query["phase8"]
            and history["action"] == query["action"]
        ),
        "K2_interior_action": (
            history["before_full_hash"] == query["before_full_hash"]
            and history["action"] == query["action"]
        ),
        "K1_object_signature_action": (
            history["object_signature"] == query["object_signature"]
            and history["action"] == query["action"]
        ),
        "K0_recent_effect_action": (
            history["previous_effect"] == query["previous_effect"]
            and history["action"] == query["action"]
        ),
        "Kminus1_action": history["action"] == query["action"],
    }


def _majority(values: list[str]) -> str:
    return Counter(values).most_common(1)[0][0]


def _scene_route(items: list[dict[str, Any]]) -> str:
    control = sum(
        item["action"] in {"UP", "DOWN", "LEFT", "RIGHT", "SPACE", "INTERACT"}
        for item in items
    )
    click = sum(item["action"] == "MOUSE" for item in items)
    effects = Counter(item["effect"] for item in items)
    if click > control and click:
        return "component_pointer"
    if control > click and control:
        return "control_object_relative"
    if effects.get("shape_change"):
        return "global_patch_or_row_column"
    if effects.get("hud_only", 0) > effects.get("noop", 0):
        return "hud_suppressed_gameplay"
    if effects.get("noop"):
        return "exact_state_action_backoff"
    return "uniform_explore"


def _empty_family() -> dict[str, Any]:
    return {
        "queries": 0,
        "covered": 0,
        "effect_correct": 0,
        "effective_correct": 0,
        "mean_support": 0.0,
        "_supports": [],
    }


def _finalize_family(value: dict[str, Any]) -> dict[str, Any]:
    supports = value.pop("_supports")
    value["coverage"] = value["covered"] / max(1, value["queries"])
    value["effect_accuracy"] = (
        value["effect_correct"] / max(1, value["covered"])
    )
    value["effective_accuracy"] = (
        value["effective_correct"] / max(1, value["covered"])
    )
    value["mean_support"] = statistics.mean(supports) if supports else 0.0
    return value


def audit_file(path: Path) -> dict[str, Any]:
    records = _records(path)
    families = {
        "K4_full_phase_action": _empty_family(),
        "K3_interior_phase_action": _empty_family(),
        "K2_interior_action": _empty_family(),
        "K1_object_signature_action": _empty_family(),
        "K0_recent_effect_action": _empty_family(),
        "Kminus1_action": _empty_family(),
        "selected_backoff": _empty_family(),
    }
    thresholds = {
        "K4_full_phase_action": 1,
        "K3_interior_phase_action": 1,
        "K2_interior_action": 1,
        "K1_object_signature_action": 2,
        "K0_recent_effect_action": 3,
        "Kminus1_action": 5,
    }
    order = list(thresholds)
    history: list[dict[str, Any]] = []
    role_moves = 0
    directional = 0
    moved_signatures = Counter()
    supervisor_triggers = 0
    future_eventual_completion = 0
    future_completion_30 = 0
    future_effective_10 = 0
    scene_routes = Counter()
    for index, query in enumerate(records):
        same_level_history = [
            item
            for item in history
            if item["level_after"] == query["level_before"]
        ]
        matches: dict[str, list[dict[str, Any]]] = {
            name: [] for name in thresholds
        }
        for item in same_level_history:
            for name, matched in _key_matches(item, query).items():
                if matched:
                    matches[name].append(item)
        selected: tuple[str, list[dict[str, Any]]] | None = None
        for name in order:
            values = matches[name]
            if len(values) < thresholds[name]:
                continue
            family = families[name]
            effects = [item["effect"] for item in values]
            predicted = _majority(effects)
            predicted_effective = predicted not in {"noop", "hud_only", "unknown"}
            family["covered"] += 1
            family["effect_correct"] += int(predicted == query["effect"])
            family["effective_correct"] += int(
                predicted_effective == query["gameplay_changed"]
            )
            family["_supports"].append(len(values))
            if selected is None:
                selected = (name, values)
        families["selected_backoff"]["queries"] += 0
        for family in families.values():
            family["queries"] += 1
        if selected is not None:
            name, values = selected
            effects = [item["effect"] for item in values]
            predicted = _majority(effects)
            predicted_effective = predicted not in {"noop", "hud_only", "unknown"}
            family = families["selected_backoff"]
            family["covered"] += 1
            family["effect_correct"] += int(predicted == query["effect"])
            family["effective_correct"] += int(
                predicted_effective == query["gameplay_changed"]
            )
            family["_supports"].append(len(values))

        if query["action"] in DIRECTIONS:
            directional += 1
            if query["translations"]:
                role_moves += 1
                for moved in query["translations"]:
                    moved_signatures[moved["signature"]] += 1

        recent = records[max(0, index - 7) : index + 1]
        recent_unproductive = sum(
            item["effect"] in {"noop", "hud_only"} for item in recent
        )
        recent_effective = sum(item["gameplay_changed"] for item in recent)
        actions = [item["action"] for item in recent]
        streak = 1
        for action in reversed(actions[:-1]):
            if action != actions[-1]:
                break
            streak += 1
        trigger = (
            recent_unproductive >= 3
            and recent_effective / max(1, len(recent)) < 0.25
        ) or streak >= 4
        if trigger:
            supervisor_triggers += 1
            future = records[index + 1 : index + 31]
            future_eventual_completion += int(
                any(item["level_completed"] for item in future)
            )
            future_completion_30 += int(
                any(item["level_completed"] for item in future)
            )
            future_effective_10 += int(
                any(item["gameplay_changed"] for item in future[:10])
            )
        if index >= 15 and index % 8 == 0:
            scene_routes[_scene_route(records[index - 15 : index + 1])] += 1
        history.append(query)
    module = {
        name: _finalize_family(value)
        for name, value in families.items()
    }
    return {
        "file": path.name,
        "actions": len(records),
        "lookup_families": module,
        "role_translation": {
            "directional_actions": directional,
            "exact_translation_support": role_moves,
            "support_rate": role_moves / max(1, directional),
            "unique_moved_signatures": len(moved_signatures),
        },
        "supervisor": {
            "triggers": supervisor_triggers,
            "trigger_rate": supervisor_triggers / max(1, len(records)),
            "future_effective_within_10": future_effective_10,
            "future_level_completion_within_30": future_completion_30,
            "future_eventual_level_completion": future_eventual_completion,
        },
        "scene_routes": dict(scene_routes),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    families = rows[0]["lookup_families"]
    summary = {}
    for name in families:
        queries = sum(row["lookup_families"][name]["queries"] for row in rows)
        covered = sum(row["lookup_families"][name]["covered"] for row in rows)
        effect_correct = sum(
            row["lookup_families"][name]["effect_correct"] for row in rows
        )
        effective_correct = sum(
            row["lookup_families"][name]["effective_correct"] for row in rows
        )
        mean_support = statistics.mean(
            [
                row["lookup_families"][name]["mean_support"]
                for row in rows
                if row["lookup_families"][name]["covered"]
            ]
            or [0.0]
        )
        summary[name] = {
            "queries": queries,
            "covered": covered,
            "coverage": covered / max(1, queries),
            "effect_accuracy": effect_correct / max(1, covered),
            "effective_accuracy": effective_correct / max(1, covered),
            "mean_support": mean_support,
        }
    directional = sum(
        row["role_translation"]["directional_actions"] for row in rows
    )
    moves = sum(
        row["role_translation"]["exact_translation_support"] for row in rows
    )
    triggers = sum(row["supervisor"]["triggers"] for row in rows)
    scene_routes = Counter()
    for row in rows:
        scene_routes.update(row["scene_routes"])
    return {
        "games": len(rows),
        "actions": sum(row["actions"] for row in rows),
        "lookup_families": summary,
        "role_translation": {
            "directional_actions": directional,
            "exact_translation_support": moves,
            "support_rate": moves / max(1, directional),
        },
        "supervisor": {
            "triggers": triggers,
            "trigger_rate": triggers
            / max(1, sum(row["actions"] for row in rows)),
            "future_effective_within_10": sum(
                row["supervisor"]["future_effective_within_10"]
                for row in rows
            ),
            "future_level_completion_within_30": sum(
                row["supervisor"]["future_level_completion_within_30"]
                for row in rows
            ),
            "future_eventual_level_completion": sum(
                row["supervisor"]["future_eventual_level_completion"]
                for row in rows
            ),
        },
        "scene_routes": dict(scene_routes),
    }


def run(events_dir: Path) -> dict[str, Any]:
    paths = sorted(events_dir.glob("*_p0_events.jsonl"))
    if not paths:
        raise SystemExit(f"no p0 event logs found under {events_dir}")
    rows = [audit_file(path) for path in paths]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "events_dir": str(events_dir),
        "claim_boundary": (
            "Public pass-0 observable-signal audit only. It measures tool "
            "coverage and next-effect prediction, not hidden score."
        ),
        "summary": summarize(rows),
        "games": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_EPISTEMIC_SIGNAL_AUDIT.json",
    )
    args = parser.parse_args()
    report = run(args.events)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
