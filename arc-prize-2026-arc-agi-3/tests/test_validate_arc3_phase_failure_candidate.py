"""Tests for the generated phase-aware failure-memory candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_phase_failure_candidate import (
    DEFAULT_CANDIDATE,
    validate,
)


class PhaseFailureCandidateValidatorTests(unittest.TestCase):
    def test_generated_candidate_passes(self) -> None:
        report = validate(DEFAULT_CANDIDATE)
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_local_ab"])
        self.assertFalse(report["ready_for_remote_dev"])


if __name__ == "__main__":
    unittest.main()
