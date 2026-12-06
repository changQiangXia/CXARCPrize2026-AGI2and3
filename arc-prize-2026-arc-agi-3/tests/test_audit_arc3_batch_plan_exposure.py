"""Tests for ARC3 multi-action plan exposure."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.audit_arc3_batch_plan_exposure import audit_run, build_report


class BatchPlanExposureTests(unittest.TestCase):
    def test_startup_run_shows_plan_exposure(self) -> None:
        report = build_report()
        startup = report["runs"]["arc3_memory_v3_startup_hardened_v1"]["summary"]
        self.assertEqual(startup["games"], 10)
        self.assertEqual(startup["matched_turns"], 796)
        self.assertEqual(startup["action_bearing_turns"], 563)
        self.assertEqual(startup["multi_action_turns"], 378)
        self.assertEqual(startup["total_actions"], 3580)
        self.assertEqual(startup["batch_actions"], 3395)
        self.assertAlmostEqual(
            startup["multi_action_fraction_all_turns"],
            378 / 796,
        )
        self.assertAlmostEqual(
            startup["multi_action_fraction_action_bearing"],
            378 / 563,
        )
        self.assertAlmostEqual(
            startup["batch_action_fraction"],
            3395 / 3580,
        )

    def test_empty_run_reports_zero_exposure(self) -> None:
        with TemporaryDirectory() as temporary:
            report = audit_run(Path(temporary))
        self.assertEqual(report["summary"]["matched_turns"], 0)
        self.assertEqual(report["summary"]["total_actions"], 0)


if __name__ == "__main__":
    unittest.main()
