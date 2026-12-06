"""Integration test for fork and retry through the ToolAgent wrapper."""

from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.arc3_level1_retry_probe import (
    ProbeConstraintError,
    ProbeConfig,
    install_hypothesis_probe,
)


class ForkRetryIntegrationTests(unittest.TestCase):
    def test_fork_probe_and_retry_compose_in_one_wrapper(self) -> None:
        class ToolAgent:
            def analyze(self, state_path, *args, **kwargs):
                self._history_messages = getattr(
                    self,
                    "_history_messages",
                    [],
                ) + [
                    {
                        "role": "assistant",
                        "reasoning": (
                            "Goal hypothesis: move the active object.\n"
                            "Alternative hypothesis: activate the switch.\n"
                            "Expected observation: a local change.\n"
                            "Discriminating action: choose one visible probe."
                        ),
                    }
                ]
                return "analyzed"

            def _ensure_session(self, state_path):
                self.session_path = state_path

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return list(value)

        current = np.zeros((8, 8), dtype=np.int16)
        start = current.copy()
        history = [
            SimpleNamespace(
                action="UP",
                frame=SimpleNamespace(grid=current.copy()),
            ),
            SimpleNamespace(
                action="DOWN",
                frame=SimpleNamespace(grid=current.copy()),
            ),
        ]
        config = ProbeConfig(
            no_progress_actions=50,
            repeat_actions=180,
            max_probes_per_level=2,
            early_fork_enabled=True,
            early_fork_actions=8,
            cycle_trigger_enabled=False,
            level1_retry_enabled=True,
            level1_retry_actions=140,
        )
        status = install_hypothesis_probe(
            ToolAgent,
            config=config,
            strict=True,
            frame_loader=lambda _: (
                SimpleNamespace(grid=current.copy()),
                history,
            ),
        )
        self.assertTrue(status["installed"])
        agent = ToolAgent()
        agent._last_step_summary = None
        agent.analyze(Path("/tmp/game/state.pkl"), valid_actions=["UP", "LEFT"])
        agent._build_user_prompt()

        agent._last_step_summary = {"end_action_num": 8, "level": 1}
        agent.analyze(Path("/tmp/game/state.pkl"), valid_actions=["UP", "LEFT"])
        prompt = agent._build_user_prompt()
        self.assertIn("earliest point", prompt)
        self.assertEqual(agent._normalize_python_actions(["UP"]), ["UP"])

        current[2, 2] = 1
        agent._last_step_summary = {"end_action_num": 50, "level": 1}
        agent.analyze(Path("/tmp/game/state.pkl"), valid_actions=["UP", "LEFT"])
        prompt = agent._build_user_prompt()
        self.assertIn("many actions without completion", prompt)
        self.assertEqual(agent._normalize_python_actions(["LEFT"]), ["LEFT"])

        current[2, 3] = 2
        agent._last_step_summary = {"end_action_num": 140, "level": 1}
        agent.analyze(Path("/tmp/game/state.pkl"), valid_actions=["UP", "LEFT"])
        prompt = agent._build_user_prompt()
        self.assertIn("one clean board attempt", prompt)
        with self.assertRaises(ProbeConstraintError):
            agent._normalize_python_actions(["UP"])
        self.assertEqual(
            agent._normalize_python_actions(["RESET"]),
            ["RESET"],
        )

        current[:] = start
        agent._last_step_summary = {
            "end_action_num": 141,
            "level": 1,
            "executed_actions": ["RESET"],
        }
        agent.analyze(Path("/tmp/game/state.pkl"), valid_actions=["UP", "LEFT"])
        prompt = agent._build_user_prompt()
        self.assertIn("LEVEL-1 RETRY STARTED", prompt)
        self.assertIn("failed interpretation", prompt)
        self.assertEqual(
            agent._hip_controller.status.level1_retry_triggers,
            1,
        )
        self.assertEqual(
            agent._hip_controller.status.early_fork_triggers,
            1,
        )
        self.assertEqual(
            agent._hip_controller.status.level1_reset_visible_restores,
            1,
        )


if __name__ == "__main__":
    unittest.main()
