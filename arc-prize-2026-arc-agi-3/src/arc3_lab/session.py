"""Integrated controller for prediction-gated, evidence-backed experiments."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .memory import LayeredMemory
from .predictions import (
    PlanResult,
    Step,
    StepResult,
    Transition,
    execute_plan,
)


class SessionError(ValueError):
    """An experiment session cannot continue safely."""


def _board_hash(board: np.ndarray) -> str:
    array = np.ascontiguousarray(np.asarray(board, dtype=np.int16))
    return hashlib.sha256(array.tobytes()).hexdigest()


@dataclass(frozen=True)
class SessionPaths:
    root: Path
    events: Path
    memory: Path
    report: Path

    @classmethod
    def create(cls, root: Path) -> "SessionPaths":
        root = root.resolve()
        return cls(
            root=root,
            events=root / "events.jsonl",
            memory=root / "memory.json",
            report=root / "MEMORY.md",
        )


class ExperimentSession:
    """One game's controller-owned action, evidence, and memory loop."""

    def __init__(
        self,
        game_id: str,
        root: Path,
        *,
        current_level: int = 1,
    ) -> None:
        self.paths = SessionPaths.create(root)
        self.paths.root.mkdir(parents=True, exist_ok=True)
        self.game_id = str(game_id)
        self.memory = LayeredMemory(
            self.game_id,
            current_level=current_level,
        )
        self._next_event = 0
        self._event_count = 0
        self._last_board: np.ndarray | None = None

    @classmethod
    def resume(
        cls,
        game_id: str,
        root: Path,
        *,
        current_level: int = 1,
    ) -> "ExperimentSession":
        from .evidence import EventTimeline
        from .memory import LayeredMemory

        session = cls(game_id, root, current_level=current_level)
        if not session.paths.events.is_file():
            raise SessionError(f"no event log to resume: {session.paths.events}")
        timeline = EventTimeline.from_path(session.paths.events)
        if not timeline.events:
            raise SessionError(f"event log is empty: {session.paths.events}")
        last = timeline.events[-1]
        session._last_board = last.settled.copy()
        session._event_count = len(timeline.events)
        session._next_event = max(
            event.number for event in timeline.events
        ) + 1
        if session.paths.memory.is_file():
            session.memory = LayeredMemory.load(session.paths.memory)
        else:
            session.memory.current_level = last.level
            session.checkpoint()
        return session

    def start(
        self,
        board: Any,
        *,
        level: int = 1,
        state: str = "PLAYING",
    ) -> int:
        if self.paths.events.exists() and self.paths.events.stat().st_size:
            raise SessionError(
                f"session already has events: {self.paths.events}"
            )
        grid = np.asarray(board)
        if grid.ndim != 2 or grid.size == 0:
            raise SessionError("initial board must be a non-empty 2-D grid")
        event = {
            "id": 0,
            "type": "initial",
            "action_display": "RESET",
            "level": int(level),
            "state": str(state),
            "board": grid.astype(int).tolist(),
            "board_sha256": _board_hash(grid),
        }
        self._append(event)
        self._next_event = 1
        self._event_count = 1
        self._last_board = grid
        self.memory.current_level = max(1, int(level))
        self.checkpoint()
        return 0

    def _append(self, event: dict[str, Any]) -> None:
        with self.paths.events.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
            handle.flush()

    def _record_result(self, result: StepResult) -> None:
        if result.transition is None:
            event_id = self._next_event
            self._next_event += 1
            self._append(
                {
                    "id": event_id,
                    "type": "error",
                    "action_name": result.step.action,
                    "prediction": result.step.prediction,
                    "error": result.error,
                    "hypothesis_id": result.step.hypothesis_id,
                    "board": (
                        self._last_board.astype(int).tolist()
                        if self._last_board is not None
                        else None
                    ),
                }
            )
            self._event_count += 1
            self.checkpoint()
            return
        transition = result.transition
        event_id = self._next_event
        self._next_event += 1
        event = {
            "id": event_id,
            "type": "action",
            "action_name": result.step.action,
            "action_display": result.step.action,
            "level": int(transition.level_after),
            "level_after": int(transition.level_after),
            "state": str(transition.state_after),
            "state_after": str(transition.state_after),
            "board": np.asarray(transition.after).astype(int).tolist(),
            "board_sha256": _board_hash(transition.after),
            "previous_board_sha256": _board_hash(transition.before),
            "board_changed": not np.array_equal(
                np.asarray(transition.before),
                np.asarray(transition.after),
            ),
            "level_completed": (
                int(transition.level_after) > int(transition.level_before)
            ),
            "prediction": result.step.prediction,
            "prediction_ok": result.ok,
            "because": result.step.because,
            "hypothesis_id": result.step.hypothesis_id,
            "grades": [
                {
                    "kind": grade.claim.kind,
                    "text": grade.claim.text,
                    "ok": grade.ok,
                    "actual": grade.actual,
                }
                for grade in result.grades
            ],
        }
        self._append(event)
        self._event_count += 1
        evidence_id = f"e{event_id}"
        if result.step.hypothesis_id:
            self.memory.record_hypothesis_evidence(
                result.step.hypothesis_id,
                evidence_id,
                supports=result.ok,
            )
        if int(transition.level_after) > int(transition.level_before):
            self.memory.on_level_change(int(transition.level_after))
        self._last_board = np.asarray(transition.after)
        self.checkpoint()

    def execute(
        self,
        steps: Sequence[Step],
        execute_action: Callable[[str], Transition],
    ) -> PlanResult:
        if self._last_board is None:
            raise SessionError("call start() before executing actions")

        def checked_execute(action: str) -> Transition:
            transition = execute_action(action)
            if not np.array_equal(
                np.asarray(transition.before),
                self._last_board,
            ):
                raise SessionError(
                    "transition.before does not match the session's last board"
                )
            if transition.action and transition.action != action:
                raise SessionError(
                    f"transition action {transition.action!r} does not match {action!r}"
                )
            return transition

        result = execute_plan(
            steps,
            checked_execute,
            on_result=self._record_result,
        )
        return result

    def inspect(self, event: int | str | None = None) -> dict[str, Any]:
        from .evidence import EventTimeline

        timeline = EventTimeline.from_path(self.paths.events)
        return timeline.inspect(event)

    def checkpoint(self) -> None:
        self.memory.save(self.paths.memory)
        self.paths.report.write_text(
            self.memory.render_markdown(),
            encoding="utf-8",
        )

    def status(self) -> dict[str, Any]:
        return {
            "game_id": self.game_id,
            "root": str(self.paths.root),
            "events": self._event_count,
            "current_level": self.memory.current_level,
            "last_board_sha256": (
                _board_hash(self._last_board)
                if self._last_board is not None
                else None
            ),
            "memory": str(self.paths.memory),
            "report": str(self.paths.report),
        }
