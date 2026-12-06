"""Tests for selecting capped summary-evaluation cases."""

from __future__ import annotations

import unittest

from src.select_arc3_summary_cap_cases import select_cap_cases


class SummaryCapCaseSelectionTests(unittest.TestCase):
    def test_selects_union_of_prompt_cap_hits(self) -> None:
        evaluation = {
            "max_new_tokens": 384,
            "compact": {
                "rows": [
                    {"case_id": "a", "completion_tokens": 384},
                    {"case_id": "b", "completion_tokens": 200},
                ]
            },
            "handoff": {
                "rows": [
                    {"case_id": "a", "completion_tokens": 300},
                    {"case_id": "b", "completion_tokens": 384},
                ]
            },
        }
        cases = {
            "cases": [
                {"id": "a", "game": "g1"},
                {"id": "b", "game": "g2"},
            ]
        }
        selected = select_cap_cases(evaluation, cases)
        self.assertEqual(selected["selected_case_count"], 2)
        self.assertEqual(selected["selected_game_count"], 2)
        self.assertEqual(selected["prompt_hits"]["a"], ["compact"])
        self.assertEqual(selected["prompt_hits"]["b"], ["handoff"])


if __name__ == "__main__":
    unittest.main()
