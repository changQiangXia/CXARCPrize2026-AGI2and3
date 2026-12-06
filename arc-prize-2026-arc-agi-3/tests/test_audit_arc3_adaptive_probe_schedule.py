"""Tests for the adaptive probe schedule audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_adaptive_probe_schedule import (
    audit_benchmark_payload,
    level_sequences,
)


class AdaptiveProbeScheduleAuditTests(unittest.TestCase):
    def test_adaptive_schedule_separates_repetition_from_coverage(self) -> None:
        repeated = [{"action": {"id": "ACTION4"}}] * 130
        varied = [
            {"action": {"id": f"ACTION{index}"}}
            for index in (1, 2, 3, 4)
        ] * 25
        payload = {
            "game_runs": [
                {
                    "game_id": "game-a",
                    "levels_completed": 2,
                    "actions_per_level": [130, 100, 130],
                    "history": repeated + varied + repeated,
                }
            ]
        }
        levels = level_sequences(payload)
        self.assertEqual(len(levels), 3)
        self.assertTrue(levels[0]["completed"])
        self.assertFalse(levels[2]["completed"])

        report = audit_benchmark_payload(payload)
        fixed = report["policies"]["fixed_60"]
        adaptive = report["policies"]["adaptive_60_else_120"]
        self.assertGreater(
            fixed["on_completed_levels"],
            adaptive["on_completed_levels"],
        )
        self.assertGreaterEqual(
            adaptive["incomplete_levels_triggered"],
            1,
        )
        self.assertEqual(adaptive["early_incomplete_triggers"], 1)
        self.assertEqual(adaptive["early_completed_triggers"], 1)


if __name__ == "__main__":
    unittest.main()
