"""Tests for explicit ARC2 evaluation panel construction."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest

from src.build_arc2_eval_task_panel import build


class Arc2EvalTaskPanelTests(unittest.TestCase):
    def test_panel_is_exact_and_fixed(self) -> None:
        tasks = ["0934a4d8", "31f7f899"]
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "panel"
            manifest = build(output, tasks)
            self.assertEqual(manifest["tasks"], tasks)
            self.assertEqual(manifest["task_count"], 2)
            challenges = json.loads(
                (output / "challenges.json").read_text(encoding="utf-8")
            )
            solutions = json.loads(
                (output / "solutions.json").read_text(encoding="utf-8")
            )
            self.assertEqual(list(challenges), tasks)
            self.assertEqual(list(solutions), tasks)
            self.assertFalse(manifest["selection_uses_answers"])


if __name__ == "__main__":
    unittest.main()
