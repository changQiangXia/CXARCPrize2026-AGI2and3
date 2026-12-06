"""Tests for simple-program split coverage."""

from __future__ import annotations

import unittest

from src.audit_arc2_simple_program_coverage import audit


class SimpleProgramCoverageTests(unittest.TestCase):
    def test_coverage_is_exact_and_nonzero_on_provided_test(self) -> None:
        report = audit()
        self.assertEqual(report["splits"]["training"]["misses"], [])
        self.assertEqual(report["splits"]["evaluation"]["misses"], [])
        self.assertEqual(report["splits"]["provided_test"]["misses"], [])
        self.assertGreaterEqual(
            report["splits"]["provided_test"]["applicable_count"],
            6,
        )
        self.assertEqual(
            report["decision"],
            "advance_to_local_ttt_integration",
        )


if __name__ == "__main__":
    unittest.main()

