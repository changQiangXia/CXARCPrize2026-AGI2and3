"""Tests for the ARC3 level-1 early goal-fork operator."""

from __future__ import annotations

import unittest

from src.arc3_early_fork_probe import (
    HypothesisProbeController,
    ProbeConfig,
    render_probe_prompt,
)


class EarlyForkControllerTests(unittest.TestCase):
    def test_defaults_target_early_level_one(self) -> None:
        config = ProbeConfig()
        self.assertTrue(config.early_fork_enabled)
        self.assertEqual(config.early_fork_actions, 8)
        self.assertTrue(config.early_fork_retry_after_failure)

    def test_level_one_triggers_once_after_eight_actions(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=1_000,
                cycle_trigger_enabled=False,
            )
        )
        for action_num in range(1, 8):
            self.assertIsNone(
                controller.before_turn(
                    {"end_action_num": action_num, "level": 1}
                )
            )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 8, "level": 1}
            ),
            "early_fork",
        )
        controller.check_actions(["RIGHT"])
        controller.record_probe_observation(
            {"effect": "local_change"}
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 9, "level": 1}
            )
        )
        self.assertEqual(controller.status.early_fork_triggers, 1)

    def test_later_levels_do_not_receive_early_fork(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=1_000,
                cycle_trigger_enabled=False,
            )
        )
        controller.before_turn(
            {"end_action_num": 1, "level": 1, "level_transition": True}
        )
        controller.before_turn(
            {
                "end_action_num": 20,
                "level": 2,
                "level_transition": True,
            }
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 24, "level": 2}
            )
        )
        self.assertEqual(controller.status.early_fork_triggers, 0)

    def test_noop_arms_exactly_one_retry(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=1_000,
                cycle_trigger_enabled=False,
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 8, "level": 1}
            ),
            "early_fork",
        )
        controller.check_actions(["UP"])
        controller.record_probe_observation({"effect": "noop"})
        self.assertTrue(controller.early_fork_retry_pending)
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 9, "level": 1}
            ),
            "early_fork_retry",
        )
        controller.check_actions(["LEFT"])
        controller.record_probe_observation({"effect": "noop"})
        self.assertFalse(controller.early_fork_retry_pending)
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 10, "level": 1}
            )
        )
        self.assertEqual(controller.status.early_fork_triggers, 1)
        self.assertEqual(controller.status.early_fork_retry_triggers, 1)
        self.assertEqual(controller.status.early_fork_retries_armed, 1)

    def test_border_only_arms_retry_but_local_change_does_not(self) -> None:
        for effect, expected in (
            ("border_only", True),
            ("local_change", False),
        ):
            controller = HypothesisProbeController(
                ProbeConfig(
                    no_progress_actions=1_000,
                    cycle_trigger_enabled=False,
                )
            )
            self.assertEqual(
                controller.before_turn(
                    {"end_action_num": 8, "level": 1}
                ),
                "early_fork",
            )
            controller.check_actions(["SPACE"])
            controller.record_probe_observation({"effect": effect})
            self.assertEqual(
                controller.early_fork_retry_pending,
                expected,
            )

    def test_retry_respects_two_probe_level_cap(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=1_000,
                cycle_trigger_enabled=False,
                max_probes_per_level=1,
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 8, "level": 1}
            ),
            "early_fork",
        )
        controller.check_actions(["UP"])
        controller.record_probe_observation({"effect": "noop"})
        self.assertFalse(controller.early_fork_retry_pending)
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 9, "level": 1}
            )
        )

    def test_early_prompt_names_contradiction_policy(self) -> None:
        first = render_probe_prompt("early_fork", ProbeConfig())
        retry = render_probe_prompt("early_fork_retry", ProbeConfig())
        self.assertIn("earliest point", first)
        self.assertIn("HUD-only", first)
        self.assertIn("did not occur", retry)
        self.assertIn("exactly ONE environment action", retry)


if __name__ == "__main__":
    unittest.main()
