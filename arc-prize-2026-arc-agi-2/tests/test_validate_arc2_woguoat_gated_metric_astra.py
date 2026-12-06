"""Tests for the gated-metric-Astra candidate."""

from __future__ import annotations

import unittest

from src.build_arc2_woguoat_gated_metric_astra_candidate import build
from src.validate_arc2_woguoat_gated_metric_astra_candidate import validate


class GatedMetricAstraCandidateTests(unittest.TestCase):
    def test_build_and_validate(self) -> None:
        manifest = build()
        report = validate()
        self.assertTrue(report["ok"], report)
        self.assertEqual(manifest["treatment_cells"], 15)
        self.assertFalse(any(manifest["authorization"].values()))


if __name__ == "__main__":
    unittest.main()

