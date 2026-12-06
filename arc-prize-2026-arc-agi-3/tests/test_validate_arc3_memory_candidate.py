"""Tests for the generated memory candidate validator."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.validate_arc3_memory_candidate import DEFAULT_CANDIDATE, validate


class MemoryCandidateValidatorTests(unittest.TestCase):
    def test_generated_candidate_passes_static_validation(self) -> None:
        report = validate(DEFAULT_CANDIDATE)
        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_local_ab"])
        self.assertFalse(report["ready_for_remote_dev"])
        self.assertTrue(report["checks"]["base_source_pinned"])
        self.assertTrue(report["checks"]["infrastructure_hardening_only"])
        self.assertTrue(report["checks"]["memory_module_embedded_exactly"])

    def test_candidate_path_is_inside_workspace(self) -> None:
        self.assertTrue(
            Path(DEFAULT_CANDIDATE).resolve().is_relative_to(
                Path(__file__).resolve().parents[1]
            )
        )


if __name__ == "__main__":
    unittest.main()
