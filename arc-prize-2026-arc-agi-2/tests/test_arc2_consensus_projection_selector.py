from __future__ import annotations

import unittest

import numpy as np

from src.arc2_consensus_projection_selector import (
    project_consensus_to_candidate,
    supermajority_consensus,
)


class ConsensusProjectionTests(unittest.TestCase):
    def test_supermajority_changes_only_supported_alternative(self) -> None:
        incumbent = np.zeros((2, 2), dtype=int)
        votes = [
            np.array([[1, 0], [0, 0]]),
            np.array([[1, 0], [0, 0]]),
            np.array([[1, 0], [0, 0]]),
            np.array([[2, 0], [0, 0]]),
        ]
        consensus = supermajority_consensus(votes, incumbent)
        self.assertEqual(consensus.tolist(), [[1, 0], [0, 0]])

    def test_projection_returns_existing_nearby_candidate(self) -> None:
        attempt1 = np.zeros((2, 2), dtype=int)
        attempt2 = np.array([[9, 9], [9, 9]])
        truth = np.array([[1, 0], [0, 0]])
        near = np.array([[1, 1], [0, 0]])
        other = np.array([[1, 2], [0, 0]])
        selected, details = project_consensus_to_candidate(
            pass_a=[truth, near],
            pass_b=[other, truth],
            attempt1=attempt1,
            attempt2=attempt2,
            required_votes=2,
        )
        self.assertTrue(details["selected"])
        self.assertEqual(selected.tolist(), truth.tolist())
        self.assertEqual(details["selected_hamming"], 0.0)

    def test_unchanged_consensus_never_replaces_attempt2(self) -> None:
        attempt1 = np.zeros((2, 2), dtype=int)
        attempt2 = np.array([[9, 9], [9, 9]])
        selected, details = project_consensus_to_candidate(
            pass_a=[attempt2, attempt2],
            pass_b=[attempt2, attempt2],
            attempt1=attempt1,
            attempt2=attempt2,
        )
        self.assertFalse(details["consensus_changed"])
        self.assertFalse(details["selected"])
        self.assertTrue(np.array_equal(selected, attempt2))


if __name__ == "__main__":
    unittest.main()
