"""Runtime fallback from optional ARC3 layers to the memory-v3 method set."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


METHOD_NAMES = (
    "analyze",
    "_build_user_prompt",
    "_note_history_evicted",
    "_trim_messages_for_context",
    "_normalize_python_actions",
    "_action_guard_hook",
    "_compact_action_result",
    "_ensure_session",
)

GUARDED_OPTIONAL_METHODS = (
    "_build_user_prompt",
    "_note_history_evicted",
    "_normalize_python_actions",
    "_trim_messages_for_context",
    "_action_guard_hook",
    "_compact_action_result",
)

DISABLE_ON_FALLBACK = {
    "ARC3_SLM_ACTION_PRIOR": "0",
    "ARC3_HYPOTHESIS_PROBE": "0",
    "ARC3_HP_EARLY_FORK": "0",
    "ARC3_HP_LEVEL1_RETRY": "0",
    "ARC3_PREDICTION_GATE": "0",
    "ARC3_EPISODIC_MEMORY": "0",
    "ARC3_RUNTIME_POSTPROCESS": "0",
    "ARC3_PHASE_FAILURE_GUARD": "0",
    "ARC3_PHASE_FAILURE_HINTS": "0",
    "ARC3_EPISTEMIC_CONTROLLER": "0",
    "ARC3_GOAL_PREDICATE_VERIFIER": "0",
    "ARC3_TOOL_RISK_CONTROL": "0",
    "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
    "ARC3_EPISTEMIC_CLICK_MODEL": "0",
}


def capture_methods(tool_agent_cls: type) -> dict[str, Any]:
    """Capture the memory-v3 method set before optional hooks are installed."""

    captured = {
        name: getattr(tool_agent_cls, name)
        for name in METHOD_NAMES
        if callable(getattr(tool_agent_cls, name, None))
    }
    if "analyze" not in captured:
        raise RuntimeError("ToolAgent.analyze is required")
    return captured


def install(
    tool_agent_cls: type,
    captured: dict[str, Any],
    *,
    status_path: Path | None = None,
) -> dict[str, Any]:
    """Install an exception-triggered fallback to the captured method set."""

    if getattr(tool_agent_cls, "_arc3_composite_circuit_breaker", False):
        return {
            "installed": True,
            "reason": "already_installed",
            "captured_methods": sorted(captured),
        }
    optional_analyze = tool_agent_cls.analyze
    fallback_lock = threading.Lock()
    state: dict[str, Any] = {
        "installed": True,
        "triggered": False,
        "fallback_count": 0,
        "last_error": None,
        "captured_methods": sorted(captured),
        "guarded_methods": [
            name
            for name in GUARDED_OPTIONAL_METHODS
            if name in captured
        ],
        "disabled_flags": DISABLE_ON_FALLBACK,
    }

    def persist() -> None:
        if status_path is None:
            return
        try:
            destination = Path(status_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(state, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            temporary.replace(destination)
        except Exception:
            pass

    def trigger_fallback(exc: Exception) -> None:
        with fallback_lock:
            state["triggered"] = True
            state["fallback_count"] = int(state["fallback_count"]) + 1
            state["last_error"] = repr(exc)
            state["last_fallback_at"] = datetime.now(timezone.utc).isoformat()
            os.environ.update(DISABLE_ON_FALLBACK)
            for name, method in captured.items():
                setattr(tool_agent_cls, name, method)
            tool_agent_cls._arc3_composite_circuit_breaker_active = True
            persist()
            print(
                "ARC3_COMPOSITE_CIRCUIT_BREAKER "
                f"fallback_to_memory_v3 error={exc!r}",
                flush=True,
            )

    def guarded_analyze(self: Any, *args: Any, **kwargs: Any):
        if getattr(
            tool_agent_cls,
            "_arc3_composite_circuit_breaker_active",
            False,
        ):
            return captured["analyze"](self, *args, **kwargs)
        try:
            return optional_analyze(self, *args, **kwargs)
        except Exception as exc:
            trigger_fallback(exc)
            return captured["analyze"](self, *args, **kwargs)

    def guard_method(name: str, method: Any):
        def guarded_method(self: Any, *args: Any, **kwargs: Any):
            if getattr(
                tool_agent_cls,
                "_arc3_composite_circuit_breaker_active",
                False,
            ):
                return captured[name](self, *args, **kwargs)
            try:
                return method(self, *args, **kwargs)
            except Exception as exc:
                if exc.__class__.__name__ == "ProbeConstraintError":
                    raise
                trigger_fallback(exc)
                return captured[name](self, *args, **kwargs)

        return guarded_method

    tool_agent_cls.analyze = guarded_analyze
    for name in GUARDED_OPTIONAL_METHODS:
        if name in captured:
            setattr(
                tool_agent_cls,
                name,
                guard_method(name, getattr(tool_agent_cls, name)),
            )
    tool_agent_cls._arc3_composite_circuit_breaker = True
    tool_agent_cls._arc3_composite_circuit_breaker_active = False
    persist()
    return state
