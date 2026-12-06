from __future__ import annotations

import time
from types import SimpleNamespace

from src.arc3_strategy_audit import (
    STRATEGY_AUDIT_PROMPT,
    audit_due,
    install,
)
from src.audit_arc3_strategy_audit_exposure import simulate_exposure


class _Agent:
    def analyze(
        self,
        state_path,
        action_num,
        valid_actions=None,
        step_env=None,
        transcript_path=None,
        analysis_step=None,
        runtime_state_source=None,
    ):
        return self._build_user_prompt(action_num)

    def _build_user_prompt(self, action_num):
        return f"base prompt {action_num}"


class _BoundStep:
    def __init__(self, session):
        self.__self__ = session

    def __call__(self):
        return {}


def _host(*, started_at: float, limit: float = 100.0):
    session = SimpleNamespace(
        started_at=started_at,
        solver=SimpleNamespace(max_runtime_s_per_game=limit),
    )
    return _BoundStep(session), session


def test_strategy_audit_injects_once_and_then_drains(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "src.arc3_strategy_audit._STATUS_PATH",
        tmp_path / "status.json",
    )
    agent_class = type("WrappedAgent", (_Agent,), {})
    step_env, _ = _host(started_at=time.monotonic() - 30)
    state = SimpleNamespace(
        current_frame=SimpleNamespace(level=1),
    )
    status = install(agent_class, fraction=0.25)
    assert status["installed"] is True
    agent = agent_class()
    first = agent.analyze(
        "state.json",
        1,
        step_env=step_env,
        runtime_state_source=lambda: state,
    )
    second = agent.analyze(
        "state.json",
        2,
        step_env=step_env,
        runtime_state_source=lambda: state,
    )
    assert STRATEGY_AUDIT_PROMPT in first
    assert STRATEGY_AUDIT_PROMPT not in second


def test_level_change_resets_strategy_clock():
    agent = _Agent()
    step_env, session = _host(started_at=100.0)
    state = SimpleNamespace(current_frame=SimpleNamespace(level=1))
    due, reason = audit_due(
        agent,
        step_env,
        lambda: state,
        fraction=0.25,
        now=130.0,
    )
    assert (due, reason) == (True, "due")
    state.current_frame.level = 2
    due, reason = audit_due(
        agent,
        step_env,
        lambda: state,
        fraction=0.25,
        now=131.0,
    )
    assert (due, reason) == (False, "not_due")
    assert agent._arc3_strategy_audit_level == 2
    assert session.solver.max_runtime_s_per_game == 100.0


def test_missing_host_fails_open():
    agent = _Agent()
    state = SimpleNamespace(current_frame=SimpleNamespace(level=1))
    due, reason = audit_due(
        agent,
        None,
        lambda: state,
        fraction=0.25,
        now=130.0,
    )
    assert (due, reason) == (False, "host_unavailable")


def test_exposure_replay_resets_after_injection_and_level_change():
    actions = [
        {"action_num": 1, "action_name": "UP", "level": 1},
        {"action_num": 2, "action_name": "DOWN", "level": 1},
        {"action_num": 3, "action_name": "LEFT", "level": 1},
        {"action_num": 4, "action_name": "RIGHT", "level": 2},
    ]
    history = [
        {"wallclock_seconds": 150.0},
        {"wallclock_seconds": 200.0},
        {"wallclock_seconds": 260.0},
        {"wallclock_seconds": 300.0},
    ]
    result = simulate_exposure(
        actions,
        history,
        runtime_limit_seconds=400.0,
        fraction=0.25,
    )
    assert result["count"] == 1
    assert result["injections"][0]["action_num"] == 2
    assert result["level_resets"] == 1
