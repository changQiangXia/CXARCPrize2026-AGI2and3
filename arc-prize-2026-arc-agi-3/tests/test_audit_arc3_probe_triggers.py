"""Regression tests for the public hypothesis-probe trigger audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_probe_triggers import (
    DEFAULT_BENCHMARK,
    DEFAULT_EVENTS_DIR,
    DEFAULT_MEMORY_DEV_DIR,
    DEFAULT_MEMORY_VERIFICATION,
    audit_benchmark,
    audit_memory_dev,
    audit_p0_events,
)


class ProbeTriggerAuditTests(unittest.TestCase):
    def test_public_threshold_50_is_near_one_trigger_per_run(self) -> None:
        report = audit_benchmark(DEFAULT_BENCHMARK)
        row = next(
            item
            for item in report["thresholds"]
            if item["threshold_actions"] == 50
        )
        self.assertEqual(report["coverage"]["runs"], 500)
        self.assertEqual(row["triggers"], 515)
        self.assertEqual(row["on_incomplete_levels"], 436)
        self.assertAlmostEqual(row["trigger_rate_per_run"], 1.03)

    def test_p0_event_coverage_is_complete(self) -> None:
        report = audit_p0_events(DEFAULT_EVENTS_DIR)
        self.assertEqual(report["files"], 25)
        self.assertEqual(report["actions"], 3720)
        self.assertEqual(report["level_transitions"], 17)

    def test_memory_dev_exercises_both_trigger_paths(self) -> None:
        report = audit_memory_dev(
            DEFAULT_MEMORY_DEV_DIR,
            DEFAULT_MEMORY_VERIFICATION,
        )
        self.assertEqual(report["context_drains"], 13)
        row = next(
            item
            for item in report["thresholds"]
            if item["threshold_actions"] == 50
        )
        self.assertEqual(row["triggers"], 1)
        self.assertEqual(row["next_batch_sizes"], [5])
        row_120 = next(
            item
            for item in report["thresholds"]
            if item["threshold_actions"] == 120
        )
        self.assertEqual(row_120["triggers"], 0)


if __name__ == "__main__":
    unittest.main()
