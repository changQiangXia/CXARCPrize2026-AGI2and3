"""Tests for tool-calibration fallback decisions."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_tool_calibration_decision import build_decision


class ToolCalibrationDecisionTests(unittest.TestCase):
    def test_failed_strict_conformal_can_use_conservative_fallback(self) -> None:
        payload = {
            "ok": False,
            "tools": {
                "candidate_actions": {
                    "conformal_threshold_seconds": 2.0,
                    "errors": 0,
                    "observations": [
                        {"split": "validation", "elapsed_seconds": 7.5},
                        {"split": "validation", "elapsed_seconds": 7.0},
                    ],
                }
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            external = Path(directory) / "external.json"
            external.write_text(
                json.dumps({
                    "worst_exceedance_by_multiplier": {
                        str(value): 0.0
                        for value in (1, 2, 3, 4, 5, 6)
                    }
                }),
                encoding="utf-8",
            )
            report = build_decision(path, external)
        self.assertFalse(report["strict_conformal_passed"])
        self.assertTrue(report["fallback_validation_passed"])
        self.assertEqual(
            report["tools"]["candidate_actions"][
                "selected_threshold_seconds"
            ],
            8.0,
        )
        self.assertEqual(report["fallback_multiplier"], 4.0)

    def test_fallback_fails_when_holdout_still_exceeds(self) -> None:
        payload = {
            "ok": False,
            "tools": {
                "candidate_actions": {
                    "conformal_threshold_seconds": 5.0,
                    "errors": 0,
                    "observations": [
                        {"split": "validation", "elapsed_seconds": 25.0}
                    ],
                }
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            report = build_decision(path, external_path=None)
        self.assertFalse(report["fallback_validation_passed"])


if __name__ == "__main__":
    unittest.main()
