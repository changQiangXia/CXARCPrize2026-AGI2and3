"""Tests for the top3 posterior gate audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_top3_posterior_gate import posterior_mass


class Top3PosteriorGateTests(unittest.TestCase):
    def test_diffuse_history_has_lower_mass(self) -> None:
        diffuse, _, _ = posterior_mass(
            ["UP", "DOWN", "LEFT", "RIGHT", "INTERACT"] * 10
        )
        concentrated, _, _ = posterior_mass(
            ["UP"] * 30 + ["DOWN"] * 8 + ["INTERACT"] * 7
        )
        self.assertLess(diffuse, 0.8)
        self.assertGreater(concentrated, 0.8)

    def test_click_and_reset_are_excluded(self) -> None:
        mass, ranked, support = posterior_mass(
            ["UP", "MOUSE(ROW=1, COL=2)", "RESET", "UP"]
        )
        self.assertEqual(ranked, ["UP"])
        self.assertEqual(support, 2)
        self.assertGreater(mass, 0.0)


if __name__ == "__main__":
    unittest.main()
