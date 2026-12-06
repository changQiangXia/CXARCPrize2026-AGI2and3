"""Tests for the staged ARC3 retry audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_staged_retry import (
    _gate_passes,
    checkpoint_features,
    evaluate_policy,
    select_policy,
)


def _run(cost: int, completed: bool, noop_rate: float) -> dict:
    reviews = {}
    for threshold in (120, 130, 140, 170):
        reviews[str(threshold)] = (
            {
                "actions": threshold,
                "features": {
                    "noop_hud20": noop_rate,
                    "noop_hud40": noop_rate,
                },
            }
            if cost >= threshold and (not completed or threshold < cost)
            else None
        )
    return {
        "completed": completed,
        "level1_actions": cost,
        "human_actions": 100.0,
        "reviews": reviews,
    }


class StagedRetryAuditTests(unittest.TestCase):
    def test_features_are_prefix_scoped(self) -> None:
        features = checkpoint_features(
            ["s0"] + [f"s{index}" for index in range(130)],
            ["local_change"] * 80
            + ["noop"] * 20
            + ["local_change"] * 30,
            ["ACTION1"] * 130,
            120,
        )
        self.assertEqual(features["noop_hud20"], 0.0)
        self.assertEqual(features["noop_hud40"], 0.5)

    def test_staged_policy_uses_the_early_threshold_when_gated(self) -> None:
        grouped = {
            "a": [
                _run(100, True, 0.0),
                _run(130, True, 0.8),
                _run(180, True, 0.8),
            ]
        }
        result = evaluate_policy(
            grouped,
            (120, 170, "noop_hud20", 0.3),
        )
        self.assertGreater(result["resets"], 0)

    def test_state_diversity_veto_requires_both_conditions(self) -> None:
        features = {
            "noop_hud20": 0.30,
            "unique_state20": 0.40,
            "effective_change20": 0.70,
        }
        self.assertTrue(
            _gate_passes(
                features,
                "noop_hud20+unique_state20<=0.45",
                0.25,
            )
        )
        self.assertFalse(
            _gate_passes(
                features,
                "noop_hud20+effective_change20<=0.60"
                "+unique_state20<=0.45",
                0.25,
            )
        )

    def test_selection_rejects_policies_with_training_losses(self) -> None:
        grouped = {
            "a": [_run(100, True, 0.0), _run(100, True, 0.0)],
            "b": [_run(150, True, 0.8), _run(100, True, 0.0)],
        }
        policy, result = select_policy(
            grouped,
            [
                (170, 170, "none", 0.0),
                (120, 170, "noop_hud20", 0.3),
            ],
            games=["a", "b"],
        )
        self.assertEqual(policy, (170, 170, "none", 0.0))
        self.assertEqual(result["losses"], 0)


if __name__ == "__main__":
    unittest.main()
