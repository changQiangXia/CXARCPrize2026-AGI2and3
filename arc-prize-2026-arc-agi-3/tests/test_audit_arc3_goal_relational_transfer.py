from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_goal_relational_transfer import (
    evaluate_family,
    relational_frame_features,
)


class GoalRelationalTransferTests(unittest.TestCase):
    def test_relation_features_change_when_colours_touch(self) -> None:
        separate = np.zeros((16, 16), dtype=np.int16)
        separate[4, 4] = 2
        separate[10, 10] = 3
        touching = separate.copy()
        touching[4, 5] = 3
        left = relational_frame_features(separate)
        right = relational_frame_features(touching)
        self.assertEqual(len(left), len(right))
        self.assertNotEqual(left, right)

    def test_evaluate_family_transfers_exact_threshold(self) -> None:
        rows = []
        # Level 1 boundary has feature > 0.5, all negatives <= 0.5.
        for label, value in ((0, 0.1), (0, 0.2), (1, 0.9)):
            rows.append(
                {
                    "game": "g",
                    "level": 1,
                    "label": label,
                    "relational": [value],
                }
            )
        # Level 2 repeats the rule.
        for label, value in ((0, 0.3), (0, 0.4), (1, 0.8)):
            rows.append(
                {
                    "game": "g",
                    "level": 2,
                    "label": label,
                    "relational": [value],
                }
            )
        # Level 3 is the untouched target.
        for label, value in ((0, 0.2), (0, 0.1), (1, 0.7)):
            rows.append(
                {
                    "game": "g",
                    "level": 3,
                    "label": label,
                    "relational": [value],
                }
            )
        report = evaluate_family(
            rows,
            "relational",
            min_train_negatives=2,
        )
        self.assertEqual(report["eligible_targets"], 1)
        self.assertEqual(report["candidates"], 3)
        self.assertEqual(report["future_exact_candidates"], 2)


if __name__ == "__main__":
    unittest.main()
