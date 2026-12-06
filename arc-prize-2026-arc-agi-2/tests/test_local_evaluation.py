"""Tests for task fold assignment and candidate static audit."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from src.audit_nvarc_candidates import fold_scores, task_fold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(
    0,
    str(
        ROOT
        / "kaggle_kernels"
        / "candidate_nvarc_adaptive"
        / "local_work"
    ),
)

from run_single import completed_pass_a_tasks  # noqa: E402


class TaskFoldTests(unittest.TestCase):
    def test_fold_assignment_is_stable(self) -> None:
        self.assertEqual(task_fold("abc"), task_fold("abc"))
        self.assertGreaterEqual(task_fold("abc"), 0)
        self.assertLess(task_fold("abc"), 5)

    def test_fold_scores_are_task_weighted(self) -> None:
        task_folds = {"a": 0, "b": 0, "c": 1}
        scores = {"a": 1.0, "b": 0.0, "c": 0.5}
        result = fold_scores(scores, task_folds)
        self.assertEqual(result["0"], {"tasks": 2, "score": 0.5})
        self.assertEqual(result["1"], {"tasks": 1, "score": 0.5})

    def test_resume_only_skips_successful_pass_a(self) -> None:
        records = [
            {"task": "complete", "pass_name": "A", "timed_out": False},
            {"task": "timeout", "pass_name": "A", "timed_out": True},
            {"task": "secondary", "pass_name": "B", "timed_out": False},
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            telemetry = Path(temp_dir) / "telemetry.jsonl"
            telemetry.write_text(
                "\n".join(json.dumps(record) for record in records) + "\n"
            )
            self.assertEqual(
                completed_pass_a_tasks(telemetry),
                {"complete"},
            )


if __name__ == "__main__":
    unittest.main()
