"""Tests for the zero-parameter metric-consensus selector."""

from __future__ import annotations

import unittest

import numpy as np

from src.arc2_metric_consensus_selector import select_output


def sample(grid, score_aug, beam_score=1.0):
    return {
        "solution": np.asarray(grid),
        "score_aug": list(score_aug),
        "beam_score": beam_score,
    }


class MetricConsensusSelectorTests(unittest.TestCase):
    def test_preserves_attempt1_and_uses_multi_metric_agreement(self) -> None:
        attempt1 = np.zeros((2, 2), dtype=int)
        attempt2 = np.ones((2, 2), dtype=int)
        target = np.full((2, 2), 4, dtype=int)
        wrong = np.full((2, 2), 5, dtype=int)
        pass_a = {
            "target": sample(target, [2.0]),
            "wrong": sample(wrong, [8.0]),
        }
        pass_b = {
            "target": sample(target, [2.0]),
        }
        selected, diagnostics = select_output(
            pass_a=pass_a,
            pass_b=pass_b,
            attempt1=attempt1,
            attempt2=attempt2,
        )
        self.assertTrue(np.array_equal(selected[0], attempt1))
        self.assertTrue(np.array_equal(selected[1], target))
        self.assertTrue(diagnostics["selected_changed_attempt2"])


if __name__ == "__main__":
    unittest.main()

