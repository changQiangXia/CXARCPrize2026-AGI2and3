"""Tests for patched ToolAgent scoring-prompt rendering."""

from __future__ import annotations

import unittest

from src.run_arc3_scoring_prompt_runtime_check import run_checks


class ScoringPromptRuntimeCheckTests(unittest.TestCase):
    def test_prompt_activations_render_at_system_start(self) -> None:
        report = run_checks()
        self.assertTrue(report["ok"], report)
        self.assertEqual(
            set(report["candidates"]),
            {
                "H71",
                "H72",
                "H73",
                "H74",
                "H75",
                "H76",
                "H77",
                "H78",
                "H79",
                "H80",
            },
        )
        for candidate in report["candidates"].values():
            self.assertEqual(candidate["prefix_start"], 0)
            self.assertEqual(candidate["prefix_occurrences"], 1)
            self.assertTrue(candidate["scoring_prompt_present"])
            self.assertEqual(
                candidate["step_verification_present"],
                candidate["name"] in {"H73", "H75", "H79"},
            )
            self.assertEqual(
                candidate["auto_frame_diff_present"],
                candidate["name"] in {"H74", "H75", "H79"},
            )


if __name__ == "__main__":
    unittest.main()
