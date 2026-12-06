"""Tests for the stacked early-fork plus mixed-click probe."""

from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import src.arc3_operator_stack_probe as operator_stack


class OperatorStackConfigTests(unittest.TestCase):
    def test_mixed_click_defaults_on_and_has_control_switch(self) -> None:
        self.assertTrue(operator_stack.ProbeConfig().mixed_click_with_controls)
        disabled = operator_stack.ProbeConfig.from_env(
            {"ARC3_HP_MIXED_CLICK": "0"}
        )
        self.assertFalse(disabled.mixed_click_with_controls)

    def test_install_passes_mixed_click_switch_to_arbitration(self) -> None:
        captured = {}

        def fake_arbitration(
            board,
            effects,
            **kwargs,
        ):
            captured.update(kwargs)
            board.setdefault("probe_candidates", {}).update(
                {
                    "action_probes": ["UP"],
                    "coordinate_probes_rc": [],
                    "primary_modality": "controls",
                }
            )
            return board

        class ToolAgent:
            def _ensure_session(self, state_path):
                return None

            def analyze(self, state_path, *args, **kwargs):
                return "analyzed"

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return list(value)

        board = [[0] * 8 for _ in range(8)]
        history = [
            SimpleNamespace(
                action="UP",
                frame=SimpleNamespace(grid=board),
            ),
            SimpleNamespace(
                action="DOWN",
                frame=SimpleNamespace(grid=board),
            ),
        ]
        config = operator_stack.ProbeConfig(
            no_progress_actions=1_000,
            cycle_trigger_enabled=False,
            mixed_click_with_controls=False,
        )
        with mock.patch.object(
            operator_stack,
            "arbitrate_probe_modalities",
            side_effect=fake_arbitration,
        ):
            operator_stack.install_hypothesis_probe(
                ToolAgent,
                config=config,
                strict=True,
                frame_loader=lambda _: (
                    SimpleNamespace(grid=board),
                    history,
                ),
            )
            agent = ToolAgent()
            agent._last_step_summary = {
                "end_action_num": 4,
                "level": 1,
            }
            agent.analyze(
                Path("/tmp/game/state.pkl"),
                valid_actions=["UP", "MOUSE"],
            )
        self.assertEqual(
            captured.get("expose_click_with_controls"),
            False,
        )


if __name__ == "__main__":
    unittest.main()
