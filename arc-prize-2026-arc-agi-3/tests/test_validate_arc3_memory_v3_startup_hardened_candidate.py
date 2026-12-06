"""Tests for original memory-v3 plus startup-only hardening."""

from __future__ import annotations

import unittest

from src.build_arc3_memory_v3_startup_hardened_candidate import (
    ORIGINAL_CANDIDATE,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_memory_v3_startup_hardened_candidate import validate
import json


class MemoryV3StartupHardenedTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertFalse(report["ready_to_push_without_approval"])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)

    def test_original_memory_and_policy_are_preserved(self) -> None:
        from src.build_arc3_memory_v3_startup_hardened_candidate import (
            OUTPUT_DIR,
            NOTEBOOK_NAME,
        )

        original = json.loads(
            ORIGINAL_CANDIDATE.read_text(encoding="utf-8")
        )
        candidate = json.loads(
            (OUTPUT_DIR / NOTEBOOK_NAME).read_text(encoding="utf-8")
        )
        self.assertEqual(
            _memory_source(original),
            _memory_source(candidate),
        )
        self.assertEqual(
            _policy_spans(original),
            _policy_spans(candidate),
        )


if __name__ == "__main__":
    unittest.main()
