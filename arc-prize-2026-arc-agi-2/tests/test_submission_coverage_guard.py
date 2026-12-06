"""Fail-closed coverage tests for local candidate submission assembly."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
sys.path.insert(0, str(LOCAL_WORK))

from arc_loader import ArcDataset  # noqa: E402


class SubmissionCoverageGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = ArcDataset(
            queries={
                "task": {
                    "train": [],
                    "test": [
                        {"input": [[1]]},
                        {"input": [[2]]},
                    ],
                }
            },
            replies={},
            keys=["task"],
            is_orig=True,
        )

    def test_incomplete_results_fail_instead_of_becoming_placeholders(self) -> None:
        with self.assertRaisesRegex(
            ValueError,
            r"missing=.*task_0.*task_1",
        ):
            self.data.get_submission({}, require_complete=True)

    def test_empty_candidate_list_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, r"empty=.*task_0"):
            self.data.get_submission(
                {
                    "task_0": [],
                    "task_1": [np.asarray([[2]])],
                },
                require_complete=True,
            )

    def test_complete_results_are_accepted(self) -> None:
        submission = self.data.get_submission(
            {
                "task_0": [np.asarray([[1]])],
                "task_1": [np.asarray([[2]])],
            },
            require_complete=True,
        )
        self.assertEqual(
            submission["task"][0]["attempt_1"],
            [[1]],
        )
        self.assertEqual(
            submission["task"][1]["attempt_1"],
            [[2]],
        )
        self.assertEqual(
            submission["task"][0]["attempt_2"],
            [[1]],
        )
        self.assertEqual(
            submission["task"][1]["attempt_2"],
            [[2]],
        )

    def test_missing_results_use_explicit_deterministic_fallback(self) -> None:
        results = {
            "task_0": [np.asarray([[1]])],
        }
        submission = self.data.get_submission(results)
        fallback_keys = self.data.complete_submission_with_fallback(
            results,
            submission,
        )
        self.assertTrue(self.data.assert_submission_complete(submission))
        self.assertEqual(fallback_keys, ["task_1"])
        self.assertEqual(
            submission["task"][1]["attempt_1"],
            [[2]],
        )
        self.assertEqual(
            submission["task"][1]["attempt_2"],
            [[2]],
        )
        self.assertNotEqual(
            submission["task"][1]["attempt_1"],
            [[0]],
        )


if __name__ == "__main__":
    unittest.main()
