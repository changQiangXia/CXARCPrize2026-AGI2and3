"""Tests for the early-level adaptive image floor."""

from __future__ import annotations

import unittest

from src.arc3_adaptive_context_budget import (
    AdaptiveContextConfig,
    AdaptiveContextController,
)
from src.arc3_adaptive_early_image_floor import install


class EarlyImageFloorTests(unittest.TestCase):
    def test_floor_applies_through_level_three_only(self) -> None:
        original = AdaptiveContextController._set_image_scale
        had_marker = hasattr(
            AdaptiveContextController,
            "_arc3_adaptive_early_image_floor",
        )
        try:
            result = install(AdaptiveContextController)
            self.assertTrue(result["installed"])
            controller = AdaptiveContextController(
                AdaptiveContextConfig(
                    image_min=4,
                    image_max=10,
                    image_initial=10,
                )
            )
            self.assertTrue(
                controller._set_image_scale(4, "test_early_drop")
            )
            self.assertEqual(controller.image_scale, 6)

            controller.last_level = 3
            controller.image_scale = 8
            self.assertTrue(
                controller._set_image_scale(4, "test_level_three_drop")
            )
            self.assertEqual(controller.image_scale, 6)

            controller.last_level = 4
            self.assertTrue(
                controller._set_image_scale(4, "test_level_four_drop")
            )
            self.assertEqual(controller.image_scale, 4)
            self.assertFalse(
                controller._set_image_scale(4, "test_unchanged")
            )
        finally:
            AdaptiveContextController._set_image_scale = original
            if not had_marker:
                delattr(
                    AdaptiveContextController,
                    "_arc3_adaptive_early_image_floor",
                )


if __name__ == "__main__":
    unittest.main()
