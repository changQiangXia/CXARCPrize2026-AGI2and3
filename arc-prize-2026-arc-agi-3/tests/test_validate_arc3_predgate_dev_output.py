"""Tests for the downloaded prediction-gate dev audit."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_predgate_dev_output import audit


class PredictionGateDevAuditTests(unittest.TestCase):
    def test_complete_gate_run_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runs = []
            for index in range(10):
                game_id = f"game{index}"
                runs.append(
                    {
                        "game_id": game_id,
                        "state": "gave_up",
                        "levels_completed": 1,
                        "number_of_levels": 5,
                        "final_score": 20.0,
                    }
                )
                artifact = root / "artifacts"
                artifact.mkdir(exist_ok=True)
                (artifact / f"{game_id}_p0_events.jsonl").write_text(
                    json.dumps({"type": "action"}) + "\n"
                )
                (root / f"{game_id}_p0_requests.jsonl").write_text(
                    json.dumps({"usage": {"prompt_tokens": 10}}) + "\n"
                )
                prompt = root / "prompts"
                prompt.mkdir(exist_ok=True)
                (prompt / f"{game_id}_p0.log").write_text("prompt\n")
            (root / "benchmark.json").write_text(
                json.dumps({"game_runs": runs})
            )
            (root / "solved_level_memory_status.json").write_text(
                json.dumps({"installed": True, "enabled": True})
            )
            (root / "prediction_gate_status.json").write_text(
                json.dumps({"installed": True, "enabled": True})
            )
            (root / "prediction_gate_metrics.json").write_text(
                json.dumps(
                    {
                        "action_steps": 10,
                        "matched_steps": 10,
                        "mismatched_steps": 0,
                        "claims": 10,
                        "failed_claims": 0,
                        "rejected_prediction_calls": 0,
                    }
                )
            )
            (root / "prediction_gate_self_test.json").write_text(
                json.dumps(
                    {
                        "ok": True,
                        "missing_prediction_zero_actions": True,
                        "malformed_prediction_zero_actions": True,
                        "mismatch_stops_remaining_batch": True,
                        "matching_batch_executes_all_steps": True,
                    }
                )
            )
            log_values = [
                "ARC3_PREDICTION_GATE_STATUS installed",
                "ARC3_PREDICTION_GATE_SELF_TEST ok",
                "SOLVED_LEVEL_MEMORY recorded level=1",
                "SOLVED_LEVEL_MEMORY asked level=1",
                "SOLVED_LEVEL_MEMORY pinned: 1 level",
                "started: now",
                "ended: now",
                "runs:      10",
                "__results__.html",
            ]
            (root / "arc3-franzen-memory-predgate-candidate.log").write_text(
                json.dumps(
                    [
                        {"stream_name": "stdout", "data": value}
                        for value in log_values
                    ]
                )
            )
            report = audit(root)
            self.assertTrue(report["valid"], report["checks"])
            self.assertEqual(report["derived"]["coverage"], 1.0)


if __name__ == "__main__":
    unittest.main()
