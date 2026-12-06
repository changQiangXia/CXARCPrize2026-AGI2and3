"""Tests for the exact public-development route oracle."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "research" / "ARC3_PUBLIC_ROUTE_STATE_INDEX.json"


class PublicRouteStateIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = json.loads(INDEX.read_text(encoding="utf-8"))

    def test_index_shape_and_ambiguity(self) -> None:
        counts = self.payload["counts"]
        self.assertEqual(counts["routes"], 25)
        self.assertEqual(counts["route_frames"], 5502)
        self.assertEqual(counts["unique_state_hashes"], 5496)
        self.assertEqual(counts["unique_action_states"], 5494)
        self.assertEqual(counts["ambiguous_states"], 2)
        self.assertEqual(len(self.payload["index"]), 5494)
        self.assertEqual(len(self.payload["ambiguous_states"]), 2)

    def test_public_checkpoint_reconstruction_has_no_errors(self) -> None:
        audit = self.payload["checkpoint_audit"]
        self.assertEqual(
            audit["arc3_public_counterfactual_v1"],
            {"states": 546, "correct": 546},
        )
        self.assertEqual(
            audit["arc3_public_click_counterfactual_v1"],
            {"states": 439, "correct": 439},
        )

    def test_claim_is_explicitly_public_development_only(self) -> None:
        self.assertIn(
            "not hidden leaderboard games",
            self.payload["claim_boundary"],
        )


if __name__ == "__main__":
    unittest.main()
