"""Tests for the same-source solved-memory attribution pair."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_memory_attribution_arms import build_arms
from src.validate_arc3_memory_attribution_arms import validate


class MemoryAttributionArmTests(unittest.TestCase):
    def test_builds_same_source_memory_pair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            arms = root / "arms"
            matrix = build_arms(arms)
            report = validate(
                arms,
                output=root / "readiness.json",
            )
            with self.assertRaises(RuntimeError):
                build_arms(arms)

        self.assertTrue(report["ok"], report["failed"])
        self.assertEqual(matrix["arms"]["memory_off"]["memory"], "0")
        self.assertEqual(matrix["arms"]["memory_on"]["memory"], "1")
        self.assertTrue(
            report["matrix_checks"]["behavior_off_disabled"]
        )
        self.assertTrue(
            report["matrix_checks"]["behavior_on_enabled"]
        )

    def test_validator_rejects_treatment_downgrade(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            arms = root / "arms"
            build_arms(arms)
            notebook_path = arms / "memory_on" / "memory_on.ipynb"
            notebook = json.loads(
                notebook_path.read_text(encoding="utf-8")
            )
            for cell in notebook["cells"]:
                text = "".join(cell.get("source", []))
                if 'os.environ["ARC3_SOLVED_LEVEL_MEMORY"]' not in text:
                    continue
                text = text.replace(
                    'os.environ["ARC3_SOLVED_LEVEL_MEMORY"] = "1"',
                    'os.environ["ARC3_SOLVED_LEVEL_MEMORY"] = "0"',
                )
                cell["source"] = text.splitlines(keepends=True)
            notebook_path.write_text(
                json.dumps(notebook),
                encoding="utf-8",
            )
            report = validate(
                arms,
                output=root / "readiness.json",
            )

        self.assertFalse(report["ok"])
        self.assertIn(
            "memory_on:activation_matches_arm",
            report["failed"],
        )
        self.assertIn(
            "memory_on:manifest_notebook_hash",
            report["failed"],
        )


if __name__ == "__main__":
    unittest.main()
