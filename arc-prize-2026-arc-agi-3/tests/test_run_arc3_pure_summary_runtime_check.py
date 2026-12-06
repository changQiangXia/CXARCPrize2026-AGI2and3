"""Runtime checks for the patched pure summary/current harness."""

from __future__ import annotations

import unittest

from src.run_arc3_pure_summary_runtime_check import run_checks


class PureSummaryRuntimeTests(unittest.TestCase):
    def test_replacement_and_compaction_paths(self) -> None:
        report = run_checks()
        self.assertTrue(report["replacement"]["ok"])
        self.assertTrue(report["compaction"]["ok"])
        self.assertTrue(report["bounded_replacement"]["ok"])
        self.assertTrue(report["balanced_replacement"]["ok"])
        self.assertEqual(report["replacement"]["history_messages"], 2)
        self.assertEqual(report["compaction"]["history_messages"], 4)
        self.assertEqual(report["bounded_replacement"]["summary_max_gen"], 4096)
        self.assertEqual(
            report["balanced_replacement"]["summary_interval"],
            12288,
        )


if __name__ == "__main__":
    unittest.main()
