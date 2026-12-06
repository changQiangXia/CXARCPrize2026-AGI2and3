"""Action-level fallback for a repeated confirmed no-op.

The tiered system prompt remains the primary intervention. This helper adds a
narrow deterministic backstop: if the prompted model still asks to execute the
same single action that the immediately preceding step confirmed did nothing,
replace that action with the safe tree top-1 candidate before execution.

The fallback is deliberately conservative:

* only one action request is changed;
* the requested action must exactly repeat the prior executed action;
* the prior action must have been executed once and reported no visible change;
* the replacement must come from the tree advisor's accepted safe set;
* the fallback is used at most once per analyzer turn;
* any missing or malformed state fails open.
"""

from __future__ import annotations

import functools
import re
import threading
import time
from typing import Any, Callable


PRIMITIVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
ENGINE_TO_MODEL = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "SPACE",
}
_SHORT_CANDIDATES_RE = re.compile(
    r"Highest immediate-effect candidates:\s*"
    r"(UP|DOWN|LEFT|RIGHT|SPACE),\s*"
    r"(UP|DOWN|LEFT|RIGHT|SPACE)",
    re.IGNORECASE,
)
_LONG_CANDIDATES_RE = re.compile(
    r"model predicts that\s+"
    r"(UP|DOWN|LEFT|RIGHT|SPACE)\s+and\s+"
    r"(UP|DOWN|LEFT|RIGHT|SPACE)\s+are",
    re.IGNORECASE,
)


def _normalize_action(value: Any) -> str:
    raw = str(value or "").strip().upper()
    return ENGINE_TO_MODEL.get(raw, raw)


def _request_action_name(value: Any) -> str:
    if isinstance(value, dict):
        return _normalize_action(value.get("action"))
    return _normalize_action(value)


def _candidate_from_system(system_prompt: str) -> str:
    for pattern in (_SHORT_CANDIDATES_RE, _LONG_CANDIDATES_RE):
        match = pattern.search(system_prompt)
        if match is not None:
            candidate = _normalize_action(match.group(1))
            return candidate if candidate in PRIMITIVE_ORDER else ""
    return ""


def _increment(advisor: Any, key: str, amount: int = 1) -> None:
    lock = getattr(advisor, "_lock", None)
    status = getattr(advisor, "_status", None)
    if not isinstance(status, dict):
        return
    if lock is None:
        status[key] = int(status.get(key, 0)) + amount
    else:
        with lock:
            status[key] = int(status.get(key, 0)) + amount
    try:
        advisor._write_status()
    except Exception:
        pass


def _log(advisor: Any, game: str, payload: dict[str, Any]) -> None:
    try:
        advisor._log(game, payload)
    except Exception:
        pass


def _reported_noop(payload: dict[str, Any]) -> bool:
    return (
        payload.get("gameplay_changed") is False
        or payload.get("board_changed") is False
    )


def _executed_count(payload: dict[str, Any]) -> int:
    try:
        return max(0, int(payload.get("executed_count") or 0))
    except (TypeError, ValueError):
        return 0


class _GuardedStepEnv:
    """Preserve the bound-method owner while intercepting action requests."""

    def __init__(
        self,
        original: Callable[[dict[str, Any]], dict[str, Any]],
        agent: Any,
        advisor: Any,
    ) -> None:
        self._original = original
        self._agent = agent
        self._advisor = advisor
        self._used_in_turn = False
        self.__self__ = getattr(original, "__self__", None)

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(request, dict) or "actions" not in request:
            return self._original(request)

        outgoing = request
        actions = request.get("actions")
        replaced_from = ""
        replaced_to = ""
        try:
            if (
                not self._used_in_turn
                and isinstance(actions, list)
                and len(actions) == 1
            ):
                _increment(self._advisor, "repeat_fallback_checks")
                fallback = _normalize_action(
                    getattr(
                        self._agent,
                        "_arc3_tree_fallback_action",
                        "",
                    )
                )
                previous = _normalize_action(
                    getattr(
                        self._agent,
                        "_arc3_tree_previous_action",
                        "",
                    )
                )
                previous_noop = bool(
                    getattr(
                        self._agent,
                        "_arc3_tree_previous_noop",
                        False,
                    )
                )
                requested = _request_action_name(actions[0])
                if (
                    fallback in PRIMITIVE_ORDER
                    and fallback != requested
                    and previous_noop
                    and requested
                    and requested == previous
                ):
                    outgoing = dict(request)
                    outgoing["actions"] = [{"action": fallback}]
                    replaced_from = requested
                    replaced_to = fallback
                    _increment(
                        self._advisor,
                        "repeat_fallback_replacements",
                    )
                    _log(
                        self._advisor,
                        str(
                            getattr(
                                self._agent,
                                "_arc3_tree_game",
                                "unknown",
                            )
                        ),
                        {
                            "timestamp": time.time(),
                            "status": "repeat_fallback_replaced",
                            "from_action": replaced_from,
                            "to_action": replaced_to,
                            "margin": getattr(
                                self._agent,
                                "_arc3_tree_last_margin",
                                None,
                            ),
                        },
                    )
        except Exception:
            outgoing = request
            replaced_from = ""
            replaced_to = ""

        self._used_in_turn = True
        try:
            result = self._original(outgoing)
        except Exception:
            _increment(self._advisor, "repeat_fallback_errors")
            raise

        try:
            executed_count = _executed_count(result)
            outgoing_actions = outgoing.get("actions")
            if (
                executed_count == 1
                and isinstance(outgoing_actions, list)
                and len(outgoing_actions) == 1
            ):
                self._agent._arc3_tree_previous_action = (
                    _request_action_name(outgoing_actions[0])
                )
                self._agent._arc3_tree_previous_noop = bool(
                    _reported_noop(result)
                )
            else:
                self._agent._arc3_tree_previous_action = ""
                self._agent._arc3_tree_previous_noop = False
        except Exception:
            self._agent._arc3_tree_previous_action = ""
            self._agent._arc3_tree_previous_noop = False
        return result


def install_repeat_fallback(agent_module: Any) -> dict[str, Any]:
    """Install prompt-derived state plus one action-level no-op backstop."""

    tool_agent = getattr(agent_module, "ToolAgent", None)
    advisor = getattr(agent_module, "_arc3_tree_advisor", None)
    if tool_agent is None or advisor is None:
        raise RuntimeError("tree advisor must be installed first")
    if getattr(
        tool_agent,
        "_arc3_tree_repeat_fallback_installed",
        False,
    ):
        return {"installed": True, "already_installed": True}

    previous_prompt = tool_agent._build_user_prompt

    @functools.wraps(previous_prompt)
    def prompt_with_repeat_fallback(self, action_num, **kwargs):
        prompt = previous_prompt(self, action_num, **kwargs)
        try:
            margin = float(
                getattr(self, "_arc3_tree_last_margin", 0.0)
            )
            system_prompt = str(
                getattr(self, "_system_prompt", "") or ""
            )
            candidate = (
                _candidate_from_system(system_prompt)
                if margin >= 0.04
                else ""
            )
            self._arc3_tree_fallback_action = candidate
        except Exception:
            self._arc3_tree_fallback_action = ""
        return prompt

    previous_analyze = tool_agent.analyze

    @functools.wraps(previous_analyze)
    def analyze_with_repeat_fallback(
        self,
        state_path,
        action_num,
        valid_actions=None,
        step_env=None,
        **kwargs,
    ):
        if step_env is None:
            return previous_analyze(
                self,
                state_path,
                action_num,
                valid_actions=valid_actions,
                step_env=step_env,
                **kwargs,
            )
        try:
            guarded = _GuardedStepEnv(step_env, self, advisor)
        except Exception:
            return previous_analyze(
                self,
                state_path,
                action_num,
                valid_actions=valid_actions,
                step_env=step_env,
                **kwargs,
            )
        return previous_analyze(
            self,
            state_path,
            action_num,
            valid_actions=valid_actions,
            step_env=guarded,
            **kwargs,
        )

    previous_init = tool_agent.__init__

    @functools.wraps(previous_init)
    def init_with_repeat_fallback(self, *args, **kwargs):
        previous_init(self, *args, **kwargs)
        self._arc3_tree_fallback_action = ""
        self._arc3_tree_previous_action = ""
        self._arc3_tree_previous_noop = False
        self._build_user_prompt = prompt_with_repeat_fallback.__get__(
            self,
            type(self),
        )

    tool_agent._build_user_prompt = prompt_with_repeat_fallback
    tool_agent.analyze = analyze_with_repeat_fallback
    tool_agent.__init__ = init_with_repeat_fallback
    tool_agent._arc3_tree_repeat_fallback_installed = True

    for key in (
        "repeat_fallback_checks",
        "repeat_fallback_replacements",
        "repeat_fallback_errors",
    ):
        with advisor._lock:
            advisor._status.setdefault(key, 0)
    advisor._write_status()
    return {
        "installed": True,
        "trigger": "single_action_repeats_prior_confirmed_noop",
        "channel": "pre_execution_action_replacement",
        "max_replacements_per_turn": 1,
        "min_margin": 0.04,
        "fail_open": True,
    }
