"""Fail-open per-level strategy audit for the ARC-AGI-3 ToolAgent.

The mechanism is migrated from the public Milestone 2 comparison:
https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/744792

It appends one advisory prompt after a level has consumed a fixed fraction of
the game's original runtime allowance. The prompt never executes actions,
changes tools, or truncates context. Any unexpected host shape disables the
injection for that turn and leaves the original analyzer path intact.
"""

from __future__ import annotations

import functools
import json
import math
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable


DEFAULT_FRACTION = 0.25
STRATEGY_AUDIT_PROMPT = (
    "Strategy audit for this turn\n"
    "You may be stuck on this level. Briefly check whether your current "
    "approach is making progress.\n"
    "- First check whether recent observations match your predictions and "
    "advance a concrete plan. If so, briefly state the supporting observation "
    "and next expected result, then continue the plan without an extra "
    "experiment or the remaining audit steps.\n"
    "- You may also continue a search with a defined scope and stopping "
    "condition if its transition rules have been checked against actual game "
    "observations and no unresolved contradiction undermines it. Briefly "
    "state that evidence and the remaining search work. Confidence, passing "
    "tests of your own model or a growing search count alone are not evidence "
    "of progress.\n"
    "- If neither continuation is supported, or observations contradict the "
    "approach, use the audit below. Do not reset the game or abandon a plan "
    "solely because of this audit.\n"
    "When an assumption audit is needed\n"
    "- Separate observed facts from assumptions about success, state "
    "variables, controls and how a candidate solution is evaluated. For each "
    "assumption, briefly state what observation supports it. If none does, "
    "treat it as untested. Saved notes and passing tests of your own code do "
    "not establish that the assumed rules are complete.\n"
    "- Choose one uncertain assumption that could explain the contradiction "
    "or lack of confirmed progress and an alternative interpretation. First "
    "check existing transitions for evidence that distinguishes them. If they "
    "already settle the question, apply that finding and continue. Otherwise "
    "design one short discriminating experiment that preserves current "
    "progress where possible. A complete test may need both configuration and "
    "execution actions.\n"
    "- For a new experiment, state the hypothesis and predicted outcomes "
    "compactly before the action and execute it with action(...). In the same snippet "
    "inspect each action's result before issuing another and print a compact "
    "observation of the relevant objects, status indicators and animation. "
    "Stop the sequence if an intermediate result contradicts the prediction. "
    "The model will read this output on the next turn.\n"
    "- After an experiment, on the next turn compare prediction with "
    "observation before further actions and revise any contradicted rule, "
    "state representation or goal. Mark indistinguishable outcomes "
    "inconclusive. Include the finding and supporting observation in your "
    "next compact working summary so they remain available while history "
    "remains. Add step numbers when useful. If revising a saved rule, add the observed "
    "counterexample to its tests. Use prior audit findings to avoid repeating "
    "an inconclusive experiment unchanged."
)


_LOCK = threading.RLock()
_STATUS_PATH = Path(
    os.environ.get(
        "ARC3_STRATEGY_AUDIT_STATUS_PATH",
        "/kaggle/working/strategy_audit_status.json",
    )
)
_STATUS: dict[str, Any] = {
    "installed": False,
    "fraction": DEFAULT_FRACTION,
    "analyze_calls": 0,
    "due": 0,
    "injected": 0,
    "level_initialized": 0,
    "level_resets": 0,
    "host_unavailable": 0,
    "runtime_state_unavailable": 0,
    "exceptions": 0,
    "last_reason": "not_installed",
}


def _write_status() -> None:
    try:
        _STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporary = _STATUS_PATH.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(_STATUS, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(_STATUS_PATH)
    except OSError:
        pass


def _session_from_step_env(step_env: Any) -> Any:
    owner = getattr(step_env, "__self__", None)
    if owner is not None and hasattr(owner, "started_at"):
        return owner
    return None


def _runtime_level(runtime_state_source: Callable[[], Any] | None) -> int | None:
    if not callable(runtime_state_source):
        return None
    runtime_state = runtime_state_source()
    frame = getattr(runtime_state, "current_frame", None)
    level = getattr(frame, "level", None)
    try:
        level = int(level)
    except (TypeError, ValueError):
        return None
    return level if level > 0 else None


def _runtime_limit(session: Any) -> float | None:
    solver = getattr(session, "solver", None)
    raw = getattr(solver, "max_runtime_s_per_game", None)
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    return value


def audit_due(
    agent: Any,
    step_env: Any,
    runtime_state_source: Callable[[], Any] | None,
    *,
    fraction: float,
    now: float | None = None,
) -> tuple[bool, str]:
    """Return whether this analyzer turn should receive the audit prompt."""

    now = time.monotonic() if now is None else float(now)
    session = _session_from_step_env(step_env)
    if session is None:
        return False, "host_unavailable"
    limit = _runtime_limit(session)
    if limit is None:
        return False, "host_unavailable"
    try:
        level = _runtime_level(runtime_state_source)
    except Exception:
        return False, "runtime_state_unavailable"
    if level is None:
        return False, "runtime_state_unavailable"

    previous_level = getattr(agent, "_arc3_strategy_audit_level", None)
    level_started = getattr(agent, "_arc3_strategy_audit_level_started_at", None)
    if previous_level is None:
        previous_level = level
        level_started = float(getattr(session, "started_at", now))
        agent._arc3_strategy_audit_level = previous_level
        agent._arc3_strategy_audit_level_started_at = level_started
        with _LOCK:
            _STATUS["level_initialized"] += 1
    elif int(previous_level) != level:
        agent._arc3_strategy_audit_level = level
        agent._arc3_strategy_audit_level_started_at = now
        level_started = now
        with _LOCK:
            _STATUS["level_resets"] += 1
    elif level_started is None:
        level_started = now
        agent._arc3_strategy_audit_level_started_at = level_started

    interval = max(0.0, min(1.0, float(fraction))) * limit
    if interval <= 0:
        return False, "disabled"
    if now - float(level_started) >= interval:
        return True, "due"
    return False, "not_due"


def _prompt_with_strategy_audit(
    original: Callable[..., str],
    agent: Any,
    *args: Any,
    **kwargs: Any,
) -> str:
    text = original(agent, *args, **kwargs)
    pending = bool(
        getattr(agent, "_arc3_strategy_audit_prompt_pending", False)
    )
    agent._arc3_strategy_audit_prompt_pending = False
    if not pending or STRATEGY_AUDIT_PROMPT in text:
        return text
    with _LOCK:
        _STATUS["injected"] += 1
        _STATUS["last_reason"] = "injected"
    _write_status()
    return text.rstrip() + "\n\n" + STRATEGY_AUDIT_PROMPT


def install(
    tool_agent_class: type,
    *,
    fraction: float = DEFAULT_FRACTION,
) -> dict[str, Any]:
    """Install the wrapper once, preserving any existing analyze hooks."""

    fraction = float(fraction)
    if not math.isfinite(fraction) or not 0 < fraction <= 1:
        raise ValueError("strategy audit fraction must be in (0, 1]")
    with _LOCK:
        if getattr(tool_agent_class, "_arc3_strategy_audit_installed", False):
            return dict(_STATUS)
        original_analyze = tool_agent_class.analyze
        original_build_prompt = tool_agent_class._build_user_prompt

        @functools.wraps(original_analyze)
        def analyze(self: Any, *args: Any, **kwargs: Any) -> Any:
            started = time.monotonic()
            step_env = kwargs.get("step_env")
            if step_env is None and len(args) >= 4:
                step_env = args[3]
            runtime_state_source = kwargs.get("runtime_state_source")
            if runtime_state_source is None and len(args) >= 10:
                runtime_state_source = args[9]
            try:
                due, reason = audit_due(
                    self,
                    step_env,
                    runtime_state_source,
                    fraction=fraction,
                    now=started,
                )
            except Exception:
                due, reason = False, "exception"
            with _LOCK:
                _STATUS["analyze_calls"] += 1
                _STATUS["due"] += int(due)
                if reason in {
                    "host_unavailable",
                    "runtime_state_unavailable",
                }:
                    _STATUS[reason] += 1
                _STATUS["last_reason"] = reason
            self._arc3_strategy_audit_prompt_pending = due
            try:
                result = original_analyze(self, *args, **kwargs)
            except Exception:
                self._arc3_strategy_audit_prompt_pending = False
                with _LOCK:
                    _STATUS["exceptions"] += 1
                    _STATUS["last_reason"] = "exception"
                _write_status()
                raise
            self._arc3_strategy_audit_prompt_pending = False
            if due and result is not None:
                self._arc3_strategy_audit_level_started_at = started
            return result

        @functools.wraps(original_build_prompt)
        def build_user_prompt(
            self: Any,
            *args: Any,
            **kwargs: Any,
        ) -> str:
            return _prompt_with_strategy_audit(
                original_build_prompt,
                self,
                *args,
                **kwargs,
            )

        tool_agent_class.analyze = analyze
        tool_agent_class._build_user_prompt = build_user_prompt
        tool_agent_class._arc3_strategy_audit_original_analyze = original_analyze
        tool_agent_class._arc3_strategy_audit_original_build_prompt = (
            original_build_prompt
        )
        tool_agent_class._arc3_strategy_audit_installed = True
        tool_agent_class._arc3_strategy_audit_fraction = fraction
        _STATUS.update(
            {
                "installed": True,
                "fraction": fraction,
                "last_reason": "installed",
            }
        )
        _write_status()
        return dict(_STATUS)
