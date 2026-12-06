"""Tests for the isolated action-phase-mod-4 diagnostic."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_phase_mod4_diagnostic import build
from src.validate_arc3_phase_mod4_diagnostic import validate


class PhaseMod4DiagnosticTests(unittest.TestCase):
    def test_builds_and_validates_against_retry_control(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate"
            manifest = build(candidate)
            report = validate(
                candidate,
                output=root / "readiness.json",
            )
            with self.assertRaises(RuntimeError):
                build(candidate)

        self.assertEqual(
            manifest["switches"]["ARC3_PHASE_FAILURE_KEY_MODE"],
            "action_phase",
        )
        self.assertEqual(
            manifest["switches"]["ARC3_PHASE_FAILURE_PHASE_PERIOD"],
            "4",
        )
        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_local_pair"])
        self.assertFalse(report["ready_for_remote_dev"])

    def test_validator_rejects_context_mode_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate"
            build(candidate)
            notebook_path = candidate / "arc3_phase_mod4_diagnostic.ipynb"
            notebook = json.loads(
                notebook_path.read_text(encoding="utf-8")
            )
            for cell in notebook["cells"]:
                text = "".join(cell.get("source", []))
                if "ARC3_PHASE_FAILURE_KEY_MODE" not in text:
                    continue
                text = text.replace(
                    'os.environ["ARC3_PHASE_FAILURE_KEY_MODE"] = '
                    '"action_phase"',
                    'os.environ["ARC3_PHASE_FAILURE_KEY_MODE"] = "context"',
                )
                cell["source"] = text.splitlines(keepends=True)
            notebook_path.write_text(
                json.dumps(notebook),
                encoding="utf-8",
            )
            report = validate(
                candidate,
                output=root / "readiness.json",
            )

        self.assertFalse(report["ok"])
        self.assertIn("diagnostic_is_action_phase", report["failed"])
        self.assertIn("manifest_notebook_hash", report["failed"])


if __name__ == "__main__":
    unittest.main()
