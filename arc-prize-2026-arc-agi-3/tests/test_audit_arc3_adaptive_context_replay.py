"""Tests for replaying adaptive budget decisions over request logs."""

from __future__ import annotations

import unittest

from src.audit_arc3_adaptive_context_replay import (
    DEFAULT_REQUESTS,
    audit,
)


class AdaptiveContextReplayTests(unittest.TestCase):
    def test_memory_v3_replay_is_complete_and_bounded(self) -> None:
        report = audit(DEFAULT_REQUESTS)
        self.assertEqual(report["summary"]["games"], 10)
        self.assertEqual(report["summary"]["requests"], 573)
        self.assertEqual(report["summary"]["prompt_tokens"], 37_990_006)
        self.assertGreater(report["summary"]["cache_hit_share"], 0.90)
        self.assertGreater(report["summary"]["prompts_over_static_budget"], 0)
        for game in report["games"]:
            adaptive = game["adaptive"]
            self.assertGreaterEqual(adaptive["budget_min"], 65_536)
            self.assertLessEqual(adaptive["budget_max"], 118_272)
            self.assertTrue(
                all(4 <= int(scale) <= 10 for scale in adaptive["image_scale_counts"])
            )


if __name__ == "__main__":
    unittest.main()
