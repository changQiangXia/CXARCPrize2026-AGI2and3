from __future__ import annotations

from types import SimpleNamespace

from src.arc3_checked_plan_dynamic_helper import (
    install_checked_plan_dynamic,
)
from src.arc3_checked_plan_helper import (
    CHECKED_PLAN_GUIDANCE,
    CHECKED_PLAN_SOURCE,
)


class FakeToolAgent:
    def __init__(self):
        self._system_prompt = "BASE SYSTEM"

    def _retained_sources(self):
        return ["def user_helper():\n    return 1\n"]

    def _build_user_prompt(self, action_num, **kwargs):
        del action_num, kwargs
        return "PROMPT"


def build_agent():
    tool_agent = type("TestToolAgent", (FakeToolAgent,), {})
    status = install_checked_plan_dynamic(
        SimpleNamespace(ToolAgent=tool_agent)
    )
    return tool_agent(), status


def test_guidance_is_absent_without_tree_trigger():
    agent, status = build_agent()
    agent._build_user_prompt(1)

    assert status["guidance_mode"] == "tree_trigger_only"
    assert CHECKED_PLAN_GUIDANCE not in agent._system_prompt


def test_guidance_appears_on_short_or_long_tree_trigger():
    for trigger in (
        "Highest immediate-effect candidates: LEFT, DOWN.",
        "A read-only immediate-effect model predicts that LEFT and DOWN are",
    ):
        agent, _ = build_agent()
        agent._system_prompt = "BASE SYSTEM\n\n" + trigger
        agent._build_user_prompt(1)
        assert CHECKED_PLAN_GUIDANCE in agent._system_prompt


def test_guidance_is_stripped_when_returning_to_novel_state():
    agent, _ = build_agent()
    agent._system_prompt = (
        "BASE SYSTEM\n\n"
        "Highest immediate-effect candidates: LEFT, DOWN."
    )
    agent._build_user_prompt(1)
    assert CHECKED_PLAN_GUIDANCE in agent._system_prompt

    agent._system_prompt = "BASE SYSTEM"
    agent._build_user_prompt(2)
    assert CHECKED_PLAN_GUIDANCE not in agent._system_prompt
    assert agent._system_prompt == "BASE SYSTEM"


def test_helper_is_always_in_retained_sources():
    agent, _ = build_agent()
    sources = agent._retained_sources()

    assert CHECKED_PLAN_SOURCE in sources
    assert "def user_helper():" in sources[-1]
