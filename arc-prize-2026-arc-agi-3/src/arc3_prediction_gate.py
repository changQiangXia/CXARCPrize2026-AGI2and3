"""Runtime-installed, code-graded action prediction gate for ARC-AGI-3."""

from __future__ import annotations

import json
import os
import re
import textwrap
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class PredictionGateError(ValueError):
    """A model supplied a missing or malformed action prediction."""


_ARC_COLOR_CHARS = "WwgGcBMPRbSYOrNp"


def _session_name_for_state(state_path: Path) -> str:
    """Derive a stable per-game telemetry name from the runtime state file."""

    path = Path(state_path)
    stem = path.stem
    runtime_suffix = "_tool_runtime_state"
    if stem.endswith(runtime_suffix):
        stem = stem[: -len(runtime_suffix)]
    candidate = re.sub(
        r"[^A-Za-z0-9_.-]+",
        "_",
        stem or path.parent.name or "session",
    ).strip("._")
    return candidate or "session"


_CLAIM_PATTERNS = (
    ("noop", re.compile(r"^noop$", re.IGNORECASE)),
    ("change", re.compile(r"^change$", re.IGNORECASE)),
    ("win", re.compile(r"^win$", re.IGNORECASE)),
    ("level_up", re.compile(r"^level\s*\+\s*1$", re.IGNORECASE)),
    (
        "cell",
        re.compile(
            r"(?i:^cell\s+)(\d+)\s*,\s*(\d+)\s*=\s*"
            r"([0-9A-Fa-fWwgGcBMPRbSYOrNp])$",
        ),
    ),
    (
        "move",
        re.compile(
            r"^move\s+(\d+)\s*,\s*(\d+)\s+([+-]?\d+)\s*,\s*([+-]?\d+)$",
            re.IGNORECASE,
        ),
    ),
    ("vanish", re.compile(r"^vanish\s+(\d+)\s*,\s*(\d+)$", re.IGNORECASE)),
    (
        "region",
        re.compile(
            r"^region\s+(\d+)\s*:\s*(\d+)\s*,\s*(\d+)\s*:\s*(\d+)$",
            re.IGNORECASE,
        ),
    ),
)


def parse_prediction(text: str) -> list[dict[str, Any]]:
    if not isinstance(text, str) or not text.strip():
        raise PredictionGateError("prediction must not be empty")
    claims: list[dict[str, Any]] = []
    for raw in text.split(";"):
        part = " ".join(raw.split())
        if not part:
            continue
        for kind, pattern in _CLAIM_PATTERNS:
            found = pattern.match(part)
            if found is None:
                continue
            params: dict[str, int] = {}
            if kind == "cell":
                raw_value = found.group(3)
                value = (
                    _ARC_COLOR_CHARS.index(raw_value)
                    if raw_value in _ARC_COLOR_CHARS
                    else int(raw_value, 16)
                )
                params = {
                    "x": int(found.group(1)),
                    "y": int(found.group(2)),
                    "value": value,
                }
            elif kind == "move":
                params = {
                    "x": int(found.group(1)),
                    "y": int(found.group(2)),
                    "dx": int(found.group(3)),
                    "dy": int(found.group(4)),
                }
            elif kind == "vanish":
                params = {
                    "x": int(found.group(1)),
                    "y": int(found.group(2)),
                }
            elif kind == "region":
                params = {
                    "x0": int(found.group(1)),
                    "x1": int(found.group(2)),
                    "y0": int(found.group(3)),
                    "y1": int(found.group(4)),
                }
                if params["x1"] <= params["x0"] or params["y1"] <= params["y0"]:
                    raise PredictionGateError(
                        f"empty or reversed region: {part!r}"
                    )
            claims.append({"kind": kind, "text": part, "params": params})
            break
        else:
            raise PredictionGateError(
                f"unsupported prediction {part!r}; use noop, change, "
                "cell X,Y=V, move X,Y DX,DY, vanish X,Y, "
                "region X0:X1,Y0:Y1, level+1, or win"
            )
    if not claims:
        raise PredictionGateError("prediction contains no gradable claim")
    return claims


def _flood(
    grid: list[list[int]],
    x: int,
    y: int,
) -> tuple[int, set[tuple[int, int]]]:
    if not (0 <= y < len(grid) and 0 <= x < len(grid[0])):
        raise PredictionGateError(f"coordinate ({x},{y}) is outside the board")
    color = int(grid[y][x])
    cells = {(y, x)}
    stack = [(y, x)]
    while stack:
        row, col = stack.pop()
        for nr, nc in (
            (row - 1, col),
            (row + 1, col),
            (row, col - 1),
            (row, col + 1),
        ):
            if (
                0 <= nr < len(grid)
                and 0 <= nc < len(grid[0])
                and (nr, nc) not in cells
                and int(grid[nr][nc]) == color
            ):
                cells.add((nr, nc))
                stack.append((nr, nc))
    return color, cells


def grade_prediction(
    claims: list[dict[str, Any]],
    *,
    before: list[list[int]],
    after: list[list[int]],
    level_before: int,
    level_after: int,
    state_after: str,
    gameplay_changed: bool | None = None,
) -> list[dict[str, Any]]:
    same_shape = (
        len(before) == len(after)
        and bool(before)
        and all(len(row) == len(after[0]) for row in before)
        and all(len(row) == len(after[0]) for row in after)
    )
    changed = (
        sum(
            int(before[row][col] != after[row][col])
            for row in range(len(before))
            for col in range(len(before[0]))
        )
        if same_shape
        else None
    )
    level_advanced = int(level_after) > int(level_before)
    graded: list[dict[str, Any]] = []
    for claim in claims:
        kind = str(claim["kind"])
        params = claim.get("params") or {}
        ok = False
        actual = ""
        if kind == "noop":
            effective_change = (
                gameplay_changed
                if gameplay_changed is not None
                else bool(changed) or not same_shape
            )
            ok = not effective_change and not level_advanced
            actual = (
                "no visible change"
                if ok
                else "board changed"
                if changed
                else "level advanced"
            )
        elif kind == "change":
            effective_change = (
                gameplay_changed
                if gameplay_changed is not None
                else bool(changed) or not same_shape
            )
            ok = bool(effective_change) or level_advanced
            actual = (
                f"{changed} cells changed"
                if same_shape
                else "board shape changed"
            )
        elif kind == "level_up":
            ok = level_advanced
            actual = (
                f"level advanced to {level_after}"
                if ok
                else "level did not advance"
            )
        elif kind == "win":
            ok = str(state_after).upper() == "WIN"
            actual = f"state {state_after}"
        elif kind == "cell":
            x, y, expected = (
                int(params["x"]),
                int(params["y"]),
                int(params["value"]),
            )
            if not (same_shape and 0 <= y < len(after) and 0 <= x < len(after[0])):
                actual = "coordinates out of bounds or board shape changed"
            else:
                value = int(after[y][x])
                ok = value == expected
                actual = f"cell ({x},{y}) is {value:x}"
        elif kind == "vanish":
            x, y = int(params["x"]), int(params["y"])
            if not same_shape:
                actual = "board shape changed"
            else:
                try:
                    color, cells = _flood(before, x, y)
                except PredictionGateError as exc:
                    actual = str(exc)
                else:
                    remaining = sum(
                        int(after[row][col]) == color for row, col in cells
                    )
                    ok = remaining == 0
                    actual = f"{remaining}/{len(cells)} object cells remain"
        elif kind == "move":
            x, y = int(params["x"]), int(params["y"])
            dx, dy = int(params["dx"]), int(params["dy"])
            if not same_shape:
                actual = "board shape changed"
            else:
                try:
                    color, cells = _flood(before, x, y)
                except PredictionGateError as exc:
                    actual = str(exc)
                else:
                    shifted = {(row + dy, col + dx) for row, col in cells}
                    if not all(
                        0 <= row < len(after) and 0 <= col < len(after[0])
                        for row, col in shifted
                    ):
                        actual = "shifted object would leave the board"
                    else:
                        arrived = all(
                            int(after[row][col]) == color
                            for row, col in shifted
                        )
                        vacated = all(
                            int(after[row][col]) != color
                            for row, col in cells - shifted
                        )
                        ok = arrived and vacated
                        actual = (
                            f"object moved by ({dx:+d},{dy:+d})"
                            if ok
                            else "object did not move as predicted"
                        )
        elif kind == "region":
            x0, x1 = int(params["x0"]), int(params["x1"])
            y0, y1 = int(params["y0"]), int(params["y1"])
            if not same_shape:
                actual = "board shape changed"
            elif not changed:
                actual = "no visible change"
            else:
                outside = [
                    (col, row)
                    for row in range(len(before))
                    for col in range(len(before[0]))
                    if before[row][col] != after[row][col]
                    and not (x0 <= col < x1 and y0 <= row < y1)
                ]
                ok = not outside
                actual = (
                    f"all {changed} changes inside region"
                    if ok
                    else f"{len(outside)} changes outside region"
                )
        graded.append(
            {
                "kind": kind,
                "text": str(claim.get("text") or ""),
                "ok": ok,
                "actual": actual,
            }
        )
    return graded


def _sandbox_helpers() -> str:
    source = textwrap.dedent(
        r'''
    import re

    _GATE_PATTERNS = (
        ("noop", re.compile(r"^noop$", re.IGNORECASE)),
        ("change", re.compile(r"^change$", re.IGNORECASE)),
        ("win", re.compile(r"^win$", re.IGNORECASE)),
        ("level_up", re.compile(r"^level\s*\+\s*1$", re.IGNORECASE)),
        ("cell", re.compile(r"(?i:^cell\s+)(\d+)\s*,\s*(\d+)\s*=\s*([0-9A-Fa-fWwgGcBMPRbSYOrNp])$")),
        ("move", re.compile(r"^move\s+(\d+)\s*,\s*(\d+)\s+([+-]?\d+)\s*,\s*([+-]?\d+)$", re.IGNORECASE)),
        ("vanish", re.compile(r"^vanish\s+(\d+)\s*,\s*(\d+)$", re.IGNORECASE)),
        ("region", re.compile(r"^region\s+(\d+)\s*:\s*(\d+)\s*,\s*(\d+)\s*:\s*(\d+)$", re.IGNORECASE)),
    )


    def _gate_parse(text):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("prediction must not be empty")
        claims = []
        for raw in text.split(";"):
            part = " ".join(raw.split())
            if not part:
                continue
            for kind, pattern in _GATE_PATTERNS:
                found = pattern.match(part)
                if found is None:
                    continue
                params = {}
                if kind == "cell":
                    raw_value = found.group(3)
                    value = (
                        COLOR_CHARS.index(raw_value)
                        if COLOR_CHARS and raw_value in COLOR_CHARS
                        else int(raw_value, 16)
                    )
                    params = {
                        "x": int(found.group(1)),
                        "y": int(found.group(2)),
                        "value": value,
                    }
                elif kind == "move":
                    params = {
                        "x": int(found.group(1)),
                        "y": int(found.group(2)),
                        "dx": int(found.group(3)),
                        "dy": int(found.group(4)),
                    }
                elif kind == "vanish":
                    params = {
                        "x": int(found.group(1)),
                        "y": int(found.group(2)),
                    }
                elif kind == "region":
                    params = {
                        "x0": int(found.group(1)),
                        "x1": int(found.group(2)),
                        "y0": int(found.group(3)),
                        "y1": int(found.group(4)),
                    }
                    if params["x1"] <= params["x0"] or params["y1"] <= params["y0"]:
                        raise ValueError("empty or reversed prediction region")
                claims.append({"kind": kind, "text": part, "params": params})
                break
            else:
                raise ValueError(
                    "unsupported prediction; use noop, change, cell, move, "
                    "vanish, region, level+1, or win"
                )
        if not claims:
            raise ValueError("prediction contains no gradable claim")
        return claims


    def _gate_flood(grid, x, y):
        if not (0 <= y < len(grid) and 0 <= x < len(grid[0])):
            raise ValueError("prediction coordinate is outside the board")
        color = int(grid[y][x])
        cells = {(y, x)}
        stack = [(y, x)]
        while stack:
            row, col = stack.pop()
            for nr, nc in (
                (row - 1, col),
                (row + 1, col),
                (row, col - 1),
                (row, col + 1),
            ):
                if (
                    0 <= nr < len(grid)
                    and 0 <= nc < len(grid[0])
                    and (nr, nc) not in cells
                    and int(grid[nr][nc]) == color
                ):
                    cells.add((nr, nc))
                    stack.append((nr, nc))
        return color, cells


    def _gate_grade(claims, before, after, level_before, level_after, state_after, gameplay_changed=None):
        same_shape = (
            len(before) == len(after)
            and bool(before)
            and all(len(row) == len(after[0]) for row in before)
            and all(len(row) == len(after[0]) for row in after)
        )
        changed = (
            sum(
                int(before[row][col] != after[row][col])
                for row in range(len(before))
                for col in range(len(before[0]))
            )
            if same_shape
            else None
        )
        level_advanced = int(level_after) > int(level_before)
        graded = []
        for claim in claims:
            kind = str(claim["kind"])
            params = claim.get("params") or {}
            ok = False
            actual = ""
            if kind == "noop":
                effective_change = (
                    gameplay_changed
                    if gameplay_changed is not None
                    else bool(changed) or not same_shape
                )
                ok = not effective_change and not level_advanced
                actual = "no visible change" if ok else "board changed or level advanced"
            elif kind == "change":
                effective_change = (
                    gameplay_changed
                    if gameplay_changed is not None
                    else bool(changed) or not same_shape
                )
                ok = bool(effective_change) or level_advanced
                actual = f"{changed} cells changed" if same_shape else "board shape changed"
            elif kind == "level_up":
                ok = level_advanced
                actual = f"level advanced to {level_after}" if ok else "level did not advance"
            elif kind == "win":
                ok = str(state_after).upper() == "WIN"
                actual = f"state {state_after}"
            elif kind == "cell":
                x, y, expected = int(params["x"]), int(params["y"]), int(params["value"])
                if not (same_shape and 0 <= y < len(after) and 0 <= x < len(after[0])):
                    actual = "coordinates out of bounds or board shape changed"
                else:
                    value = int(after[y][x])
                    ok = value == expected
                    actual = f"cell ({x},{y}) is {value:x}"
            elif kind == "vanish":
                x, y = int(params["x"]), int(params["y"])
                if not same_shape:
                    actual = "board shape changed"
                else:
                    try:
                        color, cells = _gate_flood(before, x, y)
                    except ValueError as exc:
                        actual = str(exc)
                    else:
                        remaining = sum(int(after[row][col]) == color for row, col in cells)
                        ok = remaining == 0
                        actual = f"{remaining}/{len(cells)} object cells remain"
            elif kind == "move":
                x, y = int(params["x"]), int(params["y"])
                dx, dy = int(params["dx"]), int(params["dy"])
                if not same_shape:
                    actual = "board shape changed"
                else:
                    try:
                        color, cells = _gate_flood(before, x, y)
                    except ValueError as exc:
                        actual = str(exc)
                    else:
                        shifted = {(row + dy, col + dx) for row, col in cells}
                        if not all(0 <= row < len(after) and 0 <= col < len(after[0]) for row, col in shifted):
                            actual = "shifted object would leave the board"
                        else:
                            arrived = all(int(after[row][col]) == color for row, col in shifted)
                            vacated = all(int(after[row][col]) != color for row, col in cells - shifted)
                            ok = arrived and vacated
                            actual = "object moved as predicted" if ok else "object did not move as predicted"
            elif kind == "region":
                x0, x1 = int(params["x0"]), int(params["x1"])
                y0, y1 = int(params["y0"]), int(params["y1"])
                if not same_shape:
                    actual = "board shape changed"
                elif not changed:
                    actual = "no visible change"
                else:
                    outside = [
                        (col, row)
                        for row in range(len(before))
                        for col in range(len(before[0]))
                        if before[row][col] != after[row][col]
                        and not (x0 <= col < x1 and y0 <= row < y1)
                    ]
                    ok = not outside
                    actual = (
                        f"all {changed} changes inside region"
                        if ok
                        else f"{len(outside)} changes outside region"
                    )
            graded.append({"kind": kind, "text": str(claim.get("text") or ""), "ok": ok, "actual": actual})
        return graded
'''
    ).strip("\n")
    return source


_OLD_ACTION = """    def action(actions):
        normalized_actions = _normalize_actions(actions)
        _send({"type": "action", "actions": normalized_actions})
        reply = _recv()
        if reply.get("type") == "action_error":
            raise RuntimeError(str(reply.get("error", "action failed")))
        if reply.get("type") != "action_result":
            raise RuntimeError("Invalid action response from sandbox host.")
        action_result = reply.get("action_result") or {}
        action_results.append(action_result)
        _refresh_state(reply.get("state") or {})
        return action_result
"""

_NEW_ACTION = """    def action(actions, predictions=None):
        normalized_actions = _normalize_actions(actions)
        if predictions is None:
            raise ValueError(
                "prediction required: call action(actions, predictions=[...]) "
                "with one gradable prediction per action"
            )
        if isinstance(predictions, str):
            prediction_values = [predictions]
        elif isinstance(predictions, (list, tuple)):
            prediction_values = list(predictions)
        else:
            raise TypeError("predictions must be a string or list of strings")
        if len(prediction_values) != len(normalized_actions):
            raise ValueError(
                "predictions length must equal actions length before any paid action"
            )

        # Parse every prediction before the first paid action. A malformed
        # later step therefore cannot consume an earlier action.
        parsed_predictions = [
            _gate_parse(str(prediction)) for prediction in prediction_values
        ]
        step_results = []
        for index, (normalized_action, parsed, prediction) in enumerate(
            zip(normalized_actions, parsed_predictions, prediction_values),
            start=1,
        ):
            before_frame = runtime_globals.get("current_frame")
            if before_frame is None:
                raise RuntimeError("current_frame is unavailable before action")
            before_grid = [list(row) for row in before_frame._grid]
            before_level = int(before_frame.level)

            _send({"type": "action", "actions": [normalized_action]})
            reply = _recv()
            if reply.get("type") == "action_error":
                raise RuntimeError(str(reply.get("error", "action failed")))
            if reply.get("type") != "action_result":
                raise RuntimeError("Invalid action response from sandbox host.")
            action_result = dict(reply.get("action_result") or {})
            _refresh_state(reply.get("state") or {})
            after_frame = runtime_globals.get("current_frame")
            after_grid = [list(row) for row in after_frame._grid]
            grades = _gate_grade(
                parsed,
                before=before_grid,
                after=after_grid,
                level_before=before_level,
                level_after=int(after_frame.level),
                state_after=str(action_result.get("state") or ""),
            )
            gate_payload = {
                "enabled": True,
                "action_index": index,
                "requested_count": len(normalized_actions),
                "prediction": str(prediction),
                "ok": all(grade.get("ok") for grade in grades),
                "grades": grades,
            }
            action_result["prediction_gate"] = gate_payload
            step_results.append(action_result)
            action_results.append(action_result)
            if not gate_payload["ok"]:
                raise RuntimeError(
                    "prediction mismatch at action "
                    f"{index}/{len(normalized_actions)}: "
                    + "; ".join(
                        f"{grade['text']} -> {grade['actual']}"
                        for grade in grades
                        if not grade.get("ok")
                    )
                    + "; remaining actions were not executed"
                )
            if bool(
                action_result.get("done")
                or action_result.get("level_completed")
                or action_result.get("game_over")
                or action_result.get("run_complete")
            ):
                break

        final_result = dict(step_results[-1])
        final_result["requested_count"] = len(normalized_actions)
        final_result["executed_count"] = len(step_results)
        final_result["stopped_early"] = len(step_results) < len(normalized_actions)
        final_result["prediction_gate_summary"] = {
            "requested_count": len(normalized_actions),
            "executed_count": len(step_results),
            "all_ok": all(
                bool(item["prediction_gate"].get("ok")) for item in step_results
            ),
        }
        action_results[-1]["prediction_gate_summary"] = dict(
            final_result["prediction_gate_summary"]
        )
        return final_result
"""


def _patch_sandbox_source_v1(source: str) -> str:
    if source.count(_OLD_ACTION) != 1:
        raise PredictionGateError(
            "sandbox action block must occur exactly once"
        )
    helper_source = _sandbox_helpers()
    patched = source.replace(
        "    def action(actions):\n",
        helper_source + "\n    def action(actions):\n",
        1,
    )
    if patched.count(_NEW_ACTION) == 0:
        old_start = patched.index("    def action(actions):\n")
        old_end = patched.index(
            '    runtime_globals["action"] = action\n',
            old_start,
        )
        patched = (
            patched[:old_start]
            + _NEW_ACTION
            + patched[old_end:]
        )
    return patched


_GATED_ACTION_SOURCE = r'''
def action(actions, predictions=None):
    normalized_actions = _normalize_actions(actions)
    if predictions is None:
        if len(normalized_actions) == 1:
            exploratory_result = dict(
                _legacy_action([normalized_actions[0]]) or {}
            )
            exploratory_result["prediction_gate_summary"] = {
                "mode": "exploratory",
                "requested_count": 1,
                "executed_count": (
                    1 if exploratory_result.get("executed") else 0
                ),
                "all_ok": None,
            }
            if action_results:
                action_results[-1] = exploratory_result
            else:
                action_results.append(exploratory_result)
            return exploratory_result
        raise ValueError(
            "prediction required for a multi-action queue: call "
            "action(actions, predictions=[...]) with one gradable prediction "
            "per action. A single exploratory action may omit predictions."
        )
    if isinstance(predictions, str):
        prediction_values = [predictions]
    elif isinstance(predictions, (list, tuple)):
        prediction_values = list(predictions)
    else:
        raise TypeError("predictions must be a string or list of strings")
    if len(prediction_values) != len(normalized_actions):
        raise ValueError(
            "predictions length must equal actions length before any paid action"
        )

    # Parse every prediction before the first paid action. A malformed later
    # step therefore cannot consume an earlier action.
    parsed_predictions = [
        _gate_parse(str(prediction)) for prediction in prediction_values
    ]
    step_results = []
    for index, (normalized_action, parsed, prediction) in enumerate(
        zip(normalized_actions, parsed_predictions, prediction_values),
        start=1,
    ):
        before_frame = runtime_globals.get("current_frame")
        if before_frame is None:
            raise RuntimeError("current_frame is unavailable before action")
        before_grid = [list(row) for row in before_frame._grid]
        before_level = int(before_frame.level)

        action_result = dict(_legacy_action([normalized_action]) or {})
        after_frame = runtime_globals.get("current_frame")
        after_grid = [list(row) for row in after_frame._grid]
        grades = _gate_grade(
            parsed,
            before=before_grid,
            after=after_grid,
            level_before=before_level,
            level_after=int(after_frame.level),
            state_after=str(action_result.get("state") or ""),
            gameplay_changed=action_result.get("gameplay_changed"),
        )
        gate_payload = {
            "enabled": True,
            "action_index": index,
            "requested_count": len(normalized_actions),
            "prediction": str(prediction),
            "ok": all(grade.get("ok") for grade in grades),
            "grades": grades,
        }
        action_result["prediction_gate"] = gate_payload
        if action_results:
            action_results[-1] = action_result
        else:
            action_results.append(action_result)
        step_results.append(action_result)
        if not gate_payload["ok"]:
            raise RuntimeError(
                "prediction mismatch at action "
                f"{index}/{len(normalized_actions)}: "
                + "; ".join(
                    f"{grade['text']} -> {grade['actual']}"
                    for grade in grades
                    if not grade.get("ok")
                )
                + "; remaining actions were not executed"
            )
        if bool(
            action_result.get("done")
            or action_result.get("level_completed")
            or action_result.get("game_over")
            or action_result.get("run_complete")
        ):
            break
        barrier_policy = os.environ.get(
            "ARC3_QUEUE_BARRIER_POLICY",
            "hud_only",
        ).strip().lower()
        if barrier_policy not in {"hud_only", "noop_only", "any"}:
            barrier_policy = "hud_only"
        barrier_triggered = False
        if action_result.get("executed") and action_result.get("gameplay_changed") is False:
            board_changed = action_result.get("board_changed")
            if barrier_policy == "any":
                barrier_triggered = True
            elif barrier_policy == "hud_only":
                barrier_triggered = board_changed is True
            elif barrier_policy == "noop_only":
                barrier_triggered = board_changed is False
        if (
            index < len(normalized_actions)
            and barrier_triggered
        ):
            raise RuntimeError(
                "prediction-gated queue stopped after action "
                f"{index}/{len(normalized_actions)}: the action triggered the "
                f"{barrier_policy} unproductive barrier; remaining actions "
                "were not executed"
            )

    final_result = dict(step_results[-1])
    final_result["requested_count"] = len(normalized_actions)
    final_result["executed_count"] = len(step_results)
    final_result["stopped_early"] = len(step_results) < len(normalized_actions)
    final_result["prediction_gate_summary"] = {
        "requested_count": len(normalized_actions),
        "executed_count": len(step_results),
        "all_ok": all(
            bool(item["prediction_gate"].get("ok")) for item in step_results
        ),
    }
    action_results[-1]["prediction_gate_summary"] = dict(
        final_result["prediction_gate_summary"]
    )
    return final_result
'''


def patch_sandbox_source(source: str) -> str:
    """Patch either the frozen base sandbox or a later hardened variant."""

    if "def _legacy_action(actions):" in source:
        return source
    action_match = re.search(
        r"^(?P<indent>[ ]+)def action\(actions\):\n",
        source,
        flags=re.MULTILINE,
    )
    if action_match is None:
        raise PredictionGateError("sandbox action function was not found")
    if len(
        re.findall(
            r"^[ ]+def action\(actions\):\n",
            source,
            flags=re.MULTILINE,
        )
    ) != 1:
        raise PredictionGateError("sandbox action function must occur once")

    indent = action_match.group("indent")
    legacy_declaration = f"{indent}def _legacy_action(actions):\n"
    source = (
        source[: action_match.start()]
        + legacy_declaration
        + source[action_match.end() :]
    )
    helpers = textwrap.indent(_sandbox_helpers(), indent)
    source = source.replace(
        legacy_declaration,
        helpers + "\n\n" + legacy_declaration,
        1,
    )
    install_match = re.search(
        r"^(?P<indent>[ ]+)runtime_globals\[\"action\"\] = action\n",
        source,
        flags=re.MULTILINE,
    )
    if install_match is None or install_match.group("indent") != indent:
        raise PredictionGateError(
            "sandbox action installation marker was not found"
        )
    gated_action = textwrap.indent(
        textwrap.dedent(_GATED_ACTION_SOURCE).strip("\n"),
        indent,
    )
    return (
        source[: install_match.start()]
        + gated_action
        + "\n\n"
        + source[install_match.start() :]
    )


def run_self_test() -> dict[str, Any]:
    """Exercise the patched sandbox using a fake action host."""

    from inference.agent import python_tool_sandbox as sandbox

    def frame(grid: list[list[int]], step: int) -> dict[str, Any]:
        return {
            "ascii": "\n".join(
                "".join(str(value) for value in row) for row in grid
            ),
            "step": step,
            "level": 1,
            "shape": [len(grid), len(grid[0])],
            "grid": grid,
        }

    def scenario(
        code: str,
        *,
        after_grid: list[list[int]] | None = None,
        first_gameplay_changed: bool = True,
        first_board_changed: bool | None = None,
    ) -> tuple[dict[str, Any], list[str]]:
        calls: list[str] = []
        final_grid = after_grid or [[1]]

        def handler(actions: list[dict], **_kwargs) -> dict[str, Any]:
            calls.append(str(actions[0]["action"]))
            gameplay_changed = (
                len(calls) == 1 and first_gameplay_changed
            )
            board_changed = (
                gameplay_changed
                if first_board_changed is None
                else len(calls) == 1 and first_board_changed
            )
            result = {
                "executed": True,
                "action_num": len(calls),
                "level": 1,
                "score": 0,
                "reward": 0.0,
                "state": "PLAYING",
                "valid_actions": ["ACTION1", "ACTION2"],
                "board_changed": board_changed,
                "gameplay_changed": gameplay_changed,
                "no_op": not gameplay_changed,
                "done": False,
                "level_completed": False,
                "game_over": False,
                "run_complete": False,
            }
            return {
                "action_result": result,
                "state": {
                    "current_frame": frame(final_grid, len(calls)),
                    "history": [],
                    "valid_actions": ["ACTION1", "ACTION2"],
                    "last_action_call_result": result,
                    "last_action_result": result,
                    "death_ledger": {"attempts": []},
                },
            }

        response = sandbox.run_sandboxed_python(
            code=code,
            timeout_seconds=15,
            initial_state={
                "current_frame": frame([[0]], 0),
                "history": [],
                "valid_actions": ["ACTION1", "ACTION2"],
                "last_action_call_result": {},
                "last_action_result": {},
                "death_ledger": {"attempts": []},
            },
            action_handler=handler,
        )
        return response, calls

    exploratory, exploratory_calls = scenario("action('ACTION1')")
    missing, missing_calls = scenario("action(['ACTION1','ACTION2'])")
    malformed, malformed_calls = scenario(
        "action(['ACTION1','ACTION2'], "
        "predictions=['change','free text'])"
    )
    mismatch, mismatch_calls = scenario(
        "action(['ACTION1','ACTION2','ACTION1'], "
        "predictions=['change','change','change'])"
    )
    success, success_calls = scenario(
        "action(['ACTION1','ACTION2'], predictions=['change','noop'])"
    )
    hud, hud_calls = scenario(
        "action(['ACTION1','ACTION2'], predictions=['noop','noop'])",
        first_gameplay_changed=False,
        first_board_changed=True,
    )
    noop, noop_calls = scenario(
        "action(['ACTION1','ACTION2'], predictions=['noop','noop'])",
        first_gameplay_changed=False,
        first_board_changed=False,
    )
    barrier_policy = os.environ.get(
        "ARC3_QUEUE_BARRIER_POLICY",
        "hud_only",
    ).strip().lower()
    if barrier_policy not in {"hud_only", "noop_only", "any"}:
        barrier_policy = "hud_only"
    summary = (
        (success.get("action_results") or [{}])[-1].get(
            "prediction_gate_summary"
        )
        or {}
    )
    report = {
        "installed": True,
        "missing_prediction_zero_actions": (
            not missing_calls
            and "prediction required for a multi-action queue"
            in str(missing.get("error") or "")
        ),
        "single_exploratory_action_allowed": (
            exploratory_calls == ["ACTION1"]
            and not exploratory.get("error")
            and (
                (exploratory.get("action_results") or [{}])[-1]
                .get("prediction_gate_summary", {})
                .get("mode")
                == "exploratory"
            )
        ),
        "malformed_prediction_zero_actions": (
            not malformed_calls
            and "unsupported prediction" in str(malformed.get("error") or "")
        ),
        "mismatch_stops_remaining_batch": (
            mismatch_calls == ["ACTION1", "ACTION2"]
            and "prediction mismatch at action 2/3"
            in str(mismatch.get("error") or "")
        ),
        "matching_batch_executes_all_steps": (
            success_calls == ["ACTION1", "ACTION2"]
            and not success.get("error")
            and summary.get("all_ok") is True
            and summary.get("executed_count") == 2
        ),
        "configured_hud_barrier": (
            (
                hud_calls == ["ACTION1"]
                and (
                    "hud_only unproductive barrier"
                    if barrier_policy == "hud_only"
                    else "any unproductive barrier"
                )
                in str(hud.get("error") or "")
            )
            if barrier_policy in {"hud_only", "any"}
            else (
                hud_calls == ["ACTION1", "ACTION2"]
                and not hud.get("error")
            )
        ),
        "configured_noop_barrier": (
            (
                noop_calls == ["ACTION1"]
                and "noop_only unproductive barrier"
                in str(noop.get("error") or "")
            )
            if barrier_policy == "noop_only"
            else (
                noop_calls == ["ACTION1"]
                and "any unproductive barrier"
                in str(noop.get("error") or "")
            )
            if barrier_policy == "any"
            else (
                noop_calls == ["ACTION1", "ACTION2"]
                and not noop.get("error")
            )
        ),
    }
    report["ok"] = all(
        value
        for key, value in report.items()
        if key != "ok" and key != "installed"
    ) and report["installed"]
    return report


PREDICTION_PROMPT = (
    "\n\nPrediction-checked action queues:\n"
    "- A single exploratory action may call `action(action)` without a "
    "prediction.\n"
    "- A multi-action queue must call `action(actions, predictions=[...])`, "
    "with exactly one prediction string per action and in the same order.\n"
    "- Supported claims: `noop`, `change`, `cell X,Y=V`, "
    "`move X,Y DX,DY`, `vanish X,Y`, `region X0:X1,Y0:Y1`, "
    "`level+1`, and `win`. Separate multiple claims for one action with `;`.\n"
    "- Coordinates are x=column, y=row. For `cell`, V may be either the "
    "model-visible ARC color letter (for example `R` or `b`) or a hexadecimal "
    "digit 0-f.\n"
    "- Predict the visible settled consequence of the very next action. "
    "A missing or malformed prediction on a multi-action queue is rejected "
    "before any paid action.\n"
    "- Batch actions only when every step has its own prediction. Execution "
    "stops immediately at the first mismatch, HUD-only effect (default), "
    "level transition, or terminal state; later queue steps are discarded.\n"
    "- `ARC3_QUEUE_BARRIER_POLICY` may be `hud_only`, `noop_only`, or `any`. "
    "The default is `hud_only` because public replay found that unconditionally "
    "stopping on matched no-ops can sacrifice a later level completion.\n"
    "- Example: `action([{'action': 'MOUSE', 'row': 17, 'col': 15}], "
    "predictions=['cell 15,17=R; change'])`.\n"
)


def install(
    *,
    status_path: Path | None = None,
    metrics_path: Path | None = None,
    metrics_dir: Path | None = None,
) -> dict[str, Any]:
    enabled = os.environ.get("ARC3_PREDICTION_GATE", "1").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    status: dict[str, Any] = {
        "enabled": enabled,
        "installed": False,
        "reason": "disabled",
    }
    if enabled:
        import inference.agent.prompts as prompts
        import inference.agent.python_tool_sandbox as sandbox
        import inference.agent.tool_agent as tool_agent

        if not getattr(sandbox, "_arc3_env_bridge_installed", False):
            original_env = sandbox._sandbox_env

            def sandbox_env_with_arc3() -> dict[str, str]:
                environment = original_env()
                environment.update(
                    {
                        key: value
                        for key, value in os.environ.items()
                        if key.startswith("ARC3_")
                    }
                )
                return environment

            sandbox._sandbox_env = sandbox_env_with_arc3
            sandbox._arc3_env_bridge_installed = True

        sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(
            sandbox._SANDBOX_BOOTSTRAP
        )
        for module in (prompts, tool_agent):
            prompt_field = (
                "PYTHON_ADDENDUM_TAIL"
                if hasattr(module, "PYTHON_ADDENDUM_TAIL")
                else "PYTHON_ADDENDUM"
            )
            current_prompt = str(getattr(module, prompt_field))
            if "Prediction-checked action queues" not in current_prompt:
                setattr(
                    module,
                    prompt_field,
                    current_prompt + PREDICTION_PROMPT,
                )
        original_compact = tool_agent.ToolAgent._compact_action_result
        if not getattr(
            original_compact,
            "_arc3_prediction_gate_preserves_metrics",
            False,
        ):
            metrics_lock = threading.Lock()
            totals_by_session: dict[str, dict[str, int]] = {}
            metric_context = threading.local()
            configured_metrics_path = metrics_path or Path(
                os.environ.get(
                    "ARC3_PREDICTION_GATE_METRICS_PATH",
                    "/kaggle/working/prediction_gate_metrics.json",
                )
            )
            configured_metrics_dir = metrics_dir or (
                configured_metrics_path.parent
                / configured_metrics_path.stem
            )

            def totals_for(session_name: str) -> dict[str, int]:
                key = (
                    "aggregate"
                    if metrics_path is not None
                    else session_name
                )
                return totals_by_session.setdefault(
                    key,
                    {
                        "action_steps": 0,
                        "matched_steps": 0,
                        "mismatched_steps": 0,
                        "claims": 0,
                        "failed_claims": 0,
                        "rejected_prediction_calls": 0,
                        "queue_barrier_stops": 0,
                    },
                )

            def destination_for(session_name: str) -> Path:
                if metrics_path is not None:
                    return metrics_path
                return configured_metrics_dir / f"{session_name}.json"

            def persist_locked(session_name: str) -> None:
                totals = totals_for(session_name)
                snapshot = dict(totals)
                snapshot["executed_coverage"] = (
                    totals["matched_steps"]
                    / max(1, totals["action_steps"])
                )
                snapshot["overall_coverage"] = (
                    totals["matched_steps"]
                    / max(
                        1,
                        totals["action_steps"]
                        + totals["rejected_prediction_calls"],
                    )
                )
                snapshot["queue_barrier_policy"] = (
                    os.environ.get(
                        "ARC3_QUEUE_BARRIER_POLICY",
                        "hud_only",
                    ).strip().lower()
                )
                snapshot["updated_at"] = datetime.now(
                    timezone.utc
                ).isoformat()
                destination = destination_for(session_name)
                try:
                    destination.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )
                    temporary = destination.with_suffix(
                        destination.suffix + ".tmp"
                    )
                    temporary.write_text(
                        json.dumps(
                            snapshot,
                            indent=2,
                            sort_keys=True,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    temporary.replace(destination)
                except OSError:
                    pass

            def compact_with_gate(self, payload):
                compact = original_compact(self, payload)
                gate = payload.get("prediction_gate")
                if isinstance(gate, dict):
                    session_name = str(
                        getattr(metric_context, "session_name", "session")
                    )
                    compact["prediction_gate"] = gate
                    grades = [
                        item
                        for item in gate.get("grades") or []
                        if isinstance(item, dict)
                    ]
                    with metrics_lock:
                        totals = totals_for(session_name)
                        totals["action_steps"] += 1
                        totals["claims"] += len(grades)
                        totals["failed_claims"] += sum(
                            not bool(item.get("ok")) for item in grades
                        )
                        if bool(gate.get("ok")):
                            totals["matched_steps"] += 1
                        else:
                            totals["mismatched_steps"] += 1
                        persist_locked(session_name)
                summary = payload.get("prediction_gate_summary")
                if isinstance(summary, dict):
                    compact["prediction_gate_summary"] = summary
                return compact

            compact_with_gate._arc3_prediction_gate_preserves_metrics = True
            tool_agent.ToolAgent._compact_action_result = compact_with_gate
            original_run = tool_agent.ToolAgent._run_python_tool
            if not getattr(
                original_run,
                "_arc3_prediction_gate_counts_rejections",
                False,
            ):
                def run_with_gate(self, state_path, arguments):
                    session_name = _session_name_for_state(
                        Path(state_path)
                    )
                    metric_context.session_name = session_name
                    result = original_run(self, state_path, arguments)
                    content = str(getattr(result, "content", "") or "")
                    if any(
                        marker in content
                        for marker in (
                            "prediction required",
                            "predictions length",
                            "predictions must be",
                            "unsupported prediction",
                            "unproductive barrier",
                        )
                    ):
                        with metrics_lock:
                            totals = totals_for(session_name)
                            totals["rejected_prediction_calls"] += 1
                            if "unproductive barrier" in content:
                                totals["queue_barrier_stops"] += 1
                            persist_locked(session_name)
                    return result

                run_with_gate._arc3_prediction_gate_counts_rejections = True
                tool_agent.ToolAgent._run_python_tool = run_with_gate
        status = {
            "enabled": True,
            "installed": True,
            "reason": "patched",
            "metrics_artifact": str(
                metrics_path
                or metrics_dir
                or (
                    Path(
                        os.environ.get(
                            "ARC3_PREDICTION_GATE_METRICS_PATH",
                            "/kaggle/working/prediction_gate_metrics.json",
                        )
                    ).parent
                    / Path(
                        os.environ.get(
                            "ARC3_PREDICTION_GATE_METRICS_PATH",
                            "/kaggle/working/prediction_gate_metrics.json",
                        )
                    ).stem
                )
            ),
            "claims": [
                "noop",
                "change",
                "cell",
                "move",
                "vanish",
                "region",
                "level+1",
                "win",
            ],
            "queue_barrier_policy": (
                os.environ.get(
                    "ARC3_QUEUE_BARRIER_POLICY",
                    "hud_only",
                ).strip().lower()
                if os.environ.get(
                    "ARC3_QUEUE_BARRIER_POLICY",
                    "hud_only",
                ).strip().lower()
                in {"hud_only", "noop_only", "any"}
                else "hud_only"
            ),
        }
    if status_path is not None:
        status_path.write_text(
            json.dumps(status, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return status
