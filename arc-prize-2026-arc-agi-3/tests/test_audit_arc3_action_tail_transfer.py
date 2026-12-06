"""Tests for cross-level action-tail transfer auditing."""

from __future__ import annotations

import unittest

from src.audit_arc3_action_tail_transfer import (
    agreement_summary,
    gate_vs_ungated_summary,
    memory_actions,
    ranked_actions,
    summarize_rows,
    support_gate_summary,
)


class ActionTailTransferTests(unittest.TestCase):
    def test_ranked_actions_prefers_frequency_then_recency(self) -> None:
        ranked = ranked_actions(
            ["UP", "LEFT", "UP", "RIGHT", "LEFT"],
            ["UP", "DOWN", "LEFT", "RIGHT"],
        )
        self.assertEqual(ranked[:3], ["LEFT", "UP", "RIGHT"])

    def test_memory_actions_include_repeat_tail_and_all_history(self) -> None:
        memory = memory_actions(
            previous_actions=["UP", "UP", "RIGHT"],
            all_previous_actions=["LEFT", "UP", "LEFT", "UP", "RIGHT"],
            legal=["UP", "DOWN", "LEFT", "RIGHT"],
            tail_size=2,
        )
        self.assertEqual(memory["repeat_last"], ["RIGHT"])
        self.assertEqual(
            memory["previous_tail_frequency"][:2],
            ["RIGHT", "UP"],
        )
        self.assertEqual(
            memory["all_history_frequency"][0],
            "UP",
        )

    def test_summary_reports_route_and_effect_rates(self) -> None:
        rows = [
            {
                "game": "g",
                "route_first": "UP",
                "legal": ["UP", "DOWN"],
                "route_first_match": True,
                "repeat_last_top1": "UP",
                "previous_tail_frequency_top1": "UP",
                "all_history_frequency_top1": "DOWN",
                "repeat_last_top3": ["UP"],
                "previous_tail_frequency_top3": ["UP"],
                "all_history_frequency_top3": ["DOWN", "UP"],
                "repeat_last_effect": "gameplay_change",
                "previous_tail_frequency_effect": "gameplay_change",
                "all_history_frequency_effect": "noop",
                "effects": {
                    "UP": "gameplay_change",
                    "DOWN": "noop",
                },
                "random_effect_rate": 0.5,
            }
        ]
        summary = summarize_rows(rows)
        self.assertEqual(summary["transitions"], 1)
        self.assertEqual(summary["repeat_last_top1_match_rate"], 1.0)
        self.assertEqual(
            summary["all_history_frequency_top1_match_rate"],
            0.0,
        )
        self.assertEqual(summary["previous_tail_frequency_top1_effect_rate"], 1.0)

    def test_support_gate_filters_low_history_rows(self) -> None:
        base = {
            "game": "g",
            "route_first": "UP",
            "legal": ["UP", "DOWN"],
            "all_history_frequency_top1": "UP",
            "all_history_frequency_top3": ["UP", "DOWN"],
            "effects": {"UP": "gameplay_change", "DOWN": "noop"},
        }
        rows = [
            {**base, "history_controls": 10},
            {**base, "history_controls": 30},
        ]
        gates = support_gate_summary(rows, thresholds=(20, 30))
        self.assertEqual(gates["20"]["transitions"], 1)
        self.assertEqual(gates["30"]["transitions"], 1)
        self.assertEqual(gates["20"]["top3_recall"], 1.0)

    def test_agreement_summary_is_exploratory_and_bounded(self) -> None:
        row = {
            "game": "g",
            "route_first": "UP",
            "legal": ["UP", "DOWN"],
            "history_controls": 30,
            "previous_tail_frequency_top3": ["UP", "DOWN"],
            "all_history_frequency_top3": ["UP", "DOWN"],
            "all_history_frequency_top1": "UP",
            "effects": {"UP": "gameplay_change", "DOWN": "noop"},
        }
        report = agreement_summary([row])
        self.assertEqual(report["2"]["transitions"], 1)
        self.assertEqual(report["2"]["all_history_top3_recall"], 1.0)
        self.assertEqual(report["3"]["transitions"], 0)

    def test_gate_comparison_reports_per_game_deltas(self) -> None:
        low = {
            "game": "g",
            "route_first": "UP",
            "legal": ["UP", "DOWN"],
            "history_controls": 10,
            "all_history_frequency_top1": "DOWN",
            "all_history_frequency_top3": ["DOWN", "LEFT"],
            "effects": {"UP": "gameplay_change", "DOWN": "noop"},
        }
        high = {
            **low,
            "history_controls": 30,
            "all_history_frequency_top1": "UP",
            "all_history_frequency_top3": ["UP", "DOWN"],
        }
        report = gate_vs_ungated_summary([low, high], thresholds=(30,))
        self.assertEqual(report["30"]["gated_transitions"], 1)
        self.assertEqual(
            report["30"]["per_game"]["g"]["recall_delta"],
            0.5,
        )


if __name__ == "__main__":
    unittest.main()
