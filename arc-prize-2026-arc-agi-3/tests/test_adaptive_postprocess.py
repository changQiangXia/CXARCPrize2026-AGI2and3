"""Unit tests for the CPU-only ARC-AGI-3 post-processing policy."""

import unittest

from src.adaptive_postprocess import TransitionSummary, recommend


def transition(
    before: str,
    after: str,
    *,
    action: str = "ACTION1",
    changed: bool = True,
    actions: int = 1,
    tokens: int = 1000,
    levels_completed: int = 0,
    terminal: bool = False,
) -> TransitionSummary:
    return TransitionSummary(
        state_before=before,
        action=action,
        state_after=after,
        level=1,
        levels_completed=levels_completed,
        changed=changed,
        actions=actions,
        tokens=tokens,
        terminal=terminal,
    )


class AdaptivePostprocessTests(unittest.TestCase):
    def test_known_noop_is_replaced(self) -> None:
        history = [transition("s0", "s0", action="ACTION1", changed=False)]
        decision = recommend(
            history,
            current_state="s0",
            available_actions=["ACTION1", "ACTION2", "ACTION3"],
            proposed_action="ACTION1",
            proposed_batch_size=5,
        )
        self.assertEqual(decision.action, "ACTION2")
        self.assertTrue(decision.force_single_step)
        self.assertTrue(decision.force_exploration)
        self.assertEqual(decision.allowed_batch_size, 1)
        self.assertIn("known_noop", decision.reasons)

    def test_two_state_cycle_forces_single_step(self) -> None:
        history = [
            transition("s0", "s1"),
            transition("s1", "s0"),
            transition("s0", "s1"),
            transition("s1", "s0"),
        ]
        decision = recommend(
            history,
            current_state="s0",
            available_actions=["ACTION1", "ACTION2"],
            proposed_action="ACTION1",
            proposed_batch_size=8,
        )
        self.assertTrue(decision.force_single_step)
        self.assertIn("state_cycle_2", decision.reasons)
        self.assertEqual(decision.allowed_batch_size, 1)

    def test_recent_progress_keeps_normal_priority(self) -> None:
        history = [
            transition("s0", "s1", actions=20, tokens=10_000),
            transition("s1", "s2", actions=30, tokens=20_000, levels_completed=1),
            transition("s2", "s3", actions=10, tokens=5_000, levels_completed=1),
        ]
        decision = recommend(
            history,
            current_state="s3",
            available_actions=["ACTION1", "ACTION2"],
            proposed_action="ACTION2",
            proposed_batch_size=4,
        )
        self.assertFalse(decision.force_single_step)
        self.assertEqual(decision.priority_multiplier, 1.0)
        self.assertEqual(decision.allowed_batch_size, 4)

    def test_soft_stagnation_reduces_priority(self) -> None:
        history = [
            transition(f"s{i}", f"s{i + 1}", actions=70, tokens=30_000)
            for i in range(2)
        ]
        decision = recommend(
            history,
            current_state="s3",
            available_actions=["ACTION1", "ACTION2"],
            proposed_action="ACTION2",
            proposed_batch_size=10,
        )
        self.assertTrue(decision.force_single_step)
        self.assertLess(decision.priority_multiplier, 1.0)
        self.assertIn("soft_stagnation", decision.reasons)

    def test_hard_stagnation_has_stronger_penalty(self) -> None:
        history = [
            transition(f"t{i}", f"t{i + 1}", actions=70, tokens=30_000)
            for i in range(3)
        ]
        decision = recommend(
            history,
            current_state="t7",
            available_actions=["ACTION1", "ACTION2"],
            proposed_action="ACTION1",
            proposed_batch_size=10,
        )
        self.assertTrue(decision.force_single_step)
        self.assertLessEqual(decision.priority_multiplier, 0.4)
        self.assertIn("hard_stagnation", decision.reasons)

    def test_short_noop_is_not_reported_as_cycle(self) -> None:
        history = [
            transition("s0", "s1"),
            transition("s1", "s1", action="ACTION1", changed=False),
        ]
        decision = recommend(
            history,
            current_state="s1",
            available_actions=["ACTION1", "ACTION2"],
            proposed_action="ACTION2",
            proposed_batch_size=4,
        )
        self.assertFalse(decision.force_single_step)
        self.assertEqual(decision.priority_multiplier, 1.0)
        self.assertEqual(decision.reasons, ("allow",))


if __name__ == "__main__":
    unittest.main()
