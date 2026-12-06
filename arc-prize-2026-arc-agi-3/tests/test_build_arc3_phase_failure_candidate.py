"""Tests for the phase-aware failure-memory candidate builder."""

from __future__ import annotations

import unittest

from src.build_arc3_phase_failure_lean_candidate import (
    ANCHOR,
    build_metadata,
    build_notebook,
    source,
)


class PhaseFailureCandidateTests(unittest.TestCase):
    def test_notebook_enables_bounded_phase_failure_memory(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertEqual(text.count(ANCHOR), 1)
        self.assertIn(
            'os.environ.setdefault("ARC3_PHASE_FAILURE_GUARD", "1")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_PHASE_FAILURE_HINTS", "0")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_PHASE_FAILURE_HISTORY", "3")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_PHASE_FAILURE_MAX_KEYS", "128")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_PHASE_FAILURE_HINT_LIMIT", "2")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")',
            text,
        )

    def test_metadata_points_to_phase_failure_kernel(self) -> None:
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/arc3-lean-phase-failure-memory",
        )
        self.assertEqual(
            metadata["title"],
            "ARC3 Lean Phase Failure Memory",
        )
        self.assertEqual(
            metadata["competition_sources"],
            ["arc-prize-2026-arc-agi-3"],
        )


if __name__ == "__main__":
    unittest.main()
