"""Tests for within-turn repeat-state guard exposure."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "research" / "ARC3_REPEAT_STATE_GUARD_EXPOSURE_20261030.json"


class RepeatStateGuardExposureTests(unittest.TestCase):
    def test_saved_exposure_matches_recorded_logs(self) -> None:
        payload = json.loads(REPORT.read_text(encoding="utf-8"))
        startup = payload["runs"][
            "arc3_memory_v3_startup_hardened_v1"
        ]["summary"]
        adaptive = payload["runs"][
            "arc3_memory_v3_adaptive_floor_v1"
        ]["summary"]
        self.assertEqual(startup["actions"], 2317)
        self.assertEqual(startup["analysis_step_action_groups"], 395)
        self.assertEqual(startup["repeated_state_action_occurrences"], 54)
        self.assertEqual(startup["groups_with_first_repeat"], 5)
        self.assertEqual(startup["actions_after_first_repeat"], 146)
        self.assertEqual(startup["affected_games"], 2)
        self.assertEqual(adaptive["actions"], 2234)
        self.assertEqual(adaptive["repeated_state_action_occurrences"], 0)


if __name__ == "__main__":
    unittest.main()
