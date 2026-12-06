"""Tests for the offline ARC-AGI-3 evaluator."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.arc3_local_eval import (
    evaluate_run,
    gate_diagnostics,
    official_rhae,
    request_metrics,
)


class OfficialRHAETests(unittest.TestCase):
    def test_matches_worked_formula(self) -> None:
        score = official_rhae(
            2,
            actions_per_level=[10, 20, 5, 0],
            base_actions_per_level=[20, 20, 20, 20],
        )
        expected = (
            1 * 100.0
            + 2 * min(115.0, (20 / 20) ** 2 * 100.0)
            + 3 * 0.0
            + 4 * 0.0
        ) / 10
        self.assertAlmostEqual(score, expected)

    def test_incomplete_level_is_zero(self) -> None:
        score = official_rhae(0, [1, 1], [10, 10])
        self.assertEqual(score, 0.0)

    def test_prompt_trace_detects_context_drop(self) -> None:
        rows = [
            {
                "event": "response",
                "usage": {"prompt_tokens": 5_000},
                "finish_reason": "tool_calls",
            },
            {
                "event": "response",
                "usage": {"prompt_tokens": 80_000},
                "finish_reason": "tool_calls",
            },
            {
                "event": "response",
                "usage": {"prompt_tokens": 59_000},
                "finish_reason": "tool_calls",
            },
        ]
        metrics = request_metrics(rows)
        self.assertEqual(metrics["prompt_tokens_trace"], [5_000, 80_000, 59_000])
        self.assertEqual(metrics["prompt_drop_count"], 1)
        self.assertEqual(metrics["max_prompt_drop"], 21_000)

    def test_gate_diagnostics_reads_dev_census(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            (run_dir / "run.log").write_text(
                "DIAG 15 games, 10 in flight | request=10 | "
                "gate: 3 handovers, 7 blocked, 20ms blocked, 30ms total\n"
                "DIAG 15 games, 10 in flight | request=10 | "
                "gate: 5 handovers, 9 blocked, 40ms blocked, 50ms total\n"
                "tail fade phase after 17 minutes\n"
            )
            result = gate_diagnostics(run_dir)
            self.assertEqual(result["gate_handovers_reported"], 5)
            self.assertEqual(result["gate_blocked_reported"], 9)
            self.assertEqual(result["gate_census_lines"], 2)
            self.assertTrue(result["tail_fade_observed"])


class RunEvaluationTests(unittest.TestCase):
    def test_request_tokens_and_unanswered_requests(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            game_id = "aa00-12345678"
            benchmark = {
                "label": "test",
                "n_passes": 1,
                "start_time": "2026-01-01T00:00:00",
                "end_time": "2026-01-01T00:01:00",
                "game_runs": [
                    {
                        "game_id": game_id,
                        "state": "gave_up",
                        "levels_completed": 1,
                        "number_of_levels": 2,
                        "actions_per_level": [2, 0],
                        "base_actions_per_level": [4, 4],
                        "final_score": 0.0,
                        "history": [
                            {
                                "wallclock_seconds": 1.0,
                                "generated_tokens": 10,
                            },
                            {
                                "wallclock_seconds": 2.0,
                                "generated_tokens": 10,
                            },
                        ],
                        "final_wallclock_seconds": 3.0,
                    }
                ],
            }
            benchmark["game_runs"][0]["final_score"] = official_rhae(
                1, [2, 0], [4, 4]
            )
            (run_dir / "benchmark.json").write_text(json.dumps(benchmark))
            rows = [
                {"event": "request", "usage": None, "finish_reason": None},
                {
                    "event": "response",
                    "usage": {
                        "completion_tokens": 25,
                        "reasoning_tokens": 20,
                        "prompt_tokens": 100,
                    },
                    "finish_reason": "tool_calls",
                },
                {"event": "request", "usage": None, "finish_reason": None},
            ]
            (run_dir / f"{game_id}_p0_requests.jsonl").write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n"
            )
            (run_dir / "artifacts").mkdir()
            action = {
                "type": "action",
                "batch_size": 1,
                "board_changed": True,
                "level_completed": False,
            }
            (run_dir / "artifacts" / f"{game_id}_p0_events.jsonl").write_text(
                json.dumps(action) + "\n"
            )
            report = evaluate_run(
                run_dir,
                public_path=run_dir / "missing.json",
                context_budget=80,
            )
            summary = report["summary"]
            self.assertEqual(summary["response_completion_tokens"], 25)
            self.assertEqual(summary["action_attributed_tokens"], 20)
            self.assertEqual(summary["unanswered_requests"], 1)
            self.assertTrue(summary["context_trim_observed"])
            self.assertLess(summary["max_rhae_error"], 1e-9)


if __name__ == "__main__":
    unittest.main()
