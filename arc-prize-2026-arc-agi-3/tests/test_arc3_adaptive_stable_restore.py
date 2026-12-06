"""Tests for pressure-validated image restoration after level progress."""

from __future__ import annotations

import unittest

from src.arc3_adaptive_context_budget import (
    AdaptiveContextConfig,
    AdaptiveContextController,
)
from src.arc3_adaptive_stable_restore import install


class StableImageRestoreTests(unittest.TestCase):
    def test_level_progress_keeps_image_until_prompt_observation(self) -> None:
        original = AdaptiveContextController.observe_turn
        had_marker = hasattr(
            AdaptiveContextController,
            "_arc3_stable_level_image_restore",
        )
        try:
            result = install(AdaptiveContextController)
            self.assertTrue(result["installed"])
            controller = AdaptiveContextController(
                AdaptiveContextConfig(
                    min_budget_tokens=64_000,
                    max_budget_tokens=100_000,
                    initial_budget_tokens=80_000,
                    step_tokens=8_000,
                    image_min=4,
                    image_max=10,
                    image_initial=10,
                )
            )
            controller.budget_tokens = 80_000
            controller.image_scale = 4
            observation = controller.observe_turn(
                generated_tokens=5_000,
                elapsed_seconds=20.0,
                level=2,
                level_transition=True,
                action_num=20,
            )
            self.assertEqual(controller.budget_tokens, 88_000)
            self.assertEqual(controller.image_scale, 4)
            self.assertEqual(observation["image_scale"], 4)
            self.assertEqual(
                controller.last_reason,
                "level_progress_keep_context",
            )
            second = install(AdaptiveContextController)
            self.assertEqual(second["reason"], "already_installed")
        finally:
            AdaptiveContextController.observe_turn = original
            if not had_marker:
                delattr(
                    AdaptiveContextController,
                    "_arc3_stable_level_image_restore",
                )

    def test_prompt_observation_can_still_restore_image(self) -> None:
        original = AdaptiveContextController.observe_turn
        had_marker = hasattr(
            AdaptiveContextController,
            "_arc3_stable_level_image_restore",
        )
        try:
            install(AdaptiveContextController)
            controller = AdaptiveContextController(
                AdaptiveContextConfig(
                    min_budget_tokens=64_000,
                    max_budget_tokens=100_000,
                    initial_budget_tokens=80_000,
                    step_tokens=8_000,
                    image_min=4,
                    image_max=10,
                    image_initial=10,
                )
            )
            controller.image_scale = 4
            changed = controller.observe_prompt(
                prompt_tokens=50_000,
                image_tokens=2_000,
            )
            self.assertTrue(changed)
            self.assertEqual(controller.image_scale, 6)
        finally:
            AdaptiveContextController.observe_turn = original
            if not had_marker:
                delattr(
                    AdaptiveContextController,
                    "_arc3_stable_level_image_restore",
                )


if __name__ == "__main__":
    unittest.main()
