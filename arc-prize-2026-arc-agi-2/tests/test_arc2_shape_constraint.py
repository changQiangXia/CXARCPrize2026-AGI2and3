from __future__ import annotations

import unittest

from src.arc2_shape_constraint import (
    EOS_ID,
    NEWLINE_ID,
    allowed_shape_token_ids,
    constrained_output_length,
    strict_identity_shape,
    tokens_match_shape,
)


class ShapeConstraintTests(unittest.TestCase):
    def test_strict_identity_requires_every_demo_to_preserve_shape(self) -> None:
        train = [
            {"input": [[0, 1]], "output": [[1, 0]]},
            {"input": [[2, 3, 4]], "output": [[4, 3, 2]]},
        ]
        self.assertEqual(
            strict_identity_shape(train, [[5, 6, 7]]),
            (1, 3),
        )
        train[1]["output"] = [[2, 3]]
        self.assertIsNone(strict_identity_shape(train, [[5, 6, 7]]))

    def test_allowed_tokens_follow_rows_newlines_and_eos(self) -> None:
        self.assertEqual(
            allowed_shape_token_ids((2, 2), 0),
            frozenset(range(10)),
        )
        self.assertEqual(
            allowed_shape_token_ids((2, 2), 2),
            frozenset({NEWLINE_ID}),
        )
        self.assertEqual(
            allowed_shape_token_ids((2, 2), 4),
            frozenset(range(10)),
        )
        self.assertEqual(
            allowed_shape_token_ids((2, 2), 5),
            frozenset({EOS_ID}),
        )
        self.assertEqual(
            allowed_shape_token_ids((2, 2), 6),
            frozenset(),
        )

    def test_token_shape_validation(self) -> None:
        shape = (2, 2)
        tokens = [0, 1, NEWLINE_ID, 2, 3, EOS_ID]
        self.assertEqual(constrained_output_length(shape), 6)
        self.assertTrue(tokens_match_shape(tokens, shape))
        self.assertFalse(tokens_match_shape([0, 1, 2, 3], shape))


if __name__ == "__main__":
    unittest.main()
