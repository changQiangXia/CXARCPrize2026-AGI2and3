"""Tests for the deterministic-only epistemic lean builder."""

from __future__ import annotations

import unittest

from src.build_arc3_frontier_epistemic_lean_candidate import (
    build_metadata,
    build_notebook,
)


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


class EpistemicLeanBuilderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.notebook = build_notebook()
        cls.text = "\n".join(source(cell) for cell in cls.notebook["cells"])

    def test_title_identifies_lean_arm(self) -> None:
        self.assertIn(
            "# ARC3 Franzen Deterministic Epistemic Lean Arm",
            self.text,
        )

    def test_learned_priors_default_off(self) -> None:
        self.assertIn(
            'setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")',
            self.text,
        )
        self.assertIn(
            'setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")',
            self.text,
        )

    def test_deterministic_tool_switches_default_on(self) -> None:
        for switch in (
            "ARC3_EPISTEMIC_ROLES",
            "ARC3_EPISTEMIC_GOALS",
            "ARC3_EPISTEMIC_ROUTING",
            "ARC3_EPISTEMIC_CANDIDATES",
            "ARC3_EPISTEMIC_SUPERVISOR",
            "ARC3_EPISTEMIC_WORLD_MODEL",
        ):
            self.assertIn(f'setdefault("{switch}", "1")', self.text)

    def test_metadata_points_to_lean_kernel(self) -> None:
        metadata = build_metadata()
        self.assertTrue(metadata["id"].endswith("epistemic-lean"))
        self.assertTrue(metadata["is_private"])
        self.assertFalse(metadata["enable_internet"])


if __name__ == "__main__":
    unittest.main()
