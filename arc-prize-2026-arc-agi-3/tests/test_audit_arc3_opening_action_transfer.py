"""Tests for short-prefix control-prior transfer."""

from __future__ import annotations

import unittest

from src.audit_arc3_opening_action_transfer import evaluate


def action(action_id: int) -> dict:
    return {"action_id": action_id, "data": {}}


class OpeningActionTransferTests(unittest.TestCase):
    def test_prefix_policies_keep_candidate_set_recall(self) -> None:
        routes = {
            "g": {
                "actions_by_level": [
                    [action(1), action(2)],
                    [action(1), action(3)],
                ]
            }
        }
        rows = [
            {
                "game": "g",
                "level": 3,
                "route_first": "DOWN",
                "legal": ["UP", "DOWN", "LEFT", "RIGHT"],
                "effects": {
                    "UP": "noop",
                    "DOWN": "gameplay_change",
                    "LEFT": "gameplay_change",
                    "RIGHT": "noop",
                },
            }
        ]
        report = evaluate(
            routes,
            rows,
            bootstrap_replicates=100,
        )
        for values in report["summary"].values():
            self.assertEqual(values["rows"], 1)
            self.assertEqual(values["top3_rate"], 1.0)
        self.assertEqual(
            report["decision"],
            "keep_all_history_top3",
        )


if __name__ == "__main__":
    unittest.main()
