"""Tests for cross-level goal-predicate prefix transfer."""

from __future__ import annotations

import unittest

from src.audit_arc3_goal_predicate_prefix import (
    evaluate,
    evaluate_candidates,
    game_cluster_bootstrap,
    mechanism_similarity,
    perfect_threshold_candidates,
)


def row(game: str, level: int, step: int, values, label: int):
    return {
        "game": game,
        "level": level,
        "step": step,
        "features": list(values),
        "label": label,
    }


class GoalPredicatePrefixTests(unittest.TestCase):
    def test_threshold_candidates_fit_only_history(self) -> None:
        train = [
            row("g", 1, 1, [0.0, 5.0], 0),
            row("g", 1, 2, [0.1, 4.0], 0),
            row("g", 1, 3, [1.0, 3.0], 1),
        ]
        candidates = perfect_threshold_candidates(train)
        self.assertEqual(len(candidates), 6)
        self.assertIn(
            ("ge", 1.0),
            {
                (item["direction"], item["threshold"])
                for item in candidates
            },
        )
        self.assertEqual(
            len(
                {
                    item["threshold"]
                    for item in candidates
                    if item["direction"] == "ge"
                }
            ),
            3,
        )

    def test_history_perfect_candidate_can_fail_on_future_boundary(self) -> None:
        train = [
            row("g", 1, 1, [0.0], 0),
            row("g", 1, 2, [0.1], 0),
            row("g", 1, 3, [1.0], 1),
        ]
        target = [
            row("g", 2, 1, [0.2], 0),
            row("g", 2, 2, [0.05], 1),
        ]
        candidates = perfect_threshold_candidates(train)
        records = evaluate_candidates(candidates, target)
        self.assertTrue(all(item["exact"] is False for item in records))

    def test_aggregate_separates_coverage_and_survival(self) -> None:
        rows = [
            row("g", 1, 1, [0.0], 0),
            row("g", 1, 2, [0.1], 0),
            row("g", 1, 3, [1.0], 1),
            row("g", 2, 1, [0.2], 0),
            row("g", 2, 2, [2.0], 1),
        ]
        report = evaluate(rows)
        self.assertEqual(report["summary"]["eligible_targets"], 1)
        self.assertEqual(report["summary"]["targets_with_candidates"], 1)
        self.assertGreater(
            report["summary"]["any_future_exact_target_rate"],
            0.0,
        )
        self.assertEqual(
            report["support_gate_comparison"]["one_boundary"]["targets"],
            1,
        )
        self.assertEqual(
            report["support_gate_comparison"]["one_boundary"][
                "all_eligible_targets"
            ],
            1,
        )
        self.assertIn(
            "two_plus_more_than_ten_negatives",
            report["negative_support_comparison"],
        )
        self.assertIn(
            "cosine_ge_0.8",
            report["mechanism_similarity_comparison"]["all"],
        )

    def test_mechanism_similarity_is_bounded(self) -> None:
        prior = [
            row("g", 1, 1, [0.0, 1.0], 0),
            row("g", 1, 2, [0.2, 0.8], 1),
        ]
        target = [
            row("g", 2, 1, [0.1, 0.9], 0),
            row("g", 2, 2, [0.3, 0.7], 0),
        ]
        result = mechanism_similarity([prior], target)
        self.assertGreaterEqual(result["mean_prior_cosine"], -1.0)
        self.assertLessEqual(result["mean_prior_cosine"], 1.0)
        self.assertGreaterEqual(result["mean_prior_distance"], 0.0)

    def test_game_cluster_bootstrap_uses_game_weights(self) -> None:
        result = game_cluster_bootstrap(
            [
                {
                    "game": "a",
                    "candidates": 2,
                    "future_exact_candidates": 0,
                },
                {
                    "game": "b",
                    "candidates": 2,
                    "future_exact_candidates": 2,
                },
            ],
            replicates=100,
        )
        self.assertEqual(result["games"], 2)
        self.assertEqual(result["point"], 0.5)
        self.assertLessEqual(result["ci95_low"], result["ci95_high"])


if __name__ == "__main__":
    unittest.main()
