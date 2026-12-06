"""Regression checks for the one-factor visual-upscale candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_up4_candidate import validate


class VisualUpscaleCandidateTests(unittest.TestCase):
    def test_generated_candidate_passes_static_validation(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report["failed"])

    def test_only_visual_upscale_is_added_to_memory_candidate(self) -> None:
        report = validate()
        self.assertTrue(report["checks"]["memory_installed"])
        self.assertTrue(report["checks"]["upscale_toggle_present"])
        self.assertTrue(report["checks"]["no_extra_policy_mechanism"])


if __name__ == "__main__":
    unittest.main()
