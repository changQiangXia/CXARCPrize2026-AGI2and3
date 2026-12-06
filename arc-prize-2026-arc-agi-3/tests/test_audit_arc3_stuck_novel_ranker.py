from __future__ import annotations

import unittest

from src.audit_arc3_stuck_novel_ranker import (
    _least_recent_action,
    _metrics,
)


class StuckNovelRankerTests(unittest.TestCase):
    def test_least_recent_action(self) -> None:
        rows = [
            {
                "action": "UP",
                "recent_action_ids": [1, 2, 1],
            },
            {
                "action": "LEFT",
                "recent_action_ids": [1, 2, 1],
            },
            {
                "action": "RIGHT",
                "recent_action_ids": [1, 2, 1],
            },
        ]
        self.assertEqual(_least_recent_action(rows), "LEFT")

    def test_metrics_include_route_matches(self) -> None:
        rows = [
            {
                "game": "g",
                "safe_effective": True,
                "safe_novel": True,
                "game_over": False,
                "selected_action": "LEFT",
                "route_actions": ["LEFT"],
            },
            {
                "game": "g",
                "safe_effective": False,
                "safe_novel": False,
                "game_over": True,
                "selected_action": "UP",
                "route_actions": ["LEFT"],
            },
        ]
        report = _metrics(rows)
        self.assertEqual(report["route_checked"], 2)
        self.assertEqual(report["route_match_rate"], 0.5)
        self.assertEqual(report["safe_novel_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
