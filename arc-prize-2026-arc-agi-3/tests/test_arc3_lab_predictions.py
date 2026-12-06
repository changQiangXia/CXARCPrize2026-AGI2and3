"""Tests for strict ARC3 action predictions."""

from __future__ import annotations

import unittest

import numpy as np

from src.arc3_lab.predictions import (
    PredictionError,
    Step,
    Transition,
    execute_plan,
    grade_prediction,
    parse_prediction,
)


def transition(
    before: list[list[int]],
    after: list[list[int]],
    *,
    level_before: int = 1,
    level_after: int = 1,
    state_after: str = "PLAYING",
) -> Transition:
    return Transition(
        action="ACTION1",
        before=np.asarray(before),
        after=np.asarray(after),
        level_before=level_before,
        level_after=level_after,
        state_after=state_after,
    )


class ParsePredictionTests(unittest.TestCase):
    def test_parses_all_supported_claims(self) -> None:
        claims = parse_prediction(
            "noop; change; win; level+1; cell 1,2=f; "
            "move 0,1 +1,-1; vanish 2,2; region 1:3,0:4"
        )
        self.assertEqual(
            [claim.kind for claim in claims],
            [
                "noop",
                "change",
                "win",
                "level_up",
                "cell",
                "move",
                "vanish",
                "region",
            ],
        )
        self.assertEqual(claims[4].params["value"], 15)

    def test_rejects_free_text_and_empty_regions(self) -> None:
        with self.assertRaises(PredictionError):
            parse_prediction("the door should open")
        with self.assertRaises(PredictionError):
            parse_prediction("region 2:2,0:3")


class GradePredictionTests(unittest.TestCase):
    def test_cell_region_noop_and_level(self) -> None:
        event = transition(
            [[0, 0], [0, 0]],
            [[0, 1], [0, 0]],
            level_before=2,
            level_after=3,
        )
        grades = grade_prediction(
            parse_prediction("cell 1,0=1; region 0:2,0:1; level+1"),
            event,
        )
        self.assertTrue(all(grade.ok for grade in grades))

    def test_move_and_vanish(self) -> None:
        move = transition(
            [[0, 2, 0], [0, 0, 0]],
            [[0, 0, 2], [0, 0, 0]],
        )
        move_grades = grade_prediction(parse_prediction("move 1,0 1,0"), move)
        self.assertTrue(move_grades[0].ok)

        vanish = transition(
            [[2, 2, 0], [0, 0, 0]],
            [[0, 0, 0], [0, 0, 0]],
        )
        vanish_grades = grade_prediction(parse_prediction("vanish 0,0"), vanish)
        self.assertTrue(vanish_grades[0].ok)

    def test_win_and_change(self) -> None:
        event = transition(
            [[0]],
            [[1]],
            state_after="WIN",
        )
        grades = grade_prediction(parse_prediction("change; win"), event)
        self.assertTrue(all(grade.ok for grade in grades))


class ExecutePlanTests(unittest.TestCase):
    def test_mismatch_stops_batch(self) -> None:
        calls = []

        def execute(action: str) -> Transition:
            calls.append(action)
            if action == "ACTION1":
                return transition([[0]], [[1]])
            return transition([[1]], [[0]])

        result = execute_plan(
            [
                Step("ACTION1", "change"),
                Step("ACTION2", "cell 0,0=1"),
                Step("ACTION3", "change"),
            ],
            execute,
        )
        self.assertEqual(calls, ["ACTION1", "ACTION2"])
        self.assertEqual(result.executed_actions, 2)
        self.assertEqual(result.discarded_steps, 1)
        self.assertEqual(result.stopped_reason, "prediction_mismatch")

    def test_invalid_later_prediction_costs_no_action(self) -> None:
        calls = []

        def execute(action: str) -> Transition:
            calls.append(action)
            return transition([[0]], [[1]])

        with self.assertRaises(PredictionError):
            execute_plan(
                [
                    Step("ACTION1", "change"),
                    Step("ACTION2", "not gradable"),
                ],
                execute,
            )
        self.assertEqual(calls, [])

    def test_level_completion_stops_remaining_plan(self) -> None:
        calls = []

        def execute(action: str) -> Transition:
            calls.append(action)
            return transition(
                [[0]],
                [[1]],
                level_before=1,
                level_after=2,
            )

        result = execute_plan(
            [
                Step("ACTION1", "level+1"),
                Step("ACTION2", "change"),
            ],
            execute,
        )
        self.assertEqual(calls, ["ACTION1"])
        self.assertEqual(result.stopped_reason, "level_complete")
        self.assertEqual(result.discarded_steps, 1)

