"""Tests for the one-shot level-1 RESET retry checkpoint."""

from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.arc3_level1_retry_probe import (
    HypothesisProbeController,
    ProbeConfig,
    ProbeConstraintError,
    install_hypothesis_probe,
    render_probe_prompt,
)


def _config(**overrides) -> ProbeConfig:
    values = {
        "no_progress_actions": 1_000,
        "cycle_trigger_enabled": False,
        "early_fork_enabled": False,
        "level1_retry_enabled": True,
        "level1_retry_actions": 75,
    }
    values.update(overrides)
    return ProbeConfig(**values)


class Level1RetryTests(unittest.TestCase):
    def test_default_budget_is_140_actions(self) -> None:
        config = ProbeConfig()
        self.assertTrue(config.level1_retry_enabled)
        self.assertEqual(config.level1_retry_actions, 140)

    def test_retry_triggers_once_after_budget(self) -> None:
        controller = HypothesisProbeController(_config())
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 74, "level": 1}
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 75, "level": 1}
            ),
            "level1_retry",
        )
        self.assertTrue(controller.level1_retry_used)
        self.assertEqual(controller.status.level1_retry_triggers, 1)

    def test_non_reset_action_is_rejected_then_reset_accepted(self) -> None:
        controller = HypothesisProbeController(_config())
        controller.before_turn({"end_action_num": 75, "level": 1})
        with self.assertRaises(ProbeConstraintError):
            controller.check_actions(["UP"])
        self.assertEqual(controller.status.level1_retry_action_blocks, 1)
        controller.check_actions(["RESET"])
        self.assertTrue(controller.level1_retry_reset_executed)
        self.assertEqual(controller.status.level1_retry_resets_executed, 1)

    def test_reset_rebases_attempt_without_second_retry(self) -> None:
        controller = HypothesisProbeController(_config())
        controller.before_turn({"end_action_num": 75, "level": 1})
        controller.check_actions(["RESET"])
        self.assertIsNone(
            controller.before_turn(
                {
                    "end_action_num": 76,
                    "level": 1,
                    "executed_actions": ["RESET"],
                }
            )
        )
        self.assertEqual(controller.level_action_start, 76)
        self.assertEqual(controller.probes_this_level, 0)
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 151, "level": 1}
            )
        )

    def test_visible_reset_is_verified(self) -> None:
        start = np.zeros((6, 6), dtype=np.int16)
        changed = start.copy()
        changed[2, 2] = 1
        for result, expected_restore, expected_mismatch in (
            (start, 1, 0),
            (changed, 0, 1),
        ):
            controller = HypothesisProbeController(
                _config(level1_retry_actions=1)
            )
            controller.note_visible_frame(start)
            controller.before_turn(
                {"end_action_num": 1, "level": 1}
            )
            controller.check_actions(["RESET"])
            controller.note_visible_frame(result)
            self.assertEqual(
                controller.status.level1_reset_visible_restores,
                expected_restore,
            )
            self.assertEqual(
                controller.status.level1_reset_visible_mismatches,
                expected_mismatch,
            )

    def test_failed_goal_is_injected_once_after_reset(self) -> None:
        controller = HypothesisProbeController(
            _config(level1_retry_actions=1)
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 1, "level": 1}
            ),
            "level1_retry",
        )
        controller.capture_checkpoint_text(
            "Goal hypothesis: move the red block right.\n"
            "Alternative hypothesis: activate the switch."
        )
        controller.check_actions(["RESET"])
        controller.before_turn(
            {
                "end_action_num": 2,
                "level": 1,
                "executed_actions": ["RESET"],
            }
        )
        followup = controller.take_retry_followup()
        self.assertIn("move the red block right", followup)
        self.assertIn("counterexample", followup)
        self.assertIsNone(controller.take_retry_followup())
        self.assertEqual(
            controller.status.level1_retry_followups_injected,
            1,
        )

    def test_level_two_never_retries(self) -> None:
        controller = HypothesisProbeController(_config())
        self.assertIsNone(
            controller.before_turn(
                {
                    "end_action_num": 75,
                    "level": 2,
                    "level_transition": True,
                }
            )
        )
        self.assertEqual(controller.status.level1_retry_triggers, 0)

    def test_retry_survives_full_early_probe_budget(self) -> None:
        controller = HypothesisProbeController(
            _config(
                early_fork_enabled=True,
                no_progress_actions=50,
                max_probes_per_level=2,
                level1_retry_actions=150,
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 4, "level": 1}
            ),
            None,
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 8, "level": 1}
            ),
            "early_fork",
        )
        controller.check_actions(["UP"])
        controller.record_probe_observation({"effect": "local_change"})
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 50, "level": 1}
            ),
            "no_progress",
        )
        controller.check_actions(["LEFT"])
        controller.record_probe_observation({"effect": "local_change"})
        self.assertEqual(controller.probes_this_level, 2)
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 150, "level": 1}
            ),
            "level1_retry",
        )

    def test_staged_retry_triggers_early_on_stagnation(self) -> None:
        controller = HypothesisProbeController(
            _config(
                level1_retry_actions=170,
                level1_retry_staged_enabled=True,
                level1_retry_early_actions=120,
                level1_retry_stagnation_threshold=0.25,
            )
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 119, "level": 1}
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 120, "level": 1},
                recent_effects=(
                    ["noop"] * 5 + ["local_change"] * 15
                ),
            ),
            "level1_retry",
        )
        self.assertEqual(
            controller.status.level1_retry_stage_early_triggers,
            1,
        )
        self.assertEqual(
            controller.status.level1_retry_stage_last_rate,
            0.25,
        )

    def test_staged_retry_falls_back_to_late_threshold(self) -> None:
        controller = HypothesisProbeController(
            _config(
                level1_retry_actions=170,
                level1_retry_staged_enabled=True,
                level1_retry_early_actions=120,
                level1_retry_stagnation_threshold=0.25,
            )
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 120, "level": 1},
                recent_effects=(
                    ["noop"] * 4 + ["local_change"] * 16
                ),
            )
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 169, "level": 1}
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 170, "level": 1}
            ),
            "level1_retry",
        )
        self.assertEqual(
            controller.status.level1_retry_stage_checks,
            1,
        )
        self.assertEqual(
            controller.status.level1_retry_stage_fallbacks,
            1,
        )

    def test_staged_checkpoint_is_evaluated_only_once(self) -> None:
        controller = HypothesisProbeController(
            _config(
                level1_retry_actions=170,
                level1_retry_staged_enabled=True,
                level1_retry_early_actions=120,
                level1_retry_stagnation_threshold=0.25,
            )
        )
        controller.before_turn(
            {"end_action_num": 120, "level": 1},
            recent_effects=["noop"] * 4 + ["local_change"] * 16,
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 130, "level": 1},
                recent_effects=["noop"] * 20,
            )
        )
        self.assertEqual(
            controller.status.level1_retry_stage_early_triggers,
            0,
        )

    def test_staged_retry_requires_the_full_evidence_window(self) -> None:
        controller = HypothesisProbeController(
            _config(
                level1_retry_actions=170,
                level1_retry_staged_enabled=True,
                level1_retry_early_actions=120,
                level1_retry_stagnation_threshold=0.25,
                level1_retry_stagnation_window=20,
            )
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 120, "level": 1},
                recent_effects=["noop"] * 5,
            )
        )
        self.assertEqual(
            controller.status.level1_retry_stage_insufficient_history,
            1,
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 130, "level": 1},
                recent_effects=["noop"] * 20,
            )
        )

    def test_staged_environment_policy_parses(self) -> None:
        config = ProbeConfig.from_env(
            {
                "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
                "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
            }
        )
        self.assertTrue(config.level1_retry_staged_enabled)
        self.assertEqual(config.level1_retry_early_actions, 120)
        self.assertEqual(config.level1_retry_stagnation_threshold, 0.25)
        self.assertEqual(config.level1_retry_stagnation_window, 20)

    def test_retry_prompt_requires_reset(self) -> None:
        prompt = render_probe_prompt("level1_retry", _config())
        self.assertIn("MUST be RESET", prompt)
        self.assertIn("one clean board attempt", prompt)

    def test_installed_probe_passes_staged_frame_effects(self) -> None:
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

        base = np.zeros((8, 8), dtype=np.int16)
        frames = [base.copy() for _ in range(6)]
        for index in range(15):
            frame = base.copy()
            frame[3, 3] = index % 2 + 1
            frames.append(frame)
        history = [
            SimpleNamespace(action="UP", frame=SimpleNamespace(
                grid=frame,
                level=1,
            ))
            for frame in frames
        ]
        install_hypothesis_probe(
            ToolAgent,
            config=_config(
                level1_retry_actions=170,
                level1_retry_staged_enabled=True,
                level1_retry_early_actions=120,
                level1_retry_stagnation_threshold=0.25,
            ),
            strict=True,
            frame_loader=lambda _: (
                SimpleNamespace(grid=frames[-1], level=1),
                history,
            ),
        )
        agent = ToolAgent()
        agent._last_step_summary = {
            "end_action_num": 120,
            "level": 1,
        }
        agent.analyze(Path("/tmp/game/state.pkl"))
        prompt = agent._build_user_prompt()
        self.assertIn("MUST be RESET", prompt)
        self.assertEqual(
            agent._hip_controller.status.level1_retry_stage_early_triggers,
            1,
        )


if __name__ == "__main__":
    unittest.main()
