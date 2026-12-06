"""Tests for completed-task filtering in the long-run progress audit."""

from __future__ import annotations

import bz2
import json
import pickle
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.audit_full_eval_progress import audit

ROOT = Path(__file__).resolve().parents[1]


class FullEvalProgressTests(unittest.TestCase):
    def test_progress_uses_only_completed_tasks_present_in_output_dir(self) -> None:
        solutions = json.loads(
            (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
        )
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            inference = directory / "inference"
            inference.mkdir()
            sample = {
                "solution": np.asarray(solutions["e8686506"][0]),
                "beam_score": 0.0,
                "score_aug": [1.0] * 16,
            }
            with bz2.open(
                inference / "e8686506_0.permute.ex01",
                "wb",
            ) as handle:
                pickle.dump([sample], handle)
            telemetry = directory / "telemetry.jsonl"
            telemetry.write_text(
                json.dumps(
                    {
                        "task": "7b5033c1",
                        "pass_name": "A",
                        "timed_out": False,
                    }
                )
                + "\n"
            )
            run_log = directory / "run.log"
            run_log.write_text(
                "[Rank 0] finished e8686506 (A) in 84.7s\n"
            )
            report = audit(inference, telemetry, [], run_log=run_log)
            self.assertEqual(
                report["completed_tasks"],
                ["7b5033c1", "e8686506"],
            )
            self.assertEqual(report["local"]["top2_outputs"], 1)
            self.assertEqual(report["completed_outputs"], 2)
            self.assertEqual(report["task_summary"]["7b5033c1"]["local_oracle"], 0)


if __name__ == "__main__":
    unittest.main()
