from __future__ import annotations

import unittest

from src.build_arc3_public_low_budget_dataset import _candidate_controls


class BuildPublicLowBudgetDatasetTests(unittest.TestCase):
    def test_candidate_controls_preserve_action_order(self) -> None:
        self.assertEqual(
            _candidate_controls({4, 1, 5, 7, 6}),
            ["UP", "RIGHT", "SPACE", "ACTION7"],
        )

    def test_candidate_controls_ignore_unavailable_and_mouse(self) -> None:
        self.assertEqual(_candidate_controls({2, 3, 6}), ["DOWN", "LEFT"])


if __name__ == "__main__":
    unittest.main()
