"""Tests for three-pass rank-vote fusion."""

from __future__ import annotations

import unittest

import numpy as np

from src.multipass_rank_fusion import select_multipass_rank_fusion


def sample(grid, nll):
    return {
        "solution": np.asarray(grid),
        "beam_score": 0.0,
        "score_aug": [float(nll)],
    }


class MultipassRankFusionTests(unittest.TestCase):
    def test_confident_primary_is_kept_without_fusion(self) -> None:
        runs = {
            "a": {
                "task_0": {
                    "a0": sample([[1]], -10.0),
                    "a1": sample([[2]], -9.0),
                },
                "task_1": {
                    "a2": sample([[4]], 5.0),
                },
            },
            "b": {
                "task_0": {
                    "b0": sample([[3]], -2.0),
                },
                "task_1": {
                    "b0": sample([[5]], 5.0),
                },
            },
        }
        selected = select_multipass_rank_fusion(runs, quantile=0.5)
        self.assertListEqual(
            [grid.tolist() for grid in selected["task_0"]],
            [[[1]], [[2]]],
        )

    def test_three_passes_vote_for_shared_top_one(self) -> None:
        runs = {
            "a": {
                "task_0": {"a0": sample([[1]], 1.0)}
            },
            "b": {
                "task_0": {"b0": sample([[2]], 1.0)}
            },
            "c": {
                "task_0": {"c0": sample([[1]], 1.0)}
            },
        }
        selected = select_multipass_rank_fusion(
            runs,
            quantile=1.0,
        )
        self.assertEqual(selected["task_0"][0].tolist(), [[1]])


if __name__ == "__main__":
    unittest.main()
