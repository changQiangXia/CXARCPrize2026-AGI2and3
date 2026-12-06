"""Tests for GT action-effect rank summaries."""

from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_gt_action_effects import _rank_summary


class GTActionEffectTests(unittest.TestCase):
    def test_rank_summary_counts_top_hits(self) -> None:
        report = _rank_summary(
            np.asarray([0.9, 0.8, 0.7, 0.1]),
            np.asarray([0, 1, 0, 1]),
        )
        self.assertEqual(report["positives"], 2)
        self.assertEqual(report["top1_hits"], 0)
        self.assertEqual(report["top5_hits"], 2)
        self.assertEqual(report["median_positive_rank"], 3.0)

    def test_rank_summary_handles_no_positives(self) -> None:
        report = _rank_summary(
            np.asarray([0.9, 0.1]),
            np.asarray([0, 0]),
        )
        self.assertEqual(report["positives"], 0)
        self.assertIsNone(report["median_positive_rank"])


if __name__ == "__main__":
    unittest.main()
