"""Tests for zero-tool length retry exposure audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_length_retry_exposure import build_report


class LengthRetryExposureTests(unittest.TestCase):
    def test_startup_control_has_seven_recovered_length_failures(self) -> None:
        report = build_report()
        summary = report["runs"]["arc3_memory_v3_startup_hardened_v1"][
            "summary"
        ]
        self.assertEqual(summary["count"], 7)
        self.assertEqual(summary["total_length_completion_tokens"], 86_016)
        self.assertEqual(summary["recovered_with_tool_calls"], 7)
        self.assertEqual(
            summary["affected_games"],
            ["ar25", "lp85", "r11l", "re86", "tu93"],
        )


if __name__ == "__main__":
    unittest.main()
