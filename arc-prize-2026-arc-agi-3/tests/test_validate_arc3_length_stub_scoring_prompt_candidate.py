"""Tests for H70 plus the competition scoring/pacing prompt."""

from __future__ import annotations

import unittest

from src.arc3_prompt_addenda import COMPETITION_SCORING_AND_PACING_PROMPT
from src.validate_arc3_length_stub_scoring_prompt_candidate import validate


class LengthStubScoringPromptCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 22])
        self.assertEqual(report["confirmed_delta_vs_h70"], 0.0)
        self.assertTrue(report["checks"]["scored_memory_byte_exact"])
        self.assertTrue(report["checks"]["scored_harness_patch_byte_exact"])
        self.assertTrue(report["checks"]["scored_gameplay_policy_env_exact"])

    def test_prompt_is_compact_and_action_efficiency_aligned(self) -> None:
        self.assertLess(len(COMPETITION_SCORING_AND_PACING_PROMPT), 800)
        self.assertIn("time_remaining_seconds", COMPETITION_SCORING_AND_PACING_PROMPT)
        self.assertIn("RESET", COMPETITION_SCORING_AND_PACING_PROMPT)
        self.assertIn(
            "(human_baseline_actions / your_actions)^2",
            COMPETITION_SCORING_AND_PACING_PROMPT,
        )


if __name__ == "__main__":
    unittest.main()
