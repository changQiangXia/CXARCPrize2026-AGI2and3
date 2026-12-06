"""Tests for matched source identity across adaptive profile variants."""

from __future__ import annotations

import unittest

from src.audit_arc3_adaptive_variants import audit


class AdaptiveVariantIdentityTests(unittest.TestCase):
    def test_only_profile_cell_differs(self) -> None:
        report = audit()
        self.assertTrue(report["ok"])
        for profile in ("adaptive_floor", "adaptive"):
            comparison = report["comparisons"][profile]
            self.assertEqual(len(comparison["differing_cells"]), 1)
            self.assertEqual(comparison["disallowed_cells"], [])
            self.assertTrue(
                comparison["runtime_cells_identical_beyond_default_profile"]
            )


if __name__ == "__main__":
    unittest.main()
