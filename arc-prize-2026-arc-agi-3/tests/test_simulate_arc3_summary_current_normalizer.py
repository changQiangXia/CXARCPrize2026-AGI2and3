"""Tests for deterministic CURRENT summary repair simulation."""

from __future__ import annotations

import unittest

from src.simulate_arc3_summary_current_normalizer import build_report


class SummaryCurrentNormalizerSimulationTests(unittest.TestCase):
    def test_simulation_passes_both_fact_and_length_gates(self) -> None:
        report = build_report()
        for panel in ("dev", "holdout"):
            metrics = report["panels"][panel]["metrics"]
            self.assertGreater(metrics["fact_recall"]["delta"], 0)
            self.assertGreater(
                metrics["fact_recall"]["bootstrap_95"][0],
                0,
            )
            self.assertLess(metrics["summary_chars"]["delta"], 60)
            consistency = report["panels"][panel]["runtime_consistency"]
            self.assertEqual(
                consistency["status_contradictions_after"],
                [],
            )
            self.assertEqual(
                consistency["contract_missing_after"],
                [],
            )


if __name__ == "__main__":
    unittest.main()
