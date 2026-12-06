"""Tests for mixed control/click checkpoint exposure."""

from __future__ import annotations

import unittest

import numpy as np

from src.arc3_state_evidence_v2 import (
    arbitrate_probe_modalities,
    render_board_evidence,
    summarize_action_effects,
)


def _safe_board(last_action: str = "UP") -> dict:
    return {
        "last_action": last_action,
        "effect": "local_change",
        "border_only": False,
        "cycle_period": 0,
        "probe_candidates": {
            "action_probes": ["UP", "DOWN"],
            "coordinate_probes_rc": [],
            "primary_modality": "controls",
        },
    }


def _effects(*, interact: bool = False) -> dict:
    valid = ["UP", "DOWN", "MOUSE"]
    if interact:
        valid.insert(0, "INTERACT")
    return {
        "controls": [
            {
                "action": "UP",
                "mixed": False,
                "effect": "local_change",
            }
        ],
        "probe_controls": [
            {"action": "UP", "reason": "changes"},
            {"action": "DOWN", "reason": "untried"},
        ],
        "coordinate_probes_rc": [[4, 5], [2, 7]],
        "coordinate_probe_reasons": {
            "4,5": "persist last click coordinate",
            "2,7": "nearest gameplay change",
        },
        "valid_actions": valid,
    }


class MixedModalityEvidenceTests(unittest.TestCase):
    def test_safe_non_interact_state_exposes_control_and_click(self) -> None:
        board = arbitrate_probe_modalities(
            _safe_board(),
            _effects(),
            last_click_priority=False,
        )
        probes = board["probe_candidates"]
        self.assertEqual(probes["action_probes"], ["UP", "DOWN"])
        self.assertEqual(probes["coordinate_probes_rc"], [[4, 5]])
        self.assertEqual(
            probes["coordinate_probe_reasons"],
            {"4,5": "persist last click coordinate"},
        )
        self.assertEqual(probes["primary_modality"], "controls+click")
        rendered = render_board_evidence(
            {"shape": (8, 8), "background": "b", **board}
        )
        self.assertIn("secondary MOUSE centers", rendered)
        self.assertIn("persist last click coordinate", rendered)

    def test_interact_available_keeps_control_only(self) -> None:
        board = arbitrate_probe_modalities(
            _safe_board(),
            _effects(interact=True),
            last_click_priority=False,
        )["probe_candidates"]
        self.assertEqual(board["coordinate_probes_rc"], [])
        self.assertEqual(board["primary_modality"], "controls")

    def test_risky_state_keeps_control_only(self) -> None:
        risky = {
            **_safe_board(),
            "cycle_period": 2,
        }
        board = arbitrate_probe_modalities(
            risky,
            _effects(),
            last_click_priority=False,
        )["probe_candidates"]
        self.assertEqual(board["coordinate_probes_rc"], [])
        self.assertEqual(board["primary_modality"], "controls")

    def test_action_effect_operator_adds_last_click_and_changed_targets(self) -> None:
        before = np.zeros((8, 10), dtype=np.int16)
        after = before.copy()
        after[3:5, 4:6] = 1
        after[1:3, 7:9] = 2
        effects = summarize_action_effects(
            [before, after],
            ["", "MOUSE(row=3, col=4)"],
            valid_actions=["UP", "MOUSE"],
        )
        self.assertIsNotNone(effects["last_click_target"])
        self.assertEqual(
            effects["last_click_target"]["reason"],
            "persist last click coordinate",
        )
        self.assertTrue(effects["changed_click_targets"])
        self.assertIn(
            "unique same-shape successor",
            effects["coordinate_probe_reasons"].values(),
        )
        self.assertIn(
            "nearest gameplay change",
            effects["coordinate_probe_reasons"].values(),
        )


if __name__ == "__main__":
    unittest.main()
