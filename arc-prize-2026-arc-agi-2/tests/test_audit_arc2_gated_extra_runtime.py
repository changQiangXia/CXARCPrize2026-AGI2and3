"""Tests for gated extra-view runtime projection."""

from __future__ import annotations

import unittest

from src.audit_arc2_gated_extra_runtime import audit


class GatedExtraRuntimeTests(unittest.TestCase):
    def test_projection_fits_with_margin(self) -> None:
        report = audit()
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["eval_tasks"], 120)
        self.assertLess(
            report["projections"][
                f"extra_ratio_{report['max_extra_ratio']:.3f}"
            ]["budget_fraction"],
            1.0,
        )


if __name__ == "__main__":
    unittest.main()

