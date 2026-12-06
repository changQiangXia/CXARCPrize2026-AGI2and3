"""Expose the checked-plan helper and guide it only on tree-trigger turns."""

from __future__ import annotations

import functools
from typing import Any

from src.arc3_checked_plan_helper import (
    CHECKED_PLAN_GUIDANCE,
    CHECKED_PLAN_SOURCE,
)


_TRIGGER_MARKERS = (
    "Highest immediate-effect candidates:",
    "A read-only immediate-effect model predicts that",
)


def _tree_triggered(system_prompt: str) -> bool:
    return any(marker in system_prompt for marker in _TRIGGER_MARKERS)


def install_checked_plan_dynamic(agent_module: Any) -> dict[str, Any]:
    """Install the sandbox helper with trigger-scoped prompt guidance."""

    tool_agent = getattr(agent_module, "ToolAgent", None)
    if tool_agent is None:
        raise RuntimeError("ToolAgent is unavailable")
    if getattr(
        tool_agent,
        "_arc3_checked_plan_dynamic_installed",
        False,
    ):
        return {"installed": True, "already_installed": True}

    previous_retained_sources = tool_agent._retained_sources

    @functools.wraps(previous_retained_sources)
    def retained_sources_with_checked_plan(self):
        sources = previous_retained_sources(self)
        if sources is None:
            return None
        sources = list(sources)
        if CHECKED_PLAN_SOURCE not in sources:
            sources.insert(0, CHECKED_PLAN_SOURCE)
        return sources

    previous_prompt = tool_agent._build_user_prompt

    @functools.wraps(previous_prompt)
    def prompt_with_triggered_checked_plan(self, action_num, **kwargs):
        prompt = previous_prompt(self, action_num, **kwargs)
        system_prompt = str(
            getattr(self, "_system_prompt", "") or ""
        )
        system_prompt = system_prompt.replace(
            CHECKED_PLAN_GUIDANCE,
            "",
        )
        if _tree_triggered(system_prompt):
            system_prompt += CHECKED_PLAN_GUIDANCE
        self._system_prompt = system_prompt
        return prompt

    previous_init = tool_agent.__init__

    @functools.wraps(previous_init)
    def init_with_dynamic_checked_plan(self, *args, **kwargs):
        previous_init(self, *args, **kwargs)
        self._build_user_prompt = (
            prompt_with_triggered_checked_plan.__get__(
                self,
                type(self),
            )
        )

    tool_agent._retained_sources = retained_sources_with_checked_plan
    tool_agent._build_user_prompt = prompt_with_triggered_checked_plan
    tool_agent.__init__ = init_with_dynamic_checked_plan
    tool_agent._arc3_checked_plan_dynamic_installed = True
    return {
        "installed": True,
        "helper": "checked_plan",
        "channel": "persistent_python_sandbox",
        "guidance_mode": "tree_trigger_only",
        "max_steps_default": 64,
        "fail_open": True,
    }
