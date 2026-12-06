"""Tests for ARC-AGI-3 stagnation batch capping."""

from __future__ import annotations

import unittest

from src.stagnation_batch_guard import (
    StagnationBatchGuard,
    StagnationRegroundGuard,
)


class StagnationBatchGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.guard = StagnationBatchGuard()

    def test_level_one_is_not_capped_by_default(self) -> None:
        decision = self.guard.decide(
            level=1,
            actions_since_progress=500,
            tokens_since_progress=200_000,
            actions_executed_in_call=1,
        )
        self.assertFalse(decision.stop_after_first)
        self.assertEqual(decision.severity, "none")

    def test_soft_threshold_caps_only_after_first_action(self) -> None:
        first = self.guard.decide(
            level=2,
            actions_since_progress=120,
            tokens_since_progress=0,
            actions_executed_in_call=0,
        )
        second = self.guard.decide(
            level=2,
            actions_since_progress=121,
            tokens_since_progress=0,
            actions_executed_in_call=1,
        )
        self.assertEqual(first.severity, "soft")
        self.assertFalse(first.stop_after_first)
        self.assertTrue(second.stop_after_first)
        self.assertEqual(second.priority_multiplier, 0.65)

    def test_hard_threshold_has_stronger_priority_penalty(self) -> None:
        decision = self.guard.decide(
            level=3,
            actions_since_progress=180,
            tokens_since_progress=0,
            actions_executed_in_call=1,
        )
        self.assertEqual(decision.severity, "hard")
        self.assertTrue(decision.stop_after_first)
        self.assertEqual(decision.priority_multiplier, 0.4)

    def test_token_thresholds_work_independently(self) -> None:
        decision = self.guard.decide(
            level=2,
            actions_since_progress=4,
            tokens_since_progress=80_000,
            actions_executed_in_call=1,
        )
        self.assertEqual(decision.severity, "soft")
        self.assertTrue(decision.stop_after_first)

    def test_threshold_order_is_validated(self) -> None:
        with self.assertRaises(ValueError):
            StagnationBatchGuard(soft_actions=200, hard_actions=180)


class StagnationRegroundGuardTests(unittest.TestCase):
    def test_requests_two_reports_with_cooldown(self) -> None:
        guard = StagnationRegroundGuard()
        first = guard.decide(
            level=2,
            actions_since_progress=120,
            tokens_since_progress=0,
        )
        cooling = guard.decide(
            level=2,
            actions_since_progress=121,
            tokens_since_progress=0,
        )
        second = guard.decide(
            level=2,
            actions_since_progress=180,
            tokens_since_progress=0,
        )
        exhausted = guard.decide(
            level=2,
            actions_since_progress=240,
            tokens_since_progress=0,
        )
        self.assertTrue(first.should_request)
        self.assertFalse(cooling.should_request)
        self.assertTrue(second.should_request)
        self.assertEqual(second.severity, "hard")
        self.assertFalse(exhausted.should_request)
        self.assertEqual(exhausted.reason, "reports_exhausted")

    def test_level_reset_rearms_reports(self) -> None:
        guard = StagnationRegroundGuard()
        self.assertTrue(
            guard.decide(
                level=2,
                actions_since_progress=120,
                tokens_since_progress=0,
            ).should_request
        )
        self.assertTrue(
            guard.decide(
                level=3,
                actions_since_progress=120,
                tokens_since_progress=0,
            ).should_request
        )

    def test_level_one_is_ignored(self) -> None:
        decision = StagnationRegroundGuard().decide(
            level=1,
            actions_since_progress=500,
            tokens_since_progress=200_000,
        )
        self.assertFalse(decision.should_request)


if __name__ == "__main__":
    unittest.main()
