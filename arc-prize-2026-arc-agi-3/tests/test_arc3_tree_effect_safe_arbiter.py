from __future__ import annotations

import threading
from types import SimpleNamespace

from src.arc3_tree_effect_safe_arbiter import install_safe_arbiter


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
            "board_changed": True,
            "gameplay_changed": True,
        }

    def step_env(self, request):
        self.requests.append(request)
        return self.result


class FakeToolAgent:
    def __init__(self) -> None:
        self._system_prompt = "BASE SYSTEM"
        self._arc3_tree_last_margin = 0.0
        self.next_action = "UP"
        self.next_actions = None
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
                "actions": (
                    self.next_actions
                    if self.next_actions is not None
                    else [{"action": self.next_action}]
                ),
            }
        )


def fake_agent_module():
    advisor = FakeAdvisor()
    tool_agent = type("TestToolAgent", (FakeToolAgent,), {})
    return (
        SimpleNamespace(
            ToolAgent=tool_agent,
            _arc3_tree_advisor=advisor,
        ),
        advisor,
    )


def test_high_confidence_different_action_is_replaced():
    module, advisor = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent._arc3_tree_game = "dc22"
    agent._arc3_tree_last_margin = 0.25
    agent._arc3_tree_fallback_action = "LEFT"
    agent.next_action = "UP"
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)

    assert agent.owner.requests[0]["actions"] == [{"action": "LEFT"}]
    assert advisor._status["safe_arbiter_high_confidence"] == 1
    assert advisor._status["safe_arbiter_replacements"] == 1


def test_low_margin_non_repeat_passes_through():
    module, advisor = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent._arc3_tree_last_margin = 0.249
    agent._arc3_tree_fallback_action = "LEFT"
    agent.next_action = "UP"
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)

    assert agent.owner.requests[0]["actions"] == [{"action": "UP"}]
    assert advisor._status["safe_arbiter_replacements"] == 0


def test_repeat_noop_is_replaced_even_below_high_confidence():
    module, advisor = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent.owner.result = {
        "executed": True,
        "executed_count": 1,
        "board_changed": False,
        "gameplay_changed": False,
    }
    agent._arc3_tree_last_margin = 0.1
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)

    agent._arc3_tree_fallback_action = "LEFT"
    agent.owner.result = {
        "executed": True,
        "executed_count": 1,
        "board_changed": True,
        "gameplay_changed": True,
    }
    agent.analyze("state.json", 2, step_env=agent.owner.step_env)

    assert agent.owner.requests[1]["actions"] == [{"action": "LEFT"}]
    assert advisor._status["safe_arbiter_repeat_noop"] == 1


def test_mouse_is_never_replaced_by_primitive_arbiter():
    module, advisor = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent._arc3_tree_last_margin = 0.5
    agent._arc3_tree_fallback_action = "LEFT"
    agent.next_action = "MOUSE"
    # The production request would carry row/col. The helper still preserves
    # the requested MOUSE instead of forcing a primitive action.
    agent.owner.step_env = lambda request: (
        agent.owner.requests.append(request)
        or {
            "executed": True,
            "executed_count": 1,
            "board_changed": False,
            "gameplay_changed": False,
        }
    )
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)

    assert agent.owner.requests[0]["actions"] == [{"action": "MOUSE"}]
    assert advisor._status["safe_arbiter_replacements"] == 0


def test_action_batch_always_passes_through():
    module, advisor = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent._arc3_tree_last_margin = 0.5
    agent._arc3_tree_fallback_action = "LEFT"
    agent.next_actions = [
        {"action": "UP"},
        {"action": "DOWN"},
    ]
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)

    assert agent.owner.requests[0]["actions"] == [
        {"action": "UP"},
        {"action": "DOWN"},
    ]
    assert advisor._status["safe_arbiter_replacements"] == 0


def test_prompt_derives_candidate_and_restores_base():
    module, _ = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent._arc3_tree_last_margin = 0.3
    agent._system_prompt = (
        "BASE SYSTEM\n\n"
        "Previous action caused no visible change. "
        "Highest immediate-effect candidates: DOWN, SPACE. "
        "Test one before repeating that no-op."
    )
    assert agent._build_user_prompt(1) == "BASE PROMPT"
    assert agent._arc3_tree_fallback_action == "DOWN"

    agent._system_prompt = "BASE SYSTEM"
    agent._arc3_tree_last_margin = 0.0
    assert agent._build_user_prompt(2) == "BASE PROMPT"
    assert agent._arc3_tree_fallback_action == ""


def test_bound_solver_owner_is_preserved():
    module, _ = fake_agent_module()
    install_safe_arbiter(module)
    agent = module.ToolAgent()
    agent.analyze("state.json", 1, step_env=agent.owner.step_env)
    assert getattr(agent.last_step_env, "__self__", None) is agent.owner
