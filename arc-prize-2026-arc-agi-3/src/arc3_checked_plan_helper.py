"""Install a bounded checked-plan helper into AGI Boys Python snippets."""

from __future__ import annotations

import functools
from typing import Any


CHECKED_PLAN_SOURCE = '''def checked_plan(actions, expectations, observe, max_steps=64):
    """Execute one action at a time and stop when predictions stop matching."""
    actions, expectations = list(actions), list(expectations)
    if not actions or len(actions) != len(expectations) or len(actions) > max_steps:
        raise ValueError("one nonempty expectation per action is required; plan is bounded")
    journal = []
    for act, expected in zip(actions, expectations):
        if not isinstance(expected, dict) or not expected:
            raise ValueError("each expectation must be a nonempty dict")
        result = action([act]) or {}
        if not isinstance(result, dict):
            raise TypeError("action() must return a dict")
        if result.get("executed") is False:
            return {"status": "refused", "journal": journal, "result": result}
        terminal = next(
            (
                name
                for name in ("game_over", "level_completed", "done", "run_complete")
                if result.get(name)
            ),
            None,
        )
        if terminal:
            journal.append({"action": act, "terminal": terminal})
            return {"status": terminal, "journal": journal}
        actual = observe()
        if not isinstance(actual, dict):
            raise TypeError("observe() must return a dict")
        mismatch = {
            key: {
                "expected": value,
                "actual": actual.get(key),
                "missing": key not in actual,
            }
            for key, value in expected.items()
            if key not in actual or actual[key] != value
        }
        journal.append(
            {
                "action": act,
                "expected": expected,
                "actual": actual,
                "mismatch": mismatch,
            }
        )
        if mismatch:
            return {"status": "prediction_mismatch", "journal": journal}
    return {"status": "verified", "journal": journal}
'''

CHECKED_PLAN_GUIDANCE = (
    "\n\n- A sandbox helper "
    "`checked_plan(actions, expectations, observe, max_steps=64)` is available. "
    "It executes one action at a time, stops on refusal, terminal transition, "
    "or prediction mismatch, and returns a journal. Use it for uncertain "
    "multi-action plans and replan after a mismatch."
)


def install_checked_plan(agent_module: Any) -> dict[str, Any]:
    """Expose the helper in every sandbox snippet and advertise it in-prompt."""

    tool_agent = getattr(agent_module, "ToolAgent", None)
    if tool_agent is None:
        raise RuntimeError("ToolAgent is unavailable")
    if getattr(
        tool_agent,
        "_arc3_checked_plan_helper_installed",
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

    previous_init = tool_agent.__init__

    @functools.wraps(previous_init)
    def init_with_checked_plan(self, *args, **kwargs):
        previous_init(self, *args, **kwargs)
        system_prompt = str(
            getattr(self, "_system_prompt", "") or ""
        )
        if "checked_plan(actions, expectations, observe" not in system_prompt:
            self._system_prompt = system_prompt + CHECKED_PLAN_GUIDANCE

    tool_agent._retained_sources = retained_sources_with_checked_plan
    tool_agent.__init__ = init_with_checked_plan
    tool_agent._arc3_checked_plan_helper_installed = True
    return {
        "installed": True,
        "helper": "checked_plan",
        "max_steps_default": 64,
        "channel": "persistent_python_sandbox",
        "prompt_guidance": True,
        "fail_open": True,
    }
