"""Tests for successful-route probe ranking strategies."""

from __future__ import annotations

import unittest

from src.audit_arc3_optimal_route_rankings import rank_control_actions


def _effects() -> dict:
    return {
        "controls": [
            {
                "action": "UP",
                "observations": 4,
                "effect": "local_change",
                "mixed": False,
            },
            {
                "action": "LEFT",
                "observations": 3,
                "effect": "local_change",
                "mixed": False,
            },
        ],
        "probe_controls": [
            {"action": "LEFT", "reason": "changes"},
            {"action": "UP", "reason": "changes"},
        ],
        "inferred_controls": [],
        "unobserved_controls": [],
    }


class OptimalRouteRankingTests(unittest.TestCase):
    def test_safe_state_prefers_stable_continuation(self) -> None:
        board = {
            "effect": "local_change",
            "border_only": False,
            "cycle_period": 0,
        }
        current = rank_control_actions(
            "current",
            _effects(),
            board,
            ["UP"],
        )
        conditional = rank_control_actions(
            "conditional_noop",
            _effects(),
            board,
            ["UP"],
        )
        self.assertEqual(current[0]["action"], "LEFT")
        self.assertEqual(conditional[0]["action"], "UP")
        self.assertEqual(
            conditional[0]["reason"],
            "continue stable effect",
        )

    def test_risk_state_keeps_alternate_probe_first(self) -> None:
        for risky in (
            {"cycle_period": 2},
            {"effect": "noop"},
            {"effect": "border_only", "border_only": True},
        ):
            board = {
                "effect": "local_change",
                "border_only": False,
                "cycle_period": 0,
                **risky,
            }
            conditional = rank_control_actions(
                "conditional_noop",
                _effects(),
                board,
                ["UP"],
            )
            self.assertEqual(conditional[0]["action"], "LEFT")


if __name__ == "__main__":
    unittest.main()
