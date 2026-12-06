"""Tests for ARC3 automatic frame-diff prompt cost."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.audit_arc3_auto_frame_diff import audit_game


class AutoFrameDiffAuditTests(unittest.TestCase):
    def test_public_transcripts_produce_bounded_diff_prompts(self) -> None:
        initial = [[0] * 6 for _ in range(6)]
        after = [row[:] for row in initial]
        after[2][3] = 1
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "fixture.jsonl"
            path.write_text(
                "\n".join(
                    json.dumps(row)
                    for row in (
                        {"type": "initial", "board": initial},
                        {
                            "type": "action",
                            "analysis_step": 1,
                            "board": after,
                        },
                    )
                )
                + "\n",
                encoding="utf-8",
            )
            report = audit_game(path, budget_tokens=300)
        self.assertEqual(report["diffs"], 1)
        self.assertGreater(report["mean_chars"], 0)
        self.assertLessEqual(
            report["max_estimated_tokens"],
            305,
        )


if __name__ == "__main__":
    unittest.main()
