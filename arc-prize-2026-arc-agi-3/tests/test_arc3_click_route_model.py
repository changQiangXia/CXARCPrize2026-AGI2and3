"""Tests for the goal-aware component-click route prior."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from src.arc3_click_route_model import RouteClickModel, rank_route_clicks


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "arc3_click_route_equivalence_v1.json"


class RouteClickModelTests(unittest.TestCase):
    def test_ranked_component_centers_are_bounded_and_deterministic(self) -> None:
        model = RouteClickModel.load(MODEL)
        board = np.zeros((64, 64), dtype=np.int16)
        board[10:13, 10:13] = 4
        board[30:34, 40:42] = 7
        first = rank_route_clicks(
            model,
            board,
            recent_actions=["MOUSE(row=11,col=11)"],
            limit=32,
        )
        second = rank_route_clicks(
            model,
            board,
            recent_actions=["MOUSE(row=11,col=11)"],
            limit=32,
        )
        self.assertEqual(first, second)
        self.assertTrue(first)
        self.assertTrue(
            all(
                0.0 <= item["route_equivalence_probability"] <= 1.0
                for item in first
            )
        )

    def test_empty_board_has_no_component_candidate(self) -> None:
        model = RouteClickModel.load(MODEL)
        self.assertEqual(
            rank_route_clicks(
                model,
                np.zeros((64, 64), dtype=np.int16),
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
