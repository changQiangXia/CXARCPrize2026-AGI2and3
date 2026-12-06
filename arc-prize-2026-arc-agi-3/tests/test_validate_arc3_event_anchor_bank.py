"""Tests for the expanded Tufa event-anchor bank validation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_event_anchor_bank import validate


class EventAnchorBankValidationTests(unittest.TestCase):
    def test_bank_passes_fail_closed_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "audit.json"
            report = validate(output=output)
            self.assertTrue(output.is_file())
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertEqual(report["counts"]["games"], 25)
        self.assertEqual(report["counts"]["runs"], 500)
        self.assertEqual(report["counts"]["anchors"], 5998)


if __name__ == "__main__":
    unittest.main()
