"""Tests for the R100 epistemic lean candidate builder."""

from __future__ import annotations

import unittest

from src.build_arc3_memory_r100_epistemic_lean_candidate import (
    MEMORY_ACTIVATION_MARKER,
    build_metadata,
    build_notebook,
    source,
)


class MemoryR100CandidateTests(unittest.TestCase):
    def test_notebook_sets_only_the_reasoning_limit(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            'os.environ.setdefault("ARC3_SLM_REASONING_CHARS", "100")',
            text,
        )
        self.assertEqual(
            text.count(MEMORY_ACTIVATION_MARKER),
            1,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")',
            text,
        )

    def test_metadata_points_to_the_r100_kernel(self) -> None:
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/arc3-memory-r100-epistemic-lean",
        )
        self.assertEqual(
            metadata["title"],
            "ARC3 Memory R100 Epistemic Lean",
        )
        self.assertEqual(
            metadata["competition_sources"],
            ["arc-prize-2026-arc-agi-3"],
        )


if __name__ == "__main__":
    unittest.main()
