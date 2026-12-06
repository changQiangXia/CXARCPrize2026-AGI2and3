"""Tests for early-fork offline audit aggregation."""

from __future__ import annotations

import unittest

from src.audit_arc3_early_fork_operator import (
    _exact_two_sided_binomial,
    _fisher_exact_two_sided,
    ranking_offset_summary,
    skyfall_offset_summary,
    tufa_trigger_summary,
)


class EarlyForkAuditTests(unittest.TestCase):
    def test_exact_mcnemar_five_zero_is_point_zero_six_two_five(self) -> None:
        self.assertEqual(_exact_two_sided_binomial(5, 0), 0.0625)
        self.assertEqual(_exact_two_sided_binomial(0, 0), 1.0)

    def test_fisher_exact_counts_both_extreme_tables(self) -> None:
        self.assertAlmostEqual(
            _fisher_exact_two_sided(5, 0, 0, 5),
            0.007936507936507936,
        )

    def test_ranking_summary_uses_conditional_strategy(self) -> None:
        audit = {
            "records": [
                {
                    "game": "g",
                    "offset": 4,
                    "level": 1,
                    "strategies": [
                        {
                            "strategy": "current",
                            "rank1_state_hit": False,
                            "any_state_hit": True,
                        },
                        {
                            "strategy": "continuation",
                            "rank1_state_hit": True,
                            "any_state_hit": True,
                        },
                    ],
                }
            ]
        }
        summary = ranking_offset_summary(audit)
        self.assertEqual(summary[4]["checkpoints"], 1)
        self.assertEqual(
            summary[4]["current_rank1_state_rate"],
            0.0,
        )
        self.assertEqual(summary[4]["selected_rank1_state_rate"], 1.0)
        self.assertEqual(summary[4]["per_game"]["g"]["delta"], 1.0)
        self.assertEqual(
            summary[4]["game_cluster_bootstrap_rank1_delta"][
                "wins_ties_losses"
            ]["wins"],
            1,
        )

    def test_tufa_trigger_summary_separates_level_one_outcomes(self) -> None:
        benchmark = {
            "game_runs": [
                {"actions_per_level": [4, 10], "levels_completed": 1},
                {"actions_per_level": [4, 10], "levels_completed": 0},
                {"actions_per_level": [2], "levels_completed": 0},
            ]
        }
        summary = tufa_trigger_summary(benchmark)[4]
        self.assertEqual(summary["triggers"], 2)
        self.assertEqual(summary["level1_completed"], 1)
        self.assertEqual(summary["level1_failed"], 1)

    def test_skyfall_summary_uses_requested_checkpoint(self) -> None:
        audit = {
            "games": [
                {
                    "game": "g",
                    "records": [
                        {"checkpoint": 8, "probe_advances_canonical": True},
                        {"checkpoint": 16, "probe_advances_canonical": False},
                    ],
                }
            ]
        }
        summary = skyfall_offset_summary(audit, 8)
        self.assertEqual(summary["rank1_probes"], 1)
        self.assertEqual(summary["rank1_canonical_hits"], 1)


if __name__ == "__main__":
    unittest.main()
