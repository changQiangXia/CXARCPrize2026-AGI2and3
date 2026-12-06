from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_negative_memory_exposure import (
    audit_run_dir,
    context_cuts,
)


class NegativeMemoryExposureTests(unittest.TestCase):
    def test_context_cut_detection(self) -> None:
        rows = [
            {"event": "request", "action": 1},
            {
                "event": "response",
                "usage": {"prompt_tokens": 100_000},
            },
            {"event": "request", "action": 5},
            {
                "event": "response",
                "usage": {"prompt_tokens": 60_000},
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game_requests.jsonl"
            path.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(context_cuts(path), [5])

    def test_post_cut_refuted_repeat_is_counted(self) -> None:
        board = [[0] * 8 for _ in range(8)]
        changed = [row[:] for row in board]
        changed[4][4] = 1
        events = [
            {"type": "initial", "board": board, "level": 1},
            {
                "type": "action",
                "board": board,
                "level": 1,
                "action_num": 1,
                "action_display": "UP",
            },
            {
                "type": "action",
                "board": board,
                "level": 1,
                "action_num": 2,
                "action_display": "UP",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            artifacts = run / "artifacts"
            artifacts.mkdir()
            (artifacts / "abcd-12345678_p0_events.jsonl").write_text(
                "\n".join(json.dumps(row) for row in events) + "\n",
                encoding="utf-8",
            )
            requests = [
                {"event": "request", "action": 1},
                {
                    "event": "response",
                    "usage": {"prompt_tokens": 100_000},
                },
                {"event": "request", "action": 2},
                {
                    "event": "response",
                    "usage": {"prompt_tokens": 50_000},
                },
            ]
            (run / "abcd-12345678_p0_requests.jsonl").write_text(
                "\n".join(json.dumps(row) for row in requests) + "\n",
                encoding="utf-8",
            )
            report = audit_run_dir(run)
        self.assertIsNotNone(report)
        assert report is not None
        self.assertEqual(report["post_cut_refuted_repeats"], 1)


if __name__ == "__main__":
    unittest.main()
