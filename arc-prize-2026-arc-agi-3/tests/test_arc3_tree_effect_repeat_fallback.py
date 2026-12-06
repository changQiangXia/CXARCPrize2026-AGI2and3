from __future__ import annotations

import threading
from types import SimpleNamespace

from src.arc3_tree_repeat_fallback import install_repeat_fallback


class FakeAdvisor:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._status = {}
        self.events = []

    def _write_status(self) -> None:
        pass

    def _log(self, game, payload) -> None:
        self.events.append((game, payload))


class FakeStepOwner:
    def __init__(self) -> None:
        self.requests = []
        self.result = {
            "executed": True,
            "executed_count": 1,
            "board_changed": False,
            "gameplay_changed": False,
        }

    def step_env(self, request):
        self.requests.append(request)
        return self.result


class FakeToolAgent:
    def __init__(self) -> None:
        self._system_prompt = "BASE SYSTEM"
        self._arc3_tree_last_margin = 0.0
        self.next_action = "UP"
        self.owner = FakeStepOwner()

    def _build_user_prompt(self, action_num, **kwargs):
        return "BASE PROMPT"

    def analyze(
        self,
        state_path,
        action_num,
        valid_actions=None,
        step_env=None,
        **kwargs,
    ):
        del state_path, action_num, valid_actions, kwargs
        self.last_step_env = step_env
        return step_env(
            {
                "actions": [{"action": self.next_action}],
            }
        )


def fake_agent_module():
    advisor = FakeAdvisor()
    test_tool_agent = type(
        "TestToolAgent",
        (FakeToolAgent,),
        {},
    )
    module = SimpleNamespace(
        ToolAgent=test_tool_agent,
        _arc3_tree_advisor=advisor,
    )
    return module, advisor


def test_repeat_noop_is_replaced_once_before_execution():
    module, advisor = fake_agent_module()
    install_repeat_fallback(module)
    agent = module.ToolAgent()
    agent._arc3_tree_game = "g50t"
    agent._arc3_tree_last_margin = 0.2

    agent.analyze("state.json", 1, step_env=agent.owner.step_env)
    agent._arc3_tree_fallback_action = "LEFT"
    agent.analyze("state.json", 2, step_env=agent.owner.step_env)

    assert agent.owner.requests[0]["actions"] == [{"action": "UP"}]
    assert agent.owner.requests[1]["actions"] == [{"action": "LEFT"}]
    assert advisor._status["repeat_fallback_replacements"] == 1
    assert advisor.events[0][0] == "g50t"
    assert advisor.events[0][1]["from_action"] == "UP"
    assert advisor.events[0][1]["to_action"] == "LEFT"


def test_no_replacement_without_confirmed_noop():
    module, advisor = fake_agent_module()
    install_repeat_fallback(module)
    agent = module.ToolAgent()
    agent.owner.result = {
        "executed": True,
        "executed_count": 1,
        "board_changed": True,
        "gameplay_changed": True,
    }
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)
    agent._arc3_tree_fallback_action = "LEFT"
    agent.analyze("state.json", 2, step_env=agent.owner.step_env)

    assert agent.owner.requests[1]["actions"] == [{"action": "UP"}]
    assert advisor._status["repeat_fallback_replacements"] == 0


def test_different_action_is_not_replaced():
    module, advisor = fake_agent_module()
    install_repeat_fallback(module)
    agent = module.ToolAgent()
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)
    agent._arc3_tree_fallback_action = "LEFT"
    agent.next_action = "RIGHT"
    agent.analyze("state.json", 2, step_env=agent.owner.step_env)

    assert agent.owner.requests[1]["actions"] == [{"action": "RIGHT"}]
    assert advisor._status["repeat_fallback_replacements"] == 0


def test_prompt_derives_tiered_candidate_and_restores_base():
    module, _ = fake_agent_module()
    install_repeat_fallback(module)
    agent = module.ToolAgent()
    agent._arc3_tree_last_margin = 0.25
    agent._system_prompt = (
        "BASE SYSTEM\n\n"
        "Previous action caused no visible change. "
        "Highest immediate-effect candidates: LEFT, DOWN. "
        "Test one before repeating that no-op."
    )

    assert agent._build_user_prompt(1) == "BASE PROMPT"
    assert agent._arc3_tree_fallback_action == "LEFT"

    agent._system_prompt = "BASE SYSTEM"
    agent._arc3_tree_last_margin = 0.0
    assert agent._build_user_prompt(2) == "BASE PROMPT"
    assert agent._arc3_tree_fallback_action == ""


def test_bound_method_owner_is_preserved_for_guard_installation():
    module, _ = fake_agent_module()
    install_repeat_fallback(module)
    agent = module.ToolAgent()
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)

    assert getattr(agent.last_step_env, "__self__", None) is agent.owner
