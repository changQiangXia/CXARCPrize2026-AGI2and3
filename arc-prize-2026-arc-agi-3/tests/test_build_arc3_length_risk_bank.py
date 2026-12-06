"""Tests for the matched ARC3 length/context risk bank."""

from __future__ import annotations

import unittest

from src.build_arc3_length_risk_bank import build_bank


class LengthRiskBankTests(unittest.TestCase):
    def test_startup_run_exposes_length_events_and_controls(self) -> None:
        report = build_bank()
        self.assertEqual(report["game_count"], 10)
        self.assertEqual(report["length_events"], 7)
        self.assertEqual(report["length_recovered_with_tool_calls"], 7)
        self.assertEqual(report["length_completion_tokens"], 86_016)
        self.assertEqual(len(report["matched_controls"]), 7)
        self.assertEqual(
            sum(
                row["selection"] == "positive"
                for row in report["selected_cases"]
            ),
            7,
        )
        self.assertEqual(
            sum(
                row["selection"] == "matched_control"
                for row in report["selected_cases"]
            ),
            12,
        )


if __name__ == "__main__":
    unittest.main()
