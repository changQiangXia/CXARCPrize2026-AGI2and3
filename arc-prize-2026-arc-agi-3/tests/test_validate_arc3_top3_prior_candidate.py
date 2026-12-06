"""Tests for the generated top3 action-prior candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_top3_prior_candidate import (
    DEFAULT_CANDIDATE,
    validate,
)


class Top3PriorValidatorTests(unittest.TestCase):
    def test_generated_candidate_passes(self) -> None:
        report = validate(DEFAULT_CANDIDATE)
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_local_ab"])


if __name__ == "__main__":
    unittest.main()
