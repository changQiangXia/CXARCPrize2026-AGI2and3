"""Tests for the residual 2D control-policy preflight."""

from __future__ import annotations

import unittest

import numpy as np
import torch

from src.audit_arc3_control_policy import (
    Attention2DPolicy,
    CNNResidualPolicy,
    _transform_action,
    _transform_board,
    load_states,
)


class ControlPolicyTests(unittest.TestCase):
    def test_clockwise_rotation_maps_up_to_right(self) -> None:
        self.assertEqual(_transform_action(0, 1, False), 3)
        self.assertEqual(_transform_action(3, 1, False), 1)

    def test_reflection_maps_left_to_right(self) -> None:
        self.assertEqual(_transform_action(2, 0, True), 3)
        self.assertEqual(_transform_action(3, 0, True), 2)
        self.assertEqual(_transform_action(4, 3, True), 4)

    def test_board_and_direction_use_same_clockwise_transform(self) -> None:
        board = np.zeros((3, 3), dtype=np.uint8)
        board[0, 1] = 7
        transformed = _transform_board(board, 1, False)
        self.assertEqual(tuple(np.argwhere(transformed == 7)[0]), (1, 2))

    def test_public_control_states_are_game_separated(self) -> None:
        states = load_states()
        self.assertGreaterEqual(len(states), 400)
        self.assertGreaterEqual(len({state.game for state in states}), 15)
        self.assertFalse(
            any(
                state.target not in state.available
                for state in states
            )
        )
        self.assertFalse(
            {state.game for state in states if state.split == "train"}
            & {state.game for state in states if state.split == "validation"}
        )

    def test_models_return_five_action_logits(self) -> None:
        board = torch.zeros((2, 64, 64), dtype=torch.float32)
        last = torch.tensor([-1, 2], dtype=torch.long)
        for model in (CNNResidualPolicy(), Attention2DPolicy()):
            with torch.no_grad():
                logits = model(board, last)
            self.assertEqual(tuple(logits.shape), (2, 5))


if __name__ == "__main__":
    unittest.main()
