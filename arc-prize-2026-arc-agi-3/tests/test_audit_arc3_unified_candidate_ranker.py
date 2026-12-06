"""Tests for honest unified candidate construction."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_unified_candidate_ranker import (
    _component_center_candidates,
    _mouse_coordinate,
    load_groups,
)


def _board(click_row: int, click_col: int) -> str:
    grid = [["0" for _ in range(8)] for _ in range(8)]
    grid[2][2] = "4"
    grid[2][3] = "4"
    grid[click_row][click_col] = "7"
    return "\n".join("".join(row) for row in grid)


class UnifiedCandidateAuditTests(unittest.TestCase):
    def test_mouse_coordinate_accepts_builder_format(self) -> None:
        self.assertEqual(
            _mouse_coordinate("MOUSE(row=4,col=7)"),
            (4, 7),
        )

    def test_component_centers_are_regenerated_from_board(self) -> None:
        candidates = _component_center_candidates(
            _board(5, 5),
            ["MOUSE(row=2,col=2)"],
        )
        self.assertGreaterEqual(len(candidates), 2)
        self.assertTrue(
            all(candidate.kind == "click" for candidate in candidates)
        )
        self.assertTrue(
            all(len(candidate.component_features) == 13 for candidate in candidates)
        )

    def test_route_next_click_is_a_label_not_a_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            controls = root / "controls"
            clicks = root / "clicks"
            controls.mkdir()
            clicks.mkdir()
            board = _board(1, 1)
            base = {
                "game": "game",
                "level": 1,
                "checkpoint_offset": 4,
                "state_hash_full": "state",
                "board_ascii": board,
                "recent_actions": ["UP"],
                "actual_next_action": "MOUSE(row=1,col=1)",
                "split": "train",
                "probe_error": None,
            }
            control_records = [
                {
                    **base,
                    "record_id": f"control-{action}",
                    "action": action,
                }
                for action in ("UP", "DOWN", "LEFT", "RIGHT")
            ]
            click_records = [
                {
                    **base,
                    "record_id": "oracle-click",
                    "action": "MOUSE(row=1,col=1)",
                    "candidate_source": "route_next_click",
                    "row": 1,
                    "col": 1,
                }
            ]
            (controls / "game.jsonl").write_text(
                "".join(json.dumps(item) + "\n" for item in control_records),
                encoding="utf-8",
            )
            (clicks / "game.jsonl").write_text(
                json.dumps(click_records[0]) + "\n",
                encoding="utf-8",
            )
            groups, audit = load_groups(controls, clicks)
            self.assertEqual(groups, [])
            self.assertEqual(
                audit["excluded_actual_click_not_component_center"],
                1,
            )

    def test_runtime_component_center_click_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            controls = root / "controls"
            clicks = root / "clicks"
            controls.mkdir()
            clicks.mkdir()
            board = _board(5, 5)
            base = {
                "game": "game",
                "level": 1,
                "checkpoint_offset": 4,
                "state_hash_full": "state",
                "board_ascii": board,
                "recent_actions": [],
                "actual_next_action": "MOUSE(row=5,col=5)",
                "split": "train",
                "probe_error": None,
            }
            controls_path = controls / "game.jsonl"
            controls_path.write_text(
                "".join(
                    json.dumps(
                        {
                            **base,
                            "record_id": f"control-{action}",
                            "action": action,
                        }
                    )
                    + "\n"
                    for action in ("UP", "DOWN", "LEFT", "RIGHT")
                ),
                encoding="utf-8",
            )
            clicks_path = clicks / "game.jsonl"
            clicks_path.write_text(
                json.dumps(
                    {
                        **base,
                        "record_id": "route-click",
                        "action": "MOUSE(row=5,col=5)",
                        "candidate_source": "route_next_click",
                        "row": 5,
                        "col": 5,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            groups, audit = load_groups(controls, clicks)
            self.assertEqual(len(groups), 1)
            self.assertEqual(audit["click_actual"], 1)
            self.assertEqual(
                groups[0].candidates[groups[0].positive_index].action,
                "MOUSE(row=5,col=5)",
            )
            self.assertNotIn(
                "route_next_click",
                {
                    candidate.action
                    for candidate in groups[0].candidates
                },
            )


if __name__ == "__main__":
    unittest.main()
