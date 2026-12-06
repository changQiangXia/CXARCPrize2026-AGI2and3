"""Runtime guards for ARC3 action selection and first-action coverage."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from collections import OrderedDict, deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class RuntimePostprocessError(RuntimeError):
    """A model action was rejected by a reversible runtime guard."""


MOUSE_SIGNATURE_RE = re.compile(
    r"^(?:MOUSE|CLICK)\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$",
    re.IGNORECASE,
)

_ATOMIC_FILE_LOCKS: dict[str, threading.Lock] = {}
_ATOMIC_FILE_LOCKS_GUARD = threading.Lock()


def _atomic_write_text(destination: Path, text: str) -> None:
    destination = Path(destination)
    key = str(destination.absolute())
    with _ATOMIC_FILE_LOCKS_GUARD:
        lock = _ATOMIC_FILE_LOCKS.setdefault(key, threading.Lock())
    with lock:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(
            f".{destination.name}.{os.getpid()}."
            f"{threading.get_ident()}.tmp"
        )
        try:
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)


def install_sandbox_process_cleanup() -> dict[str, Any]:
    """Close sandbox subprocess pipes after each completed tool call."""

    from inference.agent import python_tool_sandbox as sandbox

    if getattr(sandbox, "_arc3_closing_popen_installed", False):
        return {"installed": True, "reason": "already_installed"}
    real_module = sandbox.subprocess

    class ClosingPopen(real_module.Popen):
        def wait(self, *args: Any, **kwargs: Any):
            try:
                return super().wait(*args, **kwargs)
            finally:
                for pipe in (
                    getattr(self, "stdin", None),
                    getattr(self, "stdout", None),
                    getattr(self, "stderr", None),
                ):
                    if pipe is None:
                        continue
                    try:
                        pipe.close()
                    except (OSError, ValueError):
                        pass

    class SandboxSubprocessProxy:
        Popen = ClosingPopen

        def __getattr__(self, name: str) -> Any:
            return getattr(real_module, name)

    sandbox.subprocess = SandboxSubprocessProxy()
    sandbox._arc3_closing_popen_installed = True
    return {"installed": True, "reason": "patched"}


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() not in {"0", "false", "off", "no"}


def _as_int(value: Any, default: int, minimum: int) -> int:
    try:
        return max(minimum, int(value))
    except (TypeError, ValueError):
        return max(minimum, int(default))


def _as_float(value: Any, default: float, minimum: float = 0.0) -> float:
    try:
        return max(minimum, float(value))
    except (TypeError, ValueError):
        return max(minimum, float(default))


def _as_phase_key_mode(value: Any) -> str:
    mode = str(value or "context").strip().lower()
    return mode if mode in {"context", "action_phase"} else "context"


@dataclass(frozen=True)
class RuntimeConfig:
    enabled: bool = True
    immediate_repeat_latch: bool = True
    phase_failure_guard: bool = False
    phase_failure_hints: bool = False
    phase_failure_history: int = 3
    phase_failure_max_keys: int = 128
    phase_failure_hint_limit: int = 2
    phase_failure_key_mode: str = "context"
    phase_failure_phase_period: int = 4
    first_action_deadline_seconds: float = 1_800.0
    max_no_action_turns: int = 2
    first_action_guard: bool = True

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "RuntimeConfig":
        env = os.environ if environ is None else environ
        return cls(
            enabled=_as_bool(env.get("ARC3_RUNTIME_POSTPROCESS"), True),
            immediate_repeat_latch=_as_bool(
                env.get("ARC3_IMMEDIATE_REPEAT_LATCH"),
                True,
            ),
            phase_failure_guard=_as_bool(
                env.get("ARC3_PHASE_FAILURE_GUARD"),
                False,
            ),
            phase_failure_hints=_as_bool(
                env.get("ARC3_PHASE_FAILURE_HINTS"),
                False,
            ),
            phase_failure_history=_as_int(
                env.get("ARC3_PHASE_FAILURE_HISTORY"),
                3,
                1,
            ),
            phase_failure_max_keys=_as_int(
                env.get("ARC3_PHASE_FAILURE_MAX_KEYS"),
                128,
                1,
            ),
            phase_failure_hint_limit=_as_int(
                env.get("ARC3_PHASE_FAILURE_HINT_LIMIT"),
                2,
                1,
            ),
            phase_failure_key_mode=_as_phase_key_mode(
                env.get("ARC3_PHASE_FAILURE_KEY_MODE")
            ),
            phase_failure_phase_period=_as_int(
                env.get("ARC3_PHASE_FAILURE_PHASE_PERIOD"),
                4,
                2,
            ),
            first_action_deadline_seconds=_as_float(
                env.get("ARC3_FIRST_ACTION_DEADLINE_SECONDS"),
                1_800.0,
                1.0,
            ),
            max_no_action_turns=_as_int(
                env.get("ARC3_MAX_NO_ACTION_TURNS"),
                2,
                1,
            ),
            first_action_guard=_as_bool(
                env.get("ARC3_FIRST_ACTION_GUARD"),
                True,
            ),
        )


def action_signature(value: Any) -> str:
    if isinstance(value, dict):
        name = model_action_name(
            value.get("action") or value.get("name") or ""
        )
        row = value.get("row")
        col = value.get("col")
        if row is not None or col is not None:
            return f"{name}({row},{col})"
        return name
    text = " ".join(str(value or "").split()).upper()
    mouse = MOUSE_SIGNATURE_RE.fullmatch(text)
    if mouse:
        return f"MOUSE({int(mouse.group(1))},{int(mouse.group(2))})"
    return model_action_name(text)


ENGINE_TO_MODEL_ACTION = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "INTERACT",
    "ACTION6": "MOUSE",
    "ACTION7": "UNDO",
    "SPACE": "INTERACT",
}


def model_action_name(value: Any) -> str:
    raw = str(value or "").strip().upper()
    return ENGINE_TO_MODEL_ACTION.get(raw, raw)


def action_family(value: Any) -> str:
    return model_action_name(value).split("(", 1)[0]


def interior_state_key(value: Any) -> str:
    """Hash the two-cell-inset board so border HUD ticks do not split keys."""

    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, list) or len(value) < 5:
        return "empty"
    width = min(
        (len(row) for row in value if isinstance(row, list)),
        default=0,
    )
    if width < 5:
        return "empty"
    cells = bytes(
        int(value[row][col]) % 256
        for row in range(2, len(value) - 2)
        for col in range(2, width - 2)
    )
    return hashlib.blake2b(cells, digest_size=12).hexdigest()


def phase_failure_key(
    grid: Any,
    level: int,
    signature: str,
    history: tuple[tuple[str, str], ...],
    *,
    phase: int | None = None,
) -> tuple[Any, ...]:
    phase_component: Any = (
        tuple(history)
        if phase is None
        else ("action_step", int(phase))
    )
    return (
        int(level),
        interior_state_key(grid),
        action_signature(signature),
        phase_component,
    )


@dataclass
class RuntimeMetrics:
    repeat_guard_blocks: int = 0
    repeat_guard_overrides: int = 0
    repeat_guard_clears: int = 0
    phase_failure_records: int = 0
    phase_failure_blocks: int = 0
    phase_failure_overrides: int = 0
    phase_failure_invalidations: int = 0
    phase_failure_successful_overrides: int = 0
    phase_failure_witness_hints: int = 0
    phase_failure_fallback_hints: int = 0
    phase_failure_evictions: int = 0
    first_action_fallbacks: int = 0
    first_action_failures: int = 0
    no_action_turns: int = 0
    last_effect: str | None = None
    last_blocked_action: str | None = None


class RuntimeController:
    """Small state machine around one agent/session."""

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config
        self.metrics = RuntimeMetrics()
        self.latched_action: str | None = None
        self.override_armed = False
        self.last_level = 1
        self.last_action_num = 0
        self.level_start_action_num = 0
        self.phase_history: deque[tuple[str, str]] = deque(
            maxlen=config.phase_failure_history
        )
        self.phase_failures: OrderedDict[
            tuple[Any, ...],
            int,
        ] = OrderedDict()
        self.phase_successes: OrderedDict[
            tuple[Any, ...],
            int,
        ] = OrderedDict()
        self.phase_override_key: tuple[Any, ...] | None = None
        self.pending_phase_key: tuple[Any, ...] | None = None

    def _summary_effect(self, summary: dict[str, Any] | None) -> str | None:
        summary = summary or {}
        try:
            executed = int(summary.get("executed_count") or 0)
        except (TypeError, ValueError):
            executed = 0
        if not executed:
            return None
        if summary.get("level_transition") or summary.get("level_completed"):
            return "level_completed"
        if summary.get("gameplay_changed") is True:
            return "gameplay_change"
        if summary.get("board_changed") is True:
            return "hud_only"
        return "noop"

    def _current_level_step(self) -> int:
        return max(
            0,
            self.last_action_num - self.level_start_action_num,
        ) + 1

    def _phase_key(
        self,
        grid: Any,
        signature: str,
    ) -> tuple[Any, ...]:
        phase = None
        if self.config.phase_failure_key_mode == "action_phase":
            phase = (
                self._current_level_step()
                % self.config.phase_failure_phase_period
            )
        return phase_failure_key(
            grid,
            self.last_level,
            signature,
            tuple(self.phase_history),
            phase=phase,
        )

    def _clear_phase_failures(self) -> None:
        self.phase_history.clear()
        self.phase_failures.clear()
        self.phase_successes.clear()
        self.phase_override_key = None
        self.pending_phase_key = None

    def _remember_phase_outcome(
        self,
        signature: str,
        effect: str,
    ) -> None:
        if not self.config.phase_failure_guard:
            self.pending_phase_key = None
            return
        key = self.pending_phase_key
        self.pending_phase_key = None
        if key is not None:
            if effect in {"noop", "hud_only"}:
                if key in self.phase_failures:
                    self.phase_failures[key] += 1
                else:
                    self.phase_failures[key] = 1
                    self.metrics.phase_failure_records += 1
                self.phase_failures.move_to_end(key)
                while (
                    len(self.phase_failures)
                    > self.config.phase_failure_max_keys
                ):
                    self.phase_failures.popitem(last=False)
                    self.metrics.phase_failure_evictions += 1
            elif effect in {"gameplay_change", "level_completed"}:
                if self.phase_failures.pop(key, None) is not None:
                    self.metrics.phase_failure_invalidations += 1
                    self.metrics.phase_failure_successful_overrides += 1
                if self.config.phase_failure_hints:
                    if key in self.phase_successes:
                        self.phase_successes[key] += 1
                    else:
                        self.phase_successes[key] = 1
                    self.phase_successes.move_to_end(key)
                    while (
                        len(self.phase_successes)
                        > self.config.phase_failure_max_keys
                    ):
                        self.phase_successes.popitem(last=False)
                if self.phase_override_key == key:
                    self.phase_override_key = None
        self.phase_history.append((signature, effect))

    def observe_summary(self, summary: dict[str, Any] | None) -> None:
        summary = summary or {}
        try:
            level = int(summary.get("level") or self.last_level)
        except (TypeError, ValueError):
            level = self.last_level
        try:
            action_num = int(
                summary.get("end_action_num")
                or summary.get("action_num")
                or self.last_action_num
            )
        except (TypeError, ValueError):
            action_num = self.last_action_num
        level_changed = level != self.last_level
        action_changed = action_num != self.last_action_num
        self.last_level = level
        self.last_action_num = action_num

        executed_actions = summary.get("executed_actions")
        executed = (
            executed_actions[-1]
            if isinstance(executed_actions, list) and executed_actions
            else ""
        )
        effect = self._summary_effect(summary)
        self.metrics.last_effect = effect
        if level_changed:
            self.level_start_action_num = action_num
            self._clear_phase_failures()
            if self.latched_action is not None:
                self.metrics.repeat_guard_clears += 1
            self.latched_action = None
            self.override_armed = False
            return
        if (
            self.config.phase_failure_guard
            and action_changed
            and effect is not None
            and executed
        ):
            signature = action_signature(executed)
            if signature == "RESET":
                self.level_start_action_num = action_num
                self._clear_phase_failures()
            else:
                self._remember_phase_outcome(signature, effect)
        if effect in {"gameplay_change", "level_completed"}:
            if self.latched_action is not None:
                self.metrics.repeat_guard_clears += 1
            self.latched_action = None
            self.override_armed = False
            return
        if action_changed and effect in {"noop", "hud_only"} and executed:
            signature = action_signature(executed)
            if signature != "RESET":
                self.latched_action = signature
                self.override_armed = False

    def check_guard_action(self, signature: str) -> tuple[bool, str]:
        if (
            not self.config.immediate_repeat_latch
            or self.latched_action is None
        ):
            return False, ""
        signature = str(signature or "").upper()
        if signature != self.latched_action:
            self.metrics.repeat_guard_clears += 1
            self.latched_action = None
            self.override_armed = False
            return False, ""
        if signature == "RESET":
            return False, ""
        if self.override_armed:
            self.override_armed = False
            self.metrics.repeat_guard_overrides += 1
            return False, ""
        self.override_armed = True
        self.metrics.repeat_guard_blocks += 1
        self.metrics.last_blocked_action = signature
        return (
            True,
            (
                f"{signature} immediately followed an unproductive no-op/HUD "
                "effect. Choose a different legal action or repeat it once "
                "more to override this reversible one-step latch."
            ),
        )

    def _phase_failure_hints(
        self,
        key: tuple[Any, ...],
        valid_actions: list[Any],
    ) -> tuple[list[str], str]:
        if not self.config.phase_failure_hints:
            return [], "disabled"
        level, state, failed_action, history = key
        legal_order = list(
            dict.fromkeys(
                model_action_name(value)
                for value in valid_actions
            )
        )
        legal = set(legal_order)
        legal_families = {action_family(value) for value in legal}
        legal.discard("")
        legal.discard("RESET")
        legal.discard("UNDO")
        observed: list[str] = []
        for candidate_key in reversed(self.phase_successes):
            (
                candidate_level,
                candidate_state,
                candidate_action,
                candidate_history,
            ) = candidate_key
            if (
                candidate_level != level
                or candidate_state != state
                or candidate_history != history
                or candidate_action == failed_action
                or candidate_action in {"RESET", "UNDO"}
                or candidate_action in observed
                or (
                    legal
                    and action_family(candidate_action) not in legal_families
                )
            ):
                continue
            observed.append(candidate_action)
            if len(observed) >= self.config.phase_failure_hint_limit:
                break
        if observed:
            return observed, "observed"

        recent = {action for action, _effect in self.phase_history}
        candidates = list(
            dict.fromkeys(
                action
                for action in legal_order
                if action != failed_action and action != "MOUSE"
            )
        )
        fallback = [action for action in candidates if action not in recent]
        if not fallback:
            fallback = candidates
        return fallback[: self.config.phase_failure_hint_limit], "low_recent_legal"

    def check_phase_failure(
        self,
        grid: Any,
        signature: str,
        valid_actions: list[Any] | None = None,
    ) -> tuple[bool, str]:
        if (
            not self.config.phase_failure_guard
            or action_signature(signature) == "RESET"
        ):
            return False, ""
        key = self._phase_key(grid, signature)
        if key not in self.phase_failures:
            self.phase_override_key = None
            self.pending_phase_key = key
            return False, ""
        if self.phase_override_key == key:
            self.phase_override_key = None
            self.pending_phase_key = key
            self.metrics.phase_failure_overrides += 1
            return False, ""
        self.phase_override_key = key
        self.pending_phase_key = None
        self.metrics.phase_failure_blocks += 1
        hints, hint_source = self._phase_failure_hints(
            key,
            list(valid_actions or []),
        )
        if hints and hint_source == "observed":
            self.metrics.phase_failure_witness_hints += 1
        elif hints:
            self.metrics.phase_failure_fallback_hints += 1
        hint_text = ""
        if hints:
            label = (
                "Observed alternatives in this state/phase"
                if hint_source == "observed"
                else "Low-recent legal actions"
            )
            hint_text = f" {label}: {', '.join(hints)}."
        return (
            True,
            (
                f"{action_signature(signature)} already produced no gameplay "
                "change in this observable state and recent phase. Choose a "
                "different legal action or repeat it once more to override "
                "this reversible phase-aware failure memory."
                + hint_text
            ),
        )

    def check_actions(self, actions: list[dict[str, Any]]) -> None:
        if not actions:
            return
        blocked, detail = self.check_guard_action(
            action_signature(actions[0])
        )
        if blocked:
            raise RuntimePostprocessError(detail)


def _normalized_action(
    value: str,
) -> dict[str, Any]:
    name = str(value or "").strip()
    if not name:
        raise RuntimePostprocessError("no valid first action is available")
    return {"action": name}


def install(
    tool_agent_cls: type,
    *,
    config: RuntimeConfig | None = None,
    strict: bool = False,
    status_path: Path | None = None,
) -> dict[str, Any]:
    """Install reversible action guards on a frozen ``ToolAgent``."""

    config = config or RuntimeConfig.from_env()
    if not config.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
        }
    required = (
        "analyze",
        "_normalize_python_actions",
        "_compact_action_result",
        "_action_guard_hook",
    )
    missing = [
        name
        for name in required
        if not callable(getattr(tool_agent_cls, name, None))
    ]
    if missing:
        result = {
            "installed": False,
            "enabled": True,
            "reason": "missing_hooks: " + ", ".join(missing),
        }
        if strict:
            raise RuntimeError(result["reason"])
        return result
    if getattr(tool_agent_cls, "_runtime_postprocess_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
        }

    process_cleanup = install_sandbox_process_cleanup()
    original_analyze = tool_agent_cls.analyze
    original_normalize = tool_agent_cls._normalize_python_actions
    original_guard_hook = tool_agent_cls._action_guard_hook

    def controller_for(agent: Any) -> RuntimeController:
        controller = getattr(agent, "_runtime_postprocess", None)
        if controller is None:
            controller = RuntimeController(config)
            agent._runtime_postprocess = controller
        return controller

    def persist(agent: Any) -> None:
        if status_path is None:
            return
        controller = controller_for(agent)
        payload = {
            "installed": True,
            "config": asdict(config),
            "metrics": asdict(controller.metrics),
            "state": {
                "latched_action": controller.latched_action,
                "override_armed": controller.override_armed,
                "phase_override_armed": (
                    controller.phase_override_key is not None
                ),
                "phase_failure_keys": len(controller.phase_failures),
                "phase_success_keys": len(controller.phase_successes),
                "phase_history": list(controller.phase_history),
                "phase_failure_key_mode": (
                    controller.config.phase_failure_key_mode
                ),
                "phase_failure_phase_period": (
                    controller.config.phase_failure_phase_period
                ),
                "level_start_action_num": (
                    controller.level_start_action_num
                ),
                "current_level_step": controller._current_level_step(),
                "last_level": controller.last_level,
                "last_action_num": controller.last_action_num,
            },
        }
        try:
            _atomic_write_text(
                Path(status_path),
                json.dumps(payload, indent=2, sort_keys=True) + "\n",
            )
        except OSError as exc:
            print(
                f"RUNTIME_POSTPROCESS status write ignored: {exc!r}",
                flush=True,
            )

    def normalize_python_actions(self: Any, value: Any):
        controller = controller_for(self)
        controller.observe_summary(getattr(self, "_last_step_summary", None))
        persist(self)
        return original_normalize(self, value)

    def action_guard_hook(
        self: Any,
        grid: Any,
        action_name: str,
        action_data: dict[str, Any],
        level: Any = None,
        remaining: Any = None,
    ):
        controller = controller_for(self)
        controller.observe_summary(getattr(self, "_last_step_summary", None))
        engine_action = str(action_name or "").strip().upper()
        model_action = {
            "ACTION1": "UP",
            "ACTION2": "DOWN",
            "ACTION3": "LEFT",
            "ACTION4": "RIGHT",
            "ACTION5": "INTERACT",
            "ACTION6": "MOUSE",
            "ACTION7": "UNDO",
        }.get(engine_action, engine_action)
        signature = action_signature(
            {"action": model_action, **(action_data or {})}
        )
        blocked, detail = controller.check_guard_action(signature)
        if blocked:
            persist(self)
            return ("known_noop", detail)
        phase_blocked, phase_detail = controller.check_phase_failure(
            grid,
            signature,
            list(getattr(self, "_current_valid_actions", []) or []),
        )
        if phase_blocked:
            persist(self)
            return ("known_phase_failure", phase_detail)
        result = original_guard_hook(
            self,
            grid,
            action_name,
            action_data,
            level,
            remaining,
        )
        if result is not None:
            controller.pending_phase_key = None
        persist(self)
        return result

    def analyze(self: Any, *args: Any, **kwargs: Any):
        started = time.monotonic()
        controller = controller_for(self)
        action_num = kwargs.get("action_num")
        if action_num is None and len(args) >= 2:
            action_num = args[1]
        try:
            action_num = int(action_num or 0)
        except (TypeError, ValueError):
            action_num = 0
        result = original_analyze(self, *args, **kwargs)
        executed = bool(
            (getattr(self, "_last_step_summary", {}) or {}).get(
                "executed_count"
            )
        )
        if action_num == 0 and not executed:
            controller.metrics.no_action_turns += 1
        else:
            controller.metrics.no_action_turns = 0
        fallback_due = (
            time.monotonic() - started
            >= config.first_action_deadline_seconds
            or controller.metrics.no_action_turns
            >= config.max_no_action_turns
        )
        if (
            config.first_action_guard
            and action_num == 0
            and fallback_due
            and not executed
        ):
            callback = getattr(self, "_step_env_callback", None)
            valid_actions = list(getattr(self, "_current_valid_actions", []) or [])
            if callable(callback) and valid_actions:
                try:
                    raw = callback({"actions": [_normalized_action(valid_actions[0])]})
                    if isinstance(raw, dict) and raw.get("executed"):
                        compact = self._compact_action_result(raw)
                        self._last_action_call_result = dict(compact)
                        summarize = getattr(
                            self,
                            "_summarize_step_sequence",
                            None,
                        )
                        self._last_step_summary = (
                            summarize([compact])
                            if callable(summarize)
                            else dict(compact)
                        )
                        controller.observe_summary(self._last_step_summary)
                        controller.metrics.first_action_fallbacks += 1
                        controller.metrics.no_action_turns = 0
                except Exception as exc:
                    controller.metrics.first_action_failures += 1
                    print(
                        f"FIRST_ACTION fallback error ignored: {exc!r}",
                        flush=True,
                    )
            else:
                controller.metrics.first_action_failures += 1
        persist(self)
        return result

    tool_agent_cls.analyze = analyze
    tool_agent_cls._normalize_python_actions = normalize_python_actions
    tool_agent_cls._action_guard_hook = action_guard_hook
    tool_agent_cls._runtime_postprocess_installed = True
    tool_agent_cls._runtime_postprocess_config = config
    result = {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "config": asdict(config),
        "sandbox_process_cleanup": process_cleanup,
        "status_path": str(status_path) if status_path is not None else None,
    }
    if status_path is not None:
        try:
            _atomic_write_text(
                Path(status_path),
                json.dumps(result, indent=2, sort_keys=True) + "\n",
            )
        except OSError as exc:
            print(
                f"RUNTIME_POSTPROCESS install status write ignored: {exc!r}",
                flush=True,
            )
    return result
