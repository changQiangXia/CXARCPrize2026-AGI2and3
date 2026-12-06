"""Tests for the truncated-reasoning retry nudge candidate."""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from src.build_arc3_adaptive_floor_length_nudge_candidate import (
    PATCH_AFTER,
    PATCH_BEFORE,
    _source_patch_cell_source,
)
from src.validate_arc3_adaptive_floor_length_nudge_candidate import validate


class AdaptiveFloorLengthNudgeCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(
            report["confirmed_delta_vs_adaptive_floor_v1"],
            0.0,
        )

    def test_embedded_source_patch_executes_exactly_once(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary)
            target = (
                bundle
                / "src/ARC3-Inference/inference/agent/tool_agent.py"
            )
            target.parent.mkdir(parents=True)
            target.write_text(
                "prefix\n" + PATCH_BEFORE + "suffix\n",
                encoding="utf-8",
            )
            exec(
                _source_patch_cell_source(),
                {"BUNDLE_DIR": bundle, "__name__": "__patch_test__"},
            )
            updated = target.read_text(encoding="utf-8")
            self.assertEqual(updated.count(PATCH_AFTER), 1)
            self.assertNotIn(PATCH_BEFORE, updated)


if __name__ == "__main__":
    unittest.main()
