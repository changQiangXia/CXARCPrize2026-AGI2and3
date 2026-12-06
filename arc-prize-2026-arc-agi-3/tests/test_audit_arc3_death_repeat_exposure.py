"""Tests for exact repeated-fatal action exposure."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "research" / "ARC3_DEATH_REPEAT_EXPOSURE_20261030.json"


class DeathRepeatExposureTests(unittest.TestCase):
    def test_saved_audit_invariants(self) -> None:
        payload = json.loads(REPORT.read_text(encoding="utf-8"))
        summary = payload["summary"]
        self.assertEqual(summary["runs"], 500)
        self.assertEqual(summary["replay_errors"], 0)
        self.assertEqual(summary["all"]["deaths"], 744)
        self.assertEqual(summary["all"]["repeated_fatal_actions"], 58)
        self.assertEqual(summary["all"]["runs_with_repeated_fatal"], 33)
        self.assertEqual(summary["zero_score"]["repeated_fatal_actions"], 6)
        self.assertLess(
            summary["all"]["action_rate"],
            summary["all"]["death_rate"],
        )


if __name__ == "__main__":
    unittest.main()
