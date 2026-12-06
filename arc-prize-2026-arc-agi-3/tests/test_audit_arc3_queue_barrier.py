"""Tests for queue-barrier policy replay."""

from __future__ import annotations

import unittest

from src.audit_arc3_queue_barrier import _trigger_index


class QueueBarrierPolicyTests(unittest.TestCase):
    def test_hud_and_noop_policies_trigger_separately(self) -> None:
        items = [
            {"effect": "noop", "gameplay_changed": False},
            {"effect": "gameplay_change", "gameplay_changed": True},
            {"effect": "hud_only", "gameplay_changed": False},
            {"effect": "gameplay_change", "gameplay_changed": True},
        ]
        self.assertEqual(_trigger_index("immediate_any", items), 0)
        self.assertEqual(_trigger_index("immediate_noop", items), 0)
        self.assertEqual(_trigger_index("immediate_hud", items), 2)

    def test_consecutive_policy_requires_two(self) -> None:
        items = [
            {"effect": "noop", "gameplay_changed": False},
            {"effect": "gameplay_change", "gameplay_changed": True},
            {"effect": "noop", "gameplay_changed": False},
            {"effect": "hud_only", "gameplay_changed": False},
            {"effect": "gameplay_change", "gameplay_changed": True},
        ]
        self.assertEqual(_trigger_index("consecutive_two", items), 3)


if __name__ == "__main__":
    unittest.main()
