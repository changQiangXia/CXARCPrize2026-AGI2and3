"""Tests for confidence-gated candidate selection across TTT passes."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
sys.path.insert(0, str(LOCAL_WORK))

from arc_decoder import ArcDecoder, hashable  # noqa: E402


def sample(grid, kgmon: float) -> dict:
    """Create a candidate whose one-view kgmon score is the requested value."""
    return {
        "solution": np.asarray(grid),
        "beam_score": 0.0,
        "score_aug": [1.0 - kgmon],
    }


class GatedSelectionTests(unittest.TestCase):
    def test_split_passes_uses_filename_suffix(self) -> None:
        candidates = {
            "task_0": {
                "task_0.permute.ex01.out0": sample([[1]], 1.0),
                "task_0.p2.permute.ex01.out0": sample([[2]], 2.0),
            }
        }
        primary, secondary = ArcDecoder.split_passes(candidates)
        self.assertEqual(list(primary["task_0"]), ["task_0.permute.ex01.out0"])
        self.assertEqual(
            list(secondary["task_0"]),
            ["task_0.p2.permute.ex01.out0"],
        )

    def test_confident_output_keeps_primary_candidates(self) -> None:
        primary_a = [[1]]
        primary_b = [[2]]
        primary_high = [[3]]
        primary_other = [[4]]
        secondary_bad = [[9]]
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "high_0": {
                "high_0.primary-a.out0": sample(primary_a, 10.0),
                "high_0.primary-b.out0": sample(primary_b, 9.0),
                "high_0.p2.secondary.out0": sample(secondary_bad, 100.0),
            },
            "low_0": {
                "low_0.primary-a.out0": sample(primary_high, -5.0),
                "low_0.primary-b.out0": sample(primary_other, -6.0),
            },
        }
        selected = decoder.run_gated_selection_algo(quantile=0.5)
        self.assertTrue(
            any(np.array_equal(grid, primary_a) for grid in selected["high_0"])
        )
        self.assertFalse(
            any(
                np.array_equal(grid, secondary_bad)
                for grid in selected["high_0"]
            )
        )

    def test_low_confidence_stronger_secondary_recovers_truth(self) -> None:
        truth = [[7, 7], [7, 7]]
        wrong_a = [[1, 1], [1, 1]]
        wrong_b = [[2, 2], [2, 2]]
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "high_0": {
                "high_0.primary-a.out0": sample([[3]], 10.0),
                "high_0.primary-b.out0": sample([[4]], 9.0),
            },
            "low_0": {
                "low_0.primary-a.out0": sample(wrong_a, -5.0),
                "low_0.primary-b.out0": sample(wrong_b, -6.0),
                "low_0.p2.secondary-a.out0": sample(truth, -4.5),
            },
        }
        selected = decoder.run_gated_selection_algo(quantile=0.5)
        self.assertTrue(
            any(np.array_equal(grid, truth) for grid in selected["low_0"])
        )

    def test_weaker_secondary_does_not_displace_primary_truth(self) -> None:
        truth = [[5, 5], [5, 5]]
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "high_0": {
                "high_0.primary-a.out0": sample([[3]], 10.0),
                "high_0.primary-b.out0": sample([[4]], 9.0),
            },
            "low_0": {
                "low_0.primary-a.out0": sample([[1]], -4.0),
                "low_0.primary-b.out0": sample(truth, -4.2),
                "low_0.p2.secondary.out0": sample([[2]], -5.0),
            },
        }
        selected = decoder.run_gated_selection_algo(quantile=0.5)
        self.assertTrue(
            any(np.array_equal(grid, truth) for grid in selected["low_0"])
        )

    def test_stronger_secondary_keeps_its_calibrated_top2(self) -> None:
        truth = [[6, 6], [6, 6]]
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "high_0": {
                "high_0.primary-a.out0": sample([[3]], 10.0),
                "high_0.primary-b.out0": sample([[4]], 9.0),
            },
            "low_0": {
                "low_0.primary-a.out0": sample([[1]], -4.32),
                "low_0.primary-b.out0": sample([[2]], -4.33),
                "low_0.p2.secondary-a.out0": sample([[8]], -3.70),
                "low_0.p2.secondary-b.out0": sample(truth, -4.35),
            },
        }
        selected = decoder.run_gated_selection_algo(quantile=0.5)
        self.assertTrue(
            any(np.array_equal(grid, truth) for grid in selected["low_0"])
        )

    def test_missing_primary_slot_is_filled_safely(self) -> None:
        truth = [[8, 8]]
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "high_0": {
                "high_0.primary.out0": sample([[3]], 20.0),
                "high_0.p2.secondary.out0": sample(truth, -20.0),
            },
            "low_0": {
                "low_0.primary.out0": sample([[4]], -20.0),
            },
        }
        selected = decoder.run_gated_selection_algo(quantile=0.5)
        self.assertEqual(len(selected["high_0"]), 2)
        self.assertTrue(
            any(np.array_equal(grid, truth) for grid in selected["high_0"])
        )

    def test_rank_fusion_keeps_confident_primary(self) -> None:
        confident = sample([[1, 1], [1, 1]], 10.0)
        alternate = sample([[2, 2], [2, 2]], 20.0)
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "task_0": {
                "task_0.primary.out0": confident,
                "task_0.p2.alternate.out0": alternate,
            }
        }
        selected = decoder.run_rank_fusion_selection_algo(quantile=0.4)
        self.assertTrue(
            np.array_equal(selected["task_0"][0], confident["solution"])
        )

    def test_rank_fusion_uses_top_votes_not_raw_scores(self) -> None:
        base_top = sample([[1]], 1.0)
        other_top = sample([[2]], 1_000.0)
        decoder = ArcDecoder(None, n_guesses=2)
        decoder.decoded_results = {
            "task_0": {
                "task_0.primary-a.out0": base_top,
                "task_0.primary-b.out0": sample([[3]], 0.9),
                "task_0.p2.secondary-a.out0": other_top,
                "task_0.p2.secondary-b.out0": sample([[1]], 0.8),
            }
        }
        selected = decoder.run_rank_fusion_selection_algo(quantile=1.0)
        self.assertEqual(
            {hashable(grid) for grid in selected["task_0"]},
            {hashable([[1]]), hashable([[2]])},
        )


if __name__ == "__main__":
    unittest.main()
