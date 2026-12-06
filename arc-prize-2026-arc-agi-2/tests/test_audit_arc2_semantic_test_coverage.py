"""Tests for semantic-expert split coverage."""

from __future__ import annotations

import unittest

from src.audit_arc2_semantic_test_coverage import audit


class SemanticCoverageTests(unittest.TestCase):
    def test_public_gain_does_not_imply_hidden_coverage(self) -> None:
        report = audit()
        self.assertEqual(
            report["splits"]["evaluation"]["applicable_count"],
            1,
        )
        self.assertEqual(
            report["splits"]["test"]["applicable_count"],
            0,
        )
        self.assertEqual(
            report["astra_expert"]["confident_count"],
            0,
        )
        self.assertFalse(
            report["checks"]["provided_test_coverage_positive"]
        )
        self.assertEqual(
            report["decision"],
            "reject_no_provided_test_coverage",
        )
        self.assertEqual(
            report["test_provenance"]["tasks_overlapping_training"],
            240,
        )


if __name__ == "__main__":
    unittest.main()
