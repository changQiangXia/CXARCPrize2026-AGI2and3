from __future__ import annotations

import unittest
from types import SimpleNamespace

from src.audit_arc3_safe_arbiter_v3_replacements import (
    ReplacementCase,
    compare_branch_states,
    logical_state_digest,
    normalize_action,
)


def _state(deep: str, score: int, level: int, state: str = "NOT_FINISHED"):
    return {
        "board_sha256": deep + "-board",
        "deep_state_sha256": deep,
        "score": score,
        "level_index": level,
        "result": {"state": state},
    }


class NormalizationTests(unittest.TestCase):
    def test_normalizes_engine_and_mouse_actions(self) -> None:
        self.assertEqual(normalize_action("ACTION4"), "RIGHT")
        self.assertEqual(normalize_action("ACTION7"), "UNDO")
        self.assertEqual(normalize_action("interact"), "SPACE")
        self.assertEqual(
            normalize_action("MOUSE( row = 12, col = 34 )"),
            "MOUSE(row=12,col=34)",
        )


class CaseTests(unittest.TestCase):
    def test_case_payload_is_frozen_and_normalized(self) -> None:
        case = ReplacementCase.from_payload(
            {
                "case_id": "x",
                "game": "aa00",
                "game_id": "12345678",
                "action_num": 4,
                "requested_action": "ACTION1",
                "replacement_action": "right",
                "margin": 0.3,
                "artifact_index": 2,
            }
        )
        self.assertEqual(case.requested_action, "UP")
        self.assertEqual(case.replacement_action, "RIGHT")
        self.assertEqual(case.artifact_index, 2)
        self.assertEqual(case.recorded_branch, "requested")


class BranchComparisonTests(unittest.TestCase):
    def test_logical_digest_ignores_runtime_counters_but_not_content(self) -> None:
        left = SimpleNamespace(
            _action="UP",
            _action_complete=False,
            _action_count=3,
            _state="NOT_FINISHED",
            _next_level=False,
            _full_reset=False,
            durable={"board": [1, 2, 3]},
        )
        right = SimpleNamespace(
            _action="RIGHT",
            _action_complete=True,
            _action_count=9,
            _state="WIN",
            _next_level=True,
            _full_reset=True,
            durable={"board": [1, 2, 3]},
        )
        self.assertEqual(
            logical_state_digest(left),
            logical_state_digest(right),
        )
        right.durable["board"][0] = 9
        self.assertNotEqual(
            logical_state_digest(left),
            logical_state_digest(right),
        )

    def test_detects_convergence_and_final_level_gain(self) -> None:
        requested = {
            "states": {
                0: _state("r0", 0, 0),
                1: _state("same", 0, 0),
                4: _state("same", 0, 0),
                8: _state("same", 1, 1),
            }
        }
        replacement = {
            "states": {
                0: _state("p0", 0, 0),
                1: _state("same", 0, 0),
                4: _state("same", 0, 0),
                8: _state("same", 2, 2),
            }
        }
        result = compare_branch_states(
            requested,
            replacement,
            horizons=(0, 1, 4),
            final_horizon=8,
        )
        self.assertEqual(result["first_convergent_horizon"], 1)
        self.assertEqual(
            result["final_score_delta_replacement_minus_requested"],
            1,
        )
        self.assertEqual(
            result["final_level_delta_replacement_minus_requested"],
            1,
        )

    def test_reports_missing_horizon_without_crashing(self) -> None:
        requested = {"states": {0: _state("r", 0, 0)}}
        replacement = {"states": {0: _state("p", 0, 0)}}
        result = compare_branch_states(
            requested,
            replacement,
            horizons=(0, 4),
            final_horizon=4,
        )
        self.assertEqual(len(result["horizons"]), 2)
        self.assertTrue(result["horizons"][1]["missing_requested"])


if __name__ == "__main__":
    unittest.main()
