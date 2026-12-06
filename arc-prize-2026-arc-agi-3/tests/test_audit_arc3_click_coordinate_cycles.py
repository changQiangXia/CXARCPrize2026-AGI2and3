"""Tests for click-coordinate loop exposure."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "research" / "ARC3_CLICK_COORDINATE_CYCLES_20261030.json"


class ClickCoordinateCycleTests(unittest.TestCase):
    def test_saved_cap_six_exposure(self) -> None:
        payload = json.loads(REPORT.read_text(encoding="utf-8"))
        startup = payload["runs"][
            "arc3_memory_v3_startup_hardened_v1"
        ]["summary"]
        adaptive = payload["runs"][
            "arc3_memory_v3_adaptive_floor_v1"
        ]["summary"]
        self.assertEqual(startup["mouse_actions"], 783)
        self.assertEqual(
            startup["caps"]["6"],
            {
                "groups_hit": 5,
                "actions_after_first_exceed": 22,
                "affected_games": 2,
                "groups_with_completion_after_first_exceed": 3,
            },
        )
        self.assertEqual(adaptive["mouse_actions"], 928)
        self.assertEqual(
            adaptive["caps"]["6"],
            {
                "groups_hit": 8,
                "actions_after_first_exceed": 48,
                "affected_games": 2,
                "groups_with_completion_after_first_exceed": 3,
            },
        )
        self.assertEqual(
            startup["caps"]["10"][
                "groups_with_completion_after_first_exceed"
            ],
            0,
        )
        self.assertEqual(
            adaptive["caps"]["10"][
                "groups_with_completion_after_first_exceed"
            ],
            0,
        )


if __name__ == "__main__":
    unittest.main()
