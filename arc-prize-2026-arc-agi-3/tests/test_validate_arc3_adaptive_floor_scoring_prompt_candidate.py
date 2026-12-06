"""Tests for the competition scoring/pacing prompt candidate."""

from __future__ import annotations

import unittest

from src.arc3_prompt_addenda import COMPETITION_SCORING_AND_PACING_PROMPT
from src.validate_arc3_adaptive_floor_scoring_prompt_candidate import validate


class AdaptiveFloorScoringPromptCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(
            report["confirmed_delta_vs_adaptive_floor_v1"],
            0.0,
        )

    def test_prompt_is_compact_and_source_aligned(self) -> None:
        self.assertLess(len(COMPETITION_SCORING_AND_PACING_PROMPT), 800)
        self.assertIn("time_remaining_seconds", COMPETITION_SCORING_AND_PACING_PROMPT)
        self.assertIn("RESET", COMPETITION_SCORING_AND_PACING_PROMPT)
        self.assertIn("hypothesis", COMPETITION_SCORING_AND_PACING_PROMPT)


if __name__ == "__main__":
    unittest.main()
