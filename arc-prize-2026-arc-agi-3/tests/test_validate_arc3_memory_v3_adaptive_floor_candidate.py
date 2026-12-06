"""Tests for the exact original memory-v3 vs adaptive-floor dev pair."""

from __future__ import annotations

import json
import unittest

from src.build_arc3_memory_v3_adaptive_floor_candidate import (
    CONTROL_NOTEBOOK,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_memory_v3_adaptive_floor_candidate import validate


class MemoryV3AdaptiveFloorValidationTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_matched_dev"])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)

    def test_control_semantics_are_byte_exact(self) -> None:
        control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
        treatment = json.loads(
            (OUTPUT_DIR / NOTEBOOK_NAME).read_text(encoding="utf-8")
        )
        self.assertEqual(
            _memory_source(control),
            _memory_source(treatment),
        )
        self.assertEqual(
            _policy_spans(control),
            _policy_spans(treatment),
        )


if __name__ == "__main__":
    unittest.main()
