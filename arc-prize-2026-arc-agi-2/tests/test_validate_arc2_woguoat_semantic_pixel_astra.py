"""Tests for the semantic/pixel/Astra candidate."""

from __future__ import annotations

import unittest

from src.build_arc2_woguoat_semantic_pixel_astra_candidate import build
from src.validate_arc2_woguoat_semantic_pixel_astra_candidate import validate


class SemanticPixelAstraCandidateTests(unittest.TestCase):
    def test_build_and_validate(self) -> None:
        manifest = build()
        report = validate()
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["compiled_writefile_cells"], [3, 4, 5, 6, 7, 9, 10, 11, 12])
        self.assertFalse(
            any(manifest["authorization"].values())
        )
        self.assertEqual(manifest["treatment_cells"], 15)


if __name__ == "__main__":
    unittest.main()

