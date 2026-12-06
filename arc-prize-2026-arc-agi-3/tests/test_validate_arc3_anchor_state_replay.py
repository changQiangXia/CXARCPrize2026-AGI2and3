"""Tests for expanded anchor state replay validation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_anchor_state_replay import validate


class AnchorStateReplayValidationTests(unittest.TestCase):
    def test_replay_passes_fail_closed_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "audit.json"
            report = validate(output=output)
            self.assertTrue(output.is_file())
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertEqual(report["counts"]["runs"], 500)
        self.assertEqual(report["counts"]["anchors"], 5998)
        self.assertEqual(
            report["counts"]["unique_state_hashes"],
            4069,
        )


if __name__ == "__main__":
    unittest.main()
