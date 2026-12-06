"""Pure-NumPy counterfactual direction advisor for ARC-AGI-3 ToolAgent."""

from __future__ import annotations

import collections
import functools
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np


PRIMITIVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
ACTION_TO_ID = {"UP": 1, "DOWN": 2, "LEFT": 3, "RIGHT": 4, "SPACE": 5}
ENGINE_TO_MODEL_ACTION = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "SPACE",
}
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
FEATURE_NAMES = (
    "action_1_up",
    "action_2_down",
    "action_3_left",
    "action_4_right",
    "action_5_interact",
    "recent_action_count",
    "recent_same_fraction",
    "recent_unique_actions",
    "last_same",
    "last_inverse",
    "foreground_ratio",
    "color_count",
    "foreground_color_count",
    "foreground_spread",
)
_ADVICE_RE = re.compile(
    r"Local counterfactual direction prior[^\n]*",
    re.IGNORECASE,
)


def _normalize_action(value: Any) -> str:
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        return ENGINE_TO_MODEL_ACTION.get(name, name)
    text = " ".join(str(value or "").split()).upper()
    return ENGINE_TO_MODEL_ACTION.get(text, text)


def _value(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _board(text: Any) -> tuple[str, ...]:
    if not isinstance(text, str) or not text:
        return ()
    return tuple(text.splitlines())


def _result_flag(result: Any, name: str) -> bool:
    return bool(_value(result, name, False))


def _effect(before: Any, after: Any, result: Any, action: str) -> str:
    for flag in ("run_complete", "done", "level_completed", "game_over"):
        if _result_flag(result, flag):
            return flag
    if action == "RESET":
        return "reset"
    if _value(result, "board_changed", None) is False:
        return "noop"
    before_board = _board(_value(before, "ascii", ""))
    after_board = _board(_value(after, "ascii", ""))
    if before_board and before_board == after_board:
        return "noop"
    if _value(result, "gameplay_changed", None) is False:
        return "noop"
    return "gameplay_change"


def _recent_effects(entries: list[Any], window: int = 9) -> tuple[list[str], str]:
    entries = list(entries or [])[-max(2, int(window)) :]
    evidence: list[str] = []
    last_effect = ""
    for index in range(1, len(entries)):
        action = _normalize_action(_value(entries[index], "action", ""))
        if not action:
            continue
        last_effect = _effect(
            _value(entries[index - 1], "frame", None),
            _value(entries[index], "frame", None),
            _value(entries[index], "result", None),
            action,
        )
        evidence.append(f"{action}={last_effect}")
    return evidence, last_effect


def _recent_actions(entries: list[Any], window: int = 12) -> list[str]:
    actions = [
        _normalize_action(_value(entry, "action", ""))
        for entry in list(entries or [])[-max(1, int(window)) :]
    ]
    return [action for action in actions if action]


def _visual_repeat(entries: list[Any], current_frame: Any) -> bool:
    current = _board(_value(current_frame, "ascii", ""))
    if not current:
        return False
    prior = [
        _board(_value(entry, "frame", None))
        for entry in list(entries or [])[:-1][-16:]
    ]
    return sum(board == current for board in prior if board) >= 1


def _numeric_board(text: str) -> np.ndarray:
    rows = []
    for row in str(text or "").splitlines():
        values = []
        for char in row:
            if char not in COLOR_CHARS:
                raise ValueError(f"unknown runtime color symbol: {char!r}")
            values.append(COLOR_CHARS.index(char))
        rows.append(values)
    return np.asarray(rows, dtype=np.int16)


def _features(
    board: np.ndarray,
    action_id: int,
    recent_action_ids: list[int],
) -> list[float]:
    values = np.asarray(board, dtype=np.int16)
    colors, counts = np.unique(values, return_counts=True)
    background = int(colors[int(np.argmax(counts))])
    height, width = values.shape
    interior_board = values[2:-2, 2:-2] if height > 4 and width > 4 else values
    interior = interior_board != background
    rows, cols = np.nonzero(interior)
    history = [
        value
        for value in recent_action_ids
        if 1 <= int(value) <= 5
    ]
    same = history.count(int(action_id))
    last = history[-1] if history else None
    inverse = (
        last is not None
        and {last, int(action_id)} in ({1, 2}, {3, 4})
    )
    spread = (
        float(np.std(rows) + np.std(cols))
        if len(rows)
        else 0.0
    )
    return [
        *[float(action_id == value) for value in range(1, 6)],
        len(history) / 16.0,
        same / max(1, len(history)),
        len(set(history)) / 5.0,
        float(last == action_id),
        float(inverse),
        float(interior.mean()) if interior.size else 0.0,
        float(len(colors)) / 16.0,
        len(
            {
                int(value)
                for value in interior_board.flat
                if int(value) != background
            }
        )
        / 16.0,
        spread / 64.0,
    ]


class TreeDirectionAdvisor:
    """Lazy, bounded, fail-open pure-NumPy top-two action ranker."""

    def __init__(
        self,
        model_path: str,
        *,
        max_calls_per_game: int = 6,
        max_calls_per_level: int = 2,
        min_interval_seconds: float = 12.0,
        min_margin: float = 0.1,
        skip_mouse_repeat: bool = False,
        prefer_non_space_second: bool = False,
        cache_size: int = 128,
    ) -> None:
        self.model_path = Path(model_path)
        self.max_calls_per_game = max(1, int(max_calls_per_game))
        self.max_calls_per_level = max(1, int(max_calls_per_level))
        self.min_interval_seconds = max(0.0, float(min_interval_seconds))
        self.min_margin = max(0.0, min(1.0, float(min_margin)))
        self.skip_mouse_repeat = bool(skip_mouse_repeat)
        self.prefer_non_space_second = bool(prefer_non_space_second)
        self.cache_size = max(1, int(cache_size))
        self._cache: collections.OrderedDict[str, tuple[str, ...]] = (
            collections.OrderedDict()
        )
        self._lock = threading.RLock()
        self._model = None
        self._load_error: str | None = None
        self._last_call: dict[str, float] = {}
        self._calls: dict[str, int] = {}
        self._level_calls: dict[tuple[str, int], int] = {}
        self._metrics_root = Path(
            os.environ.get(
                "ARC3_TREE_ADVISOR_METRICS_ROOT",
                "/kaggle/working/tree_direction_advisor",
            )
        )
        self._status_path = Path(
            os.environ.get(
                "ARC3_TREE_ADVISOR_STATUS_PATH",
                "/kaggle/working/tree_direction_advisor_status.json",
            )
        )
        self._status = {
            "enabled": True,
            "model_path": str(self.model_path),
            "min_margin": self.min_margin,
            "skip_mouse_repeat": self.skip_mouse_repeat,
            "prefer_non_space_second": self.prefer_non_space_second,
            "loaded": False,
            "load_error": None,
            "advise_calls": 0,
            "triggers": 0,
            "history_noop_seen": 0,
            "summary_board_changed_false": 0,
            "summary_gameplay_changed_false": 0,
            "visual_repeat_seen": 0,
            "cache_hits": 0,
            "confidence_rejected": 0,
            "modality_skipped": 0,
            "space_reordered": 0,
            "evidence_rejected": 0,
            "inferences": 0,
            "injected": 0,
            "refused": 0,
            "errors": 0,
        }
        self._write_status()

    def _write_status(self) -> None:
        try:
            self._status_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._status_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(self._status, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            temporary.replace(self._status_path)
        except OSError:
            pass

    def _log(self, game: str, payload: dict[str, Any]) -> None:
        try:
            safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", game or "unknown")[:96]
            path = self._metrics_root / f"{safe}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.open("a", encoding="utf-8").write(
                json.dumps(payload, sort_keys=True) + "\n"
            )
        except OSError:
            pass

    def _load(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False
        try:
            payload = json.loads(self.model_path.read_text(encoding="utf-8"))
            if tuple(payload.get("feature_names") or ()) != FEATURE_NAMES:
                raise ValueError("tree model feature schema changed")
            trees = payload.get("trees")
            if not isinstance(trees, list) or not trees:
                raise ValueError("tree model contains no trees")
            self._model = trees
            self._status["loaded"] = True
            self._write_status()
            return True
        except Exception as exc:
            self._load_error = f"{type(exc).__name__}: {exc}"[:500]
            self._status["load_error"] = self._load_error
            self._write_status()
            return False

    def _predict(self, rows: list[list[float]]) -> list[float]:
        assert self._model is not None
        values = np.asarray(rows, dtype=float)
        result = np.zeros(len(values), dtype=float)
        for tree in self._model:
            left = tree["children_left"]
            right = tree["children_right"]
            feature = tree["feature"]
            threshold = tree["threshold"]
            positive = tree["positive"]
            for row_index, row in enumerate(values):
                node = 0
                while feature[node] != -2:
                    if row[feature[node]] <= threshold[node]:
                        node = left[node]
                    else:
                        node = right[node]
                result[row_index] += positive[node]
        return (result / len(self._model)).tolist()

    def advise(
        self,
        *,
        game: str,
        current_frame: Any,
        entries: list[Any],
        valid_actions: list[Any],
        previous_step_summary: Any = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        normalized_valid = sorted(
            {
                _normalize_action(item)
                for item in (valid_actions or [])
                if _normalize_action(item) in PRIMITIVE_ORDER
            },
            key=PRIMITIVE_ORDER.index,
        )
        evidence, last_effect = _recent_effects(entries)
        evidence_effects: dict[str, set[str]] = {}
        for item in evidence:
            action_name, separator, effect_name = item.partition("=")
            if separator:
                evidence_effects.setdefault(action_name, set()).add(effect_name)
        summary_board_false = (
            _value(previous_step_summary, "board_changed", None) is False
        )
        summary_gameplay_false = (
            _value(previous_step_summary, "gameplay_changed", None) is False
        )
        history_actions = _recent_actions(entries)
        last_action = history_actions[-1] if history_actions else ""
        with self._lock:
            self._status["advise_calls"] += 1
            if summary_board_false:
                self._status["summary_board_changed_false"] += 1
            if summary_gameplay_false:
                self._status["summary_gameplay_changed_false"] += 1
            if last_effect == "noop":
                self._status["history_noop_seen"] += 1
        if summary_board_false or summary_gameplay_false:
            last_effect = "noop"
        repeated = _visual_repeat(entries, current_frame)
        if repeated:
            with self._lock:
                self._status["visual_repeat_seen"] += 1
        if (
            self.skip_mouse_repeat
            and last_action.startswith("MOUSE")
            and (last_effect == "noop" or repeated)
        ):
            with self._lock:
                self._status["modality_skipped"] += 1
            return {"status": "modality_skipped"}
        if (last_effect != "noop" and not repeated) or len(normalized_valid) < 2:
            return {"status": "not_triggered"}
        level = int(_value(current_frame, "level", 1) or 1)
        with self._lock:
            self._status["triggers"] += 1
            if self._calls.get(game, 0) >= self.max_calls_per_game:
                self._status["refused"] += 1
                return {"status": "game_budget"}
            if self._level_calls.get((game, level), 0) >= self.max_calls_per_level:
                self._status["refused"] += 1
                return {"status": "level_budget"}
            if started - self._last_call.get(game, 0.0) < self.min_interval_seconds:
                self._status["refused"] += 1
                return {"status": "cooldown"}
            key = json.dumps(
                [
                    level,
                    _board(_value(current_frame, "ascii", "")),
                    last_action,
                    evidence,
                ],
                separators=(",", ":"),
            )
            if key in self._cache:
                candidates = self._cache.pop(key)
                self._cache[key] = candidates
                self._status["cache_hits"] += 1
                self._status["injected"] += 1
                return {"status": "cached", "actions": list(candidates)}
            if not self._load():
                return {"status": "load_error", "error": self._load_error}
            self._last_call[game] = started
            self._calls[game] = self._calls.get(game, 0) + 1
            self._level_calls[(game, level)] = (
                self._level_calls.get((game, level), 0) + 1
            )
            self._status["inferences"] += 1
            try:
                board = _numeric_board(
                    str(_value(current_frame, "ascii", "") or "")
                )
                history_ids = [
                    ACTION_TO_ID[action]
                    for action in history_actions
                    if action in ACTION_TO_ID
                ]
                probabilities = self._predict(
                    [
                        _features(
                            board,
                            ACTION_TO_ID[action],
                            history_ids,
                        )
                        for action in normalized_valid
                    ]
                )
                scores = dict(zip(normalized_valid, probabilities))
                ranked = sorted(
                    normalized_valid,
                    key=lambda action: (
                        -scores[action],
                        normalized_valid.index(action),
                    ),
                )
                margin = (
                    scores[ranked[0]] - scores[ranked[1]]
                    if len(ranked) > 1
                    else 1.0
                )
            except Exception as exc:
                self._status["errors"] += 1
                self._status["load_error"] = f"{type(exc).__name__}: {exc}"[:500]
                self._write_status()
                return {"status": "error"}
            safe = [
                action
                for action in ranked
                if action != last_action
                and not (
                    evidence_effects.get(action, set())
                    & {"noop", "game_over"}
                )
            ][:2]
            if (
                self.prefer_non_space_second
                and len(safe) > 1
                and safe[0] == "SPACE"
                and safe[1] != "SPACE"
            ):
                safe[0], safe[1] = safe[1], safe[0]
                self._status["space_reordered"] += 1
            confidence_blocked = margin < self.min_margin
            accepted = bool(safe) and not confidence_blocked
            if accepted:
                candidates = tuple(safe)
                self._cache[key] = candidates
                while len(self._cache) > self.cache_size:
                    self._cache.popitem(last=False)
                self._status["injected"] += 1
            else:
                candidates = ()
                self._status["refused"] += 1
                if confidence_blocked:
                    self._status["confidence_rejected"] += 1
                if not safe:
                    self._status["evidence_rejected"] += 1
            self._write_status()
            self._log(
                game,
                {
                    "timestamp": time.time(),
                    "status": "accepted" if accepted else "refused",
                    "level": level,
                    "last_action": last_action,
                    "last_effect": last_effect,
                    "visual_repeat": repeated,
                    "evidence": evidence,
                    "ranked": ranked,
                    "probabilities": scores,
                    "candidates": list(candidates),
                    "margin": margin,
                    "confidence_blocked": confidence_blocked,
                    "latency_seconds": time.monotonic() - started,
                },
            )
            return {
                "status": "accepted" if accepted else "refused",
                "actions": list(candidates),
                "margin": margin,
            }


def _game_key(agent: Any, state_path: Any = None) -> str:
    game = getattr(agent, "game_id", None)
    if game:
        return str(game)
    if state_path is not None:
        return Path(state_path).parent.name
    return "unknown"


def install(model_path: str, **options: Any) -> dict[str, Any]:
    """Install one tree-ranker wrapper on the current ToolAgent class."""
    import inference.agent.tool_agent as agent

    if getattr(agent, "_arc3_tree_advisor_installed", False):
        return {"installed": True, "already_installed": True}
    advisor = TreeDirectionAdvisor(model_path, **options)
    original_prompt = agent.ToolAgent._build_user_prompt
    original_session = agent.ToolAgent._ensure_session

    @functools.wraps(original_session)
    def ensure_session(self, state_path):
        result = original_session(self, state_path)
        self._arc3_tree_game = _game_key(self, state_path)
        return result

    @functools.wraps(original_prompt)
    def prompt_with_advisor(
        self,
        action_num,
        *,
        valid_actions=None,
        current_frame=None,
        history_entries=None,
        previous_step_summary=None,
    ):
        prompt = original_prompt(
            self,
            action_num,
            valid_actions=valid_actions,
            current_frame=current_frame,
            history_entries=history_entries,
            previous_step_summary=previous_step_summary,
        )
        game = getattr(self, "_arc3_tree_game", _game_key(self))
        advice = advisor.advise(
            game=game,
            current_frame=current_frame,
            entries=list(history_entries or []),
            valid_actions=list(valid_actions or []),
            previous_step_summary=previous_step_summary,
        )
        if advice.get("status") not in {"accepted", "cached"}:
            return prompt
        actions = tuple(
            action
            for action in advice.get("actions", [])
            if action in PRIMITIVE_ORDER
        )
        if not actions:
            return prompt
        ordered = ", then ".join(actions)
        line = (
            "Local counterfactual direction prior (low-frequency private prior; "
            f"may be wrong): prefer {ordered}. Ignore it if stronger observed "
            "evidence points elsewhere."
        )
        prompt = _ADVICE_RE.sub("", prompt).rstrip()
        marker = "\nOnly tool: `python`."
        if marker in prompt:
            return prompt.replace(marker, "\n" + line + marker, 1)
        return prompt + "\n" + line

    agent.ToolAgent._ensure_session = ensure_session
    agent.ToolAgent._build_user_prompt = prompt_with_advisor
    original_init = agent.ToolAgent.__init__

    @functools.wraps(original_init)
    def init_with_advisor(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self._arc3_tree_game = _game_key(self)
        self._build_user_prompt = prompt_with_advisor.__get__(self, type(self))

    agent.ToolAgent.__init__ = init_with_advisor
    agent._arc3_tree_advisor_installed = True
    agent._arc3_tree_advisor = advisor
    return {
        "installed": True,
        "model_path": str(model_path),
        "trigger": "observed_noop_or_visible_state_repeat",
        "read_only": True,
        "max_calls_per_game": advisor.max_calls_per_game,
        "max_calls_per_level": advisor.max_calls_per_level,
        "min_interval_seconds": advisor.min_interval_seconds,
        "min_margin": advisor.min_margin,
        "skip_mouse_repeat": advisor.skip_mouse_repeat,
        "prefer_non_space_second": advisor.prefer_non_space_second,
    }
