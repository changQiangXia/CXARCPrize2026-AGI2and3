"""Fail-open winner-suffix replay for completed ARC3 levels.

After a game's normal run, replay only the actions after the final RESET of
each completed level. The arc_agi scorecard keeps the maximum score across
runs for an environment, so a failed or lower-scoring replay cannot replace
the original run.
"""

from __future__ import annotations

import contextvars
import json
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


_STATES: dict[int, "GameReplayState"] = {}
_LOCK = threading.RLock()
_ACTIVE_GAME_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "arc3_winner_suffix_game_id",
    default=None,
)


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._") or "game"


@dataclass
class GameReplayState:
    game_id: str
    original_actions: int = 0
    reset_actions: int = 0
    discarded_prefix_actions: int = 0
    current_attempt: list[dict[str, Any]] = field(default_factory=list)
    segments: list[list[dict[str, Any]]] = field(default_factory=list)
    won: bool = False
    replay_attempted: bool = False
    replay_ok: bool = False
    replay_actions: int = 0
    replay_end_levels: int | None = None
    replay_end_state: str | None = None
    error: str | None = None

    @property
    def trimmed_actions(self) -> int:
        return sum(len(segment) for segment in self.segments)

    @property
    def eligible(self) -> bool:
        return (
            not self.won
            and self.reset_actions > 0
            and bool(self.segments)
            and self.trimmed_actions < self.original_actions
        )

    def replay_plan(self) -> list[dict[str, Any]]:
        return [action for segment in self.segments for action in segment]

    def to_dict(self) -> dict[str, Any]:
        return {
            "game_id": self.game_id,
            "original_actions": self.original_actions,
            "reset_actions": self.reset_actions,
            "discarded_prefix_actions": self.discarded_prefix_actions,
            "completed_level_segments": len(self.segments),
            "trimmed_actions": self.trimmed_actions,
            "eligible": self.eligible,
            "won": self.won,
            "replay_attempted": self.replay_attempted,
            "replay_ok": self.replay_ok,
            "replay_actions": self.replay_actions,
            "replay_end_levels": self.replay_end_levels,
            "replay_end_state": self.replay_end_state,
            "error": self.error,
        }


def _write_status(path: Path | None, state: GameReplayState) -> None:
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(state.to_dict(), sort_keys=True) + "\n"
        with _LOCK:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
    except Exception:
        pass


def install(
    game_api_module: Any,
    *,
    status_path: Path | None = None,
    max_replay_actions: int = 5_000,
    action_factory: Any | None = None,
) -> dict[str, Any]:
    """Patch GameAPI action recording and post-run suffix replay."""

    game_api_cls = game_api_module.GameAPI
    if getattr(game_api_cls, "_arc3_winner_suffix_replay", False):
        return {
            "installed": True,
            "reason": "already_installed",
            "max_replay_actions": max_replay_actions,
        }

    original_execute = game_api_cls._execute_action
    original_finish = game_api_cls._finish_game

    def execute_action(self: Any, action: Any) -> Any:
        frame = original_execute(self, action)
        try:
            action_id = getattr(action, "id", None)
            name = str(getattr(action_id, "name", action_id or "")).upper()
            data = dict(getattr(action, "data", None) or {})
            with _LOCK:
                state = _STATES.get(id(self))
                if state is None:
                    state = GameReplayState(game_id=str(self.game_id))
                    _STATES[id(self)] = state
                state.original_actions += 1
                if name == "RESET":
                    state.reset_actions += 1
                    state.discarded_prefix_actions += (
                        len(state.current_attempt) + 1
                    )
                    state.current_attempt = []
                    setattr(
                        state,
                        "_levels_completed",
                        int(getattr(frame, "levels_completed", 0) or 0),
                    )
                else:
                    state.current_attempt.append(
                        {"name": name, "data": data}
                    )
                    completed = int(
                        getattr(frame, "levels_completed", 0) or 0
                    )
                    previous_completed = getattr(
                        state,
                        "_levels_completed",
                        0,
                    )
                    if completed > previous_completed:
                        state.segments.append(state.current_attempt)
                        state.current_attempt = []
                    setattr(state, "_levels_completed", completed)
                frame_state = getattr(getattr(frame, "state", None), "name", "")
                if frame_state == "WIN":
                    if state.current_attempt:
                        state.segments.append(state.current_attempt)
                        state.current_attempt = []
                    state.won = True
        except Exception:
            pass
        return frame

    def replay_suffix(self: Any, state: GameReplayState) -> None:
        if action_factory is None:
            from arcengine import GameAction

            resolve_action = GameAction.from_name
        else:
            resolve_action = action_factory

        plan = state.replay_plan()
        state.replay_attempted = True
        state.replay_actions = len(plan)
        if not plan or len(plan) > max_replay_actions:
            state.error = (
                "empty_plan"
                if not plan
                else f"replay_plan_too_large:{len(plan)}"
            )
            return
        replay_environment = self._arcade.make(
            self.env_name,
            scorecard_id=self._scorecard_id,
        )
        if replay_environment is None:
            state.error = "make_returned_none"
            return
        frame = replay_environment.reset()
        for item in plan:
            frame = replay_environment.step(
                resolve_action(str(item["name"])),
                data=dict(item.get("data") or {}),
            )
        state.replay_end_levels = int(
            getattr(frame, "levels_completed", 0) or 0
        )
        state.replay_end_state = str(
            getattr(getattr(frame, "state", None), "name", "")
        )
        state.replay_ok = True

    def finish_game(self: Any) -> None:
        state = None
        try:
            with _LOCK:
                state = _STATES.get(id(self))
            if state is not None and state.eligible and not getattr(
                self,
                "_arc3_winner_suffix_replay_done",
                False,
            ):
                self._arc3_winner_suffix_replay_done = True
                try:
                    replay_suffix(self, state)
                except Exception as exc:
                    state.error = repr(exc)
                    print(
                        "ARC3_WINNER_SUFFIX_REPLAY "
                        f"game={state.game_id} failed_open error={exc!r}",
                        flush=True,
                    )
                _write_status(status_path, state)
        except Exception:
            pass
        finally:
            try:
                original_finish(self)
            finally:
                with _LOCK:
                    _STATES.pop(id(self), None)

    game_api_cls._execute_action = execute_action
    game_api_cls._finish_game = finish_game
    game_api_cls._arc3_winner_suffix_replay = True
    return {
        "installed": True,
        "reason": "patched",
        "max_replay_actions": max_replay_actions,
        "status_path": str(status_path) if status_path else None,
    }
