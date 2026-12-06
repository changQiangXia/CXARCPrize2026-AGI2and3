from __future__ import annotations

from types import SimpleNamespace

from src.arc3_checked_plan_helper import (
    CHECKED_PLAN_GUIDANCE,
    CHECKED_PLAN_SOURCE,
    install_checked_plan,
)


def checked_plan_namespace(results, observations):
    actions = iter(results)
    observed = iter(observations)
    calls = []

    def action(value):
        calls.append(value)
        return next(actions)

    namespace = {"action": action, "calls": calls}
    exec(compile(CHECKED_PLAN_SOURCE, "<checked-plan>", "exec"), namespace)
    return namespace, observed, calls


def test_verified_plan_executes_all_steps():
    namespace, observations, calls = checked_plan_namespace(
        [
            {"executed": True, "gameplay_changed": True},
            {"executed": True, "gameplay_changed": True},
        ],
        [{"x": 1}, {"x": 2}],
    )
    result = namespace["checked_plan"](
        ["UP", "DOWN"],
        [{"x": 1}, {"x": 2}],
        lambda: next(observations),
    )

    assert result["status"] == "verified"
    assert calls == [["UP"], ["DOWN"]]
    assert [row["actual"] for row in result["journal"]] == [
        {"x": 1},
        {"x": 2},
    ]


def test_prediction_mismatch_stops_remaining_suffix():
    namespace, observations, calls = checked_plan_namespace(
        [{"executed": True, "gameplay_changed": True}],
        [{"x": 2}],
    )
    result = namespace["checked_plan"](
        ["UP", "DOWN"],
        [{"x": 1}, {"x": 2}],
        lambda: next(observations),
    )

    assert result["status"] == "prediction_mismatch"
    assert calls == [["UP"]]
    assert result["journal"][0]["mismatch"]["x"]["expected"] == 1
    assert result["journal"][0]["mismatch"]["x"]["actual"] == 2


def test_refusal_and_terminal_stop_before_observation():
    namespace, observations, calls = checked_plan_namespace(
        [{"executed": False, "executed_count": 0}],
        [],
    )
    refused = namespace["checked_plan"](
        ["UP"],
        [{"x": 1}],
        lambda: next(observations),
    )
    assert refused["status"] == "refused"
    assert calls == [["UP"]]

    namespace, observations, calls = checked_plan_namespace(
        [{"executed": True, "level_completed": True}],
        [],
    )
    terminal = namespace["checked_plan"](
        ["UP"],
        [{"x": 1}],
        lambda: next(observations),
    )
    assert terminal["status"] == "level_completed"


def test_invalid_contracts_fail_before_execution():
    namespace, _, calls = checked_plan_namespace([], [])

    try:
        namespace["checked_plan"]([], [], lambda: {})
    except ValueError:
        pass
    else:
        raise AssertionError("empty plan must fail")

    try:
        namespace["checked_plan"](["UP"], [{}], lambda: {})
    except ValueError:
        pass
    else:
        raise AssertionError("empty expectation must fail")
    assert calls == []


class FakeToolAgent:
    def __init__(self):
        self._system_prompt = "BASE SYSTEM"

    def _retained_sources(self):
        return ["def user_helper():\n    return 1\n"]


def test_install_exposes_helper_and_prompt_guidance():
    tool_agent = type("TestToolAgent", (FakeToolAgent,), {})
    module = SimpleNamespace(ToolAgent=tool_agent)
    status = install_checked_plan(module)
    agent = tool_agent()

    sources = agent._retained_sources()
    assert status["installed"] is True
    assert CHECKED_PLAN_SOURCE in sources
    assert "def user_helper():" in sources[-1]
    assert CHECKED_PLAN_GUIDANCE in agent._system_prompt
