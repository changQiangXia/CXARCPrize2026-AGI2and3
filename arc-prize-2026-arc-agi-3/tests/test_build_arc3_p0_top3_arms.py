"""Tests for the minimal P0 top3-on/off matched arms."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_p0_top3_arms import build_arms
from src.validate_arc3_p0_top3_arms import validate


class P0Top3ArmTests(unittest.TestCase):
    def test_builds_and_validates_isolated_prior_pair(self) -> None:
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
        self.assertEqual(
            matrix["arms"]["top3_off"]["action_prior"],
            "0",
        )
        self.assertEqual(
            matrix["arms"]["top3_on"]["action_prior"],
            "1",
        )
        self.assertTrue(
            report["matrix_checks"]["behavior_off_has_no_prior"]
        )
        self.assertTrue(
            report["matrix_checks"]["behavior_on_has_top3_prior"]
        )
        self.assertFalse(report["ready_for_remote_dev"])

    def test_validator_rejects_treatment_downgrade(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            arms = root / "arms"
            build_arms(arms)
            notebook_path = arms / "top3_on" / "top3_on.ipynb"
            notebook = json.loads(
                notebook_path.read_text(encoding="utf-8")
            )
            for cell in notebook["cells"]:
                text = "".join(cell.get("source", []))
                if 'ARC3_SLM_ACTION_PRIOR' not in text:
                    continue
                text = text.replace(
                    'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "1")',
                    'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "0")',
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
            "top3_on:action_prior_matches_arm",
            report["failed"],
        )
        self.assertIn(
            "top3_on:manifest_notebook_hash",
            report["failed"],
        )


if __name__ == "__main__":
    unittest.main()
