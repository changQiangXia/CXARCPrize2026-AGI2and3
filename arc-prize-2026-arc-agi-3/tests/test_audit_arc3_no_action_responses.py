"""Tests for no-action request-log auditing."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_no_action_responses import audit_file, audit_runs


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows),
        encoding="utf-8",
    )


class NoActionResponseAuditTests(unittest.TestCase):
    def test_counts_length_and_stop_with_recovery_growth(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            path = run_dir / "game-a_p0_requests.jsonl"
            _write_jsonl(
                path,
                [
                    {
                        "event": "response",
                        "analysis_step": 1,
                        "request_index_within_turn": 1,
                        "action": 1,
                        "finish_reason": "length",
                        "usage": {
                            "prompt_tokens": 1000,
                            "completion_tokens": 12288,
                        },
                    },
                    {
                        "event": "response",
                        "analysis_step": 1,
                        "request_index_within_turn": 2,
                        "action": 1,
                        "finish_reason": "tool_calls",
                        "usage": {
                            "prompt_tokens": 13200,
                            "completion_tokens": 100,
                        },
                    },
                    {
                        "event": "response",
                        "analysis_step": 2,
                        "request_index_within_turn": 1,
                        "action": 2,
                        "finish_reason": "stop",
                        "usage": {
                            "prompt_tokens": 13600,
                            "completion_tokens": 2000,
                        },
                    },
                    {
                        "event": "response",
                        "analysis_step": 2,
                        "request_index_within_turn": 2,
                        "action": 2,
                        "finish_reason": "stop",
                        "usage": {
                            "prompt_tokens": 15000,
                            "completion_tokens": 1000,
                        },
                    },
                ],
            )
            report = audit_file(path)
            self.assertEqual(report["responses"], 4)
            self.assertEqual(report["no_action_responses"], 3)
            self.assertEqual(report["length_no_action_responses"], 1)
            self.assertEqual(report["stop_no_action_responses"], 2)
            self.assertEqual(report["length_completion_tokens"], 12288)
            self.assertEqual(report["no_action_completion_tokens"], 15288)
            self.assertEqual(report["recovered_to_tool_call"], 1)
            self.assertEqual(report["consecutive_no_action_pairs"], 1)
            self.assertEqual(report["prompt_token_growth"], [12_200, 1_400])
            self.assertEqual(
                report["positive_prompt_growth_tokens"],
                14_000,
            )
            self.assertEqual(report["estimated_summary_intervals"], 0)

            aggregate = audit_runs(
                [run_dir],
                summary_interval_tokens=10_000,
            )
            self.assertEqual(aggregate["files"], 1)
            self.assertEqual(aggregate["prompt_token_growth_sum"], 13_600)
            self.assertEqual(aggregate["prompt_token_growth_median"], 6_800)
            self.assertEqual(aggregate["prompt_token_growth_max"], 12_200)
            self.assertEqual(
                aggregate["estimated_summary_intervals"],
                1,
            )

    def test_rejects_empty_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                audit_runs([Path(temporary)])


if __name__ == "__main__":
    unittest.main()
