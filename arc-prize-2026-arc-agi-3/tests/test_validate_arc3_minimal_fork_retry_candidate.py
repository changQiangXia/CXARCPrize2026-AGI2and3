"""Tests for the minimal fork/retry candidate validator."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_minimal_fork_retry_candidate import validate


class MinimalForkRetryValidatorTests(unittest.TestCase):
    def test_generated_candidate_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = validate(
                output=Path(directory) / "readiness.json"
            )
        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_local_ab"])
        self.assertFalse(report["ready_for_remote_dev"])


if __name__ == "__main__":
    unittest.main()
