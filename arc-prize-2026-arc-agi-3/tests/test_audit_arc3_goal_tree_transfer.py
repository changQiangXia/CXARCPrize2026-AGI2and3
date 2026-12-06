from __future__ import annotations

import unittest

from src.audit_arc3_goal_tree_transfer import evaluate_family_depth


class GoalTreeTransferTests(unittest.TestCase):
    def test_depth_two_tree_learns_conjunction(self) -> None:
        rows = []
        training = (
            (0, 0.1, 0.9),
            (0, 0.9, 0.1),
            (0, 0.1, 0.1),
            (1, 0.9, 0.9),
        )
        for level in (1, 2):
            for repeat in range(4):
                for label, x, y in training:
                    index = len(rows)
                    rows.append(
                        {
                            "game": "g",
                            "level": level,
                            "step": index,
                            "label": label,
                            "relational": [x, y],
                        }
                    )
        for label, x, y in ((0, 0.2, 0.9), (0, 0.9, 0.2), (1, 0.8, 0.8)):
            rows.append(
                {
                    "game": "g",
                    "level": 3,
                    "step": len(rows),
                    "label": label,
                    "relational": [x, y],
                }
            )
        report = evaluate_family_depth(rows, "relational", 2)
        self.assertEqual(report["eligible_targets"], 1)
        self.assertEqual(report["train_exact_targets"], 1)
        self.assertEqual(report["target_exact"], 1)
        self.assertEqual(report["target_boundary_top1"], 1)


if __name__ == "__main__":
    unittest.main()
