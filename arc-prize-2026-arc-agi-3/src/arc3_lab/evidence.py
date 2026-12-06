"""Queryable visual and transition evidence for ARC-AGI-3 runs."""

from __future__ import annotations

import base64
import io
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .predictions import Transition


ARC_COLOR_MAP: tuple[tuple[int, int, int], ...] = (
    (255, 255, 255),
    (204, 204, 204),
    (153, 153, 153),
    (102, 102, 102),
    (51, 51, 51),
    (0, 0, 0),
    (229, 58, 163),
    (255, 123, 204),
    (249, 60, 49),
    (30, 147, 255),
    (136, 216, 241),
    (255, 220, 0),
    (255, 133, 27),
    (146, 18, 49),
    (79, 204, 48),
    (163, 86, 214),
)


class EvidenceError(ValueError):
    """The requested evidence is absent or malformed."""


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise EvidenceError(f"event log not found: {path}")
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise EvidenceError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise EvidenceError(f"{path}:{line_number}: event must be an object")
        rows.append(value)
    return rows


def _grid(value: Any) -> np.ndarray | None:
    if isinstance(value, Mapping):
        for key in ("board", "grid", "current_frame", "frame", "data"):
            if key in value:
                found = _grid(value[key])
                if found is not None:
                    return found
        return None
    if isinstance(value, np.ndarray):
        array = value
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        array = np.asarray(value)
    else:
        return None
    if array.ndim != 2 or array.size == 0:
        return None
    if not np.issubdtype(array.dtype, np.number):
        return None
    if not np.all(np.isfinite(array)):
        return None
    return array.astype(np.int16, copy=False)


def _first_grid(event: Mapping[str, Any], keys: Sequence[str]) -> np.ndarray | None:
    for key in keys:
        if key not in event:
            continue
        found = _grid(event[key])
        if found is not None:
            return found
    return None


def extract_frames(event: Mapping[str, Any]) -> tuple[np.ndarray, ...]:
    """Return all available frames, preferring the complete animation chain."""

    for key in ("all_frames", "frames", "animation_frames"):
        value = event.get(key)
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            frames = tuple(
                frame
                for item in value
                if (frame := _grid(item)) is not None
            )
            if frames:
                settled = _first_grid(event, ("board", "grid"))
                if settled is not None and not np.array_equal(frames[-1], settled):
                    return frames + (settled,)
                return frames
    settled = _first_grid(event, ("board", "grid", "frame"))
    if settled is None:
        raise EvidenceError("event contains no board or frame data")
    return (settled,)


def _event_number(event: Mapping[str, Any], fallback: int) -> int:
    for key in ("id", "event_id", "action_num", "action_number"):
        value = event.get(key)
        if isinstance(value, (int, np.integer)):
            return int(value)
    return fallback


def _event_level(event: Mapping[str, Any], default: int = 1) -> int:
    for key in ("level_after", "level", "current_level"):
        value = event.get(key)
        if isinstance(value, (int, np.integer)):
            return int(value)
    levels_completed = event.get("levels_completed")
    if isinstance(levels_completed, (int, np.integer)):
        return int(levels_completed) + 1
    return default


def _event_state(event: Mapping[str, Any]) -> str:
    for key in ("state_after", "state", "run_status"):
        value = event.get(key)
        if value is not None:
            return str(value).upper()
    return "PLAYING"


def crop_grid(
    grid: np.ndarray,
    bbox: tuple[int, int, int, int] | None,
) -> np.ndarray:
    """Crop with half-open ``(x0, x1, y0, y1)`` coordinates."""

    if bbox is None:
        return np.asarray(grid)
    x0, x1, y0, y1 = (int(value) for value in bbox)
    if x0 < 0 or y0 < 0 or x1 <= x0 or y1 <= y0:
        raise EvidenceError(f"invalid bbox {(x0, x1, y0, y1)}")
    if x1 > grid.shape[1] or y1 > grid.shape[0]:
        raise EvidenceError(
            f"bbox {(x0, x1, y0, y1)} exceeds board "
            f"{grid.shape[1]}x{grid.shape[0]}"
        )
    return np.asarray(grid[y0:y1, x0:x1])


def grid_to_png_data_url(grid: np.ndarray, *, scale: int = 8) -> str:
    if scale < 1:
        raise ValueError("scale must be positive")
    board = np.asarray(grid)
    image = Image.new("RGB", (board.shape[1], board.shape[0]))
    pixels = image.load()
    for row in range(board.shape[0]):
        for col in range(board.shape[1]):
            value = int(board[row, col])
            pixels[col, row] = ARC_COLOR_MAP[
                value if 0 <= value < len(ARC_COLOR_MAP) else 0
            ]
    if scale != 1:
        image = image.resize(
            (image.width * scale, image.height * scale),
            Image.Resampling.NEAREST,
        )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(
        buffer.getvalue()
    ).decode("ascii")


def write_grid_png(
    grid: np.ndarray,
    path: Path,
    *,
    scale: int = 8,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = grid_to_png_data_url(grid, scale=scale).split(",", 1)[1]
    path.write_bytes(base64.b64decode(data))
    return path


@dataclass(frozen=True)
class EventRef:
    number: int
    index: int
    event: Mapping[str, Any]
    frames: tuple[np.ndarray, ...]

    @property
    def settled(self) -> np.ndarray:
        return self.frames[-1]

    @property
    def level(self) -> int:
        return _event_level(self.event)

    @property
    def state(self) -> str:
        return _event_state(self.event)


class EventTimeline:
    """Read-only index over an event JSONL file."""

    def __init__(
        self,
        path: Path,
        events: Iterable[Mapping[str, Any]],
    ) -> None:
        self.path = path.resolve()
        indexed: list[EventRef] = []
        for index, event in enumerate(events):
            try:
                frames = extract_frames(event)
            except EvidenceError:
                continue
            position = len(indexed)
            indexed.append(
                EventRef(
                    number=_event_number(event, index),
                    index=position,
                    event=event,
                    frames=frames,
                )
            )
        self._events = tuple(indexed)
        action_numbers: dict[int, list[int]] = {}
        all_numbers: dict[int, list[int]] = {}
        for index, event in enumerate(self._events):
            all_numbers.setdefault(event.number, []).append(index)
            if str(event.event.get("type") or "").lower() not in {
                "analysis",
                "observation",
            }:
                action_numbers.setdefault(event.number, []).append(index)
        self._by_number = {
            number: action_numbers.get(number, indexes)
            for number, indexes in all_numbers.items()
        }
        if not self._events:
            raise EvidenceError(f"event log is empty: {path}")

    @classmethod
    def from_path(cls, path: Path) -> "EventTimeline":
        return cls(path, load_jsonl(path))

    def __len__(self) -> int:
        return len(self._events)

    @property
    def events(self) -> tuple[EventRef, ...]:
        return self._events

    def resolve(self, ref: int | str | None = None) -> EventRef:
        if ref is None:
            return self._events[-1]
        if isinstance(ref, (int, np.integer)):
            candidates = self._by_number.get(int(ref))
            if candidates:
                return self._events[candidates[-1]]
            if 0 <= int(ref) < len(self._events):
                return self._events[int(ref)]
            raise EvidenceError(f"event {ref} not found")
        text = str(ref)
        if text.isdigit():
            return self.resolve(int(text))
        for event in reversed(self._events):
            values = {
                str(event.event.get("id", "")),
                str(event.event.get("event_id", "")),
                str(event.event.get("action_display", "")),
            }
            if text in values:
                return event
        raise EvidenceError(f"event {ref!r} not found")

    def previous(self, ref: int | str | None = None) -> EventRef:
        event = self.resolve(ref)
        if event.index == 0:
            raise EvidenceError(f"event {event.number} has no predecessor")
        return self._events[event.index - 1]

    def transition(self, ref: int | str | None = None) -> dict[str, Any]:
        current = self.resolve(ref)
        previous = self.previous(current.number)
        before = previous.settled
        after = current.settled
        return {
            "event": current.number,
            "action": current.event.get("action_name")
            or current.event.get("action_display")
            or "",
            "before": before,
            "after": after,
            "changed_cells": (
                int(np.count_nonzero(before != after))
                if before.shape == after.shape
                else None
            ),
            "level_before": previous.level,
            "level_after": current.level,
            "state_before": previous.state,
            "state_after": current.state,
        }

    def as_transition(self, ref: int | str | None = None) -> Transition:
        current = self.resolve(ref)
        previous = self.previous(current.number)
        return Transition(
            action=str(
                current.event.get("action_name")
                or current.event.get("action_display")
                or ""
            ),
            before=previous.settled,
            after=current.settled,
            level_before=previous.level,
            level_after=current.level,
            state_before=previous.state,
            state_after=current.state,
            metadata=dict(current.event),
        )

    def inspect(
        self,
        ref: int | str | None = None,
        *,
        bbox: tuple[int, int, int, int] | None = None,
        scale: int = 8,
        animated: bool = False,
    ) -> dict[str, Any]:
        event = self.resolve(ref)
        frames = event.frames if animated else (event.settled,)
        crops = [crop_grid(frame, bbox) for frame in frames]
        return {
            "source": str(self.path),
            "event": event.number,
            "action": event.event.get("action_name")
            or event.event.get("action_display"),
            "level": event.level,
            "state": event.state,
            "bbox": list(bbox) if bbox is not None else None,
            "frame_count": len(crops),
            "grids": [crop.tolist() for crop in crops],
            "images": [
                grid_to_png_data_url(crop, scale=scale)
                for crop in crops[:8]
            ],
            "truncated_frames": max(0, len(crops) - 8),
        }

    def read_pixels(
        self,
        ref: int | str | None,
        bbox: tuple[int, int, int, int] | None = None,
    ) -> dict[str, Any]:
        event = self.resolve(ref)
        crop = crop_grid(event.settled, bbox)
        return {
            "event": event.number,
            "bbox": list(bbox) if bbox is not None else None,
            "shape": list(crop.shape),
            "rows": crop.tolist(),
        }

    def search(
        self,
        *,
        level: int | None = None,
        action: str | None = None,
        changed: bool | None = None,
        limit: int = 100,
        actions_only: bool = True,
    ) -> list[dict[str, Any]]:
        action_text = action.upper() if action else None
        found: list[dict[str, Any]] = []
        for event in self._events:
            if actions_only and str(event.event.get("type") or "").lower() in {
                "analysis",
                "observation",
            }:
                continue
            if level is not None and event.level != int(level):
                continue
            event_action = " ".join(
                str(value)
                for value in (
                    event.event.get("action_name"),
                    event.event.get("action_display"),
                )
                if value
            ).upper()
            if action_text and action_text not in event_action:
                continue
            if changed is not None:
                value = event.event.get("board_changed")
                if value is not changed:
                    continue
            found.append(
                {
                    "event": event.number,
                    "index": event.index,
                    "action": event_action,
                    "level": event.level,
                    "state": event.state,
                    "changed": event.event.get("board_changed"),
                    "frames": len(event.frames),
                }
            )
            if len(found) >= limit:
                break
        return found
