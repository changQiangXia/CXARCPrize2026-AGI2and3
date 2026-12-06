"""Tests for solved-memory exposure accounting."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_solved_memory_exposure import FOOTER, HEADER, audit


class SolvedMemoryExposureTests(unittest.TestCase):
    def test_counts_repeated_and_unanswered_memory_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run_dir = root / "run"
            run_dir.mkdir()
            block = f"{HEADER}\nLevel 1\n{FOOTER}"
            messages = [
                {"role": "system", "content": block},
                {"role": "user", "content": "continue"},
            ]
            rows = [
                {"event": "request", "messages": messages},
                {"event": "response", "usage": {"prompt_tokens": 100}},
                {"event": "request", "messages": messages},
                {"event": "response", "usage": {"prompt_tokens": 110}},
                {"event": "request", "messages": messages},
            ]
            path = run_dir / "aa00-deadbeef_p0_requests.jsonl"
            path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            output = root / "audit.json"
            payload = audit(
                run_dir,
                tokenizer_dir=None,
                output=output,
            )
            self.assertTrue(output.is_file())
        self.assertEqual(payload["summary"]["requests"], 3)
        self.assertEqual(payload["summary"]["memory_requests"], 3)
        self.assertEqual(payload["summary"]["unique_memory_blocks"], 1)
        self.assertEqual(payload["summary"]["memory_chars"]["count"], 3)
        self.assertIsNone(payload["summary"]["memory_tokens"])


if __name__ == "__main__":
    unittest.main()
