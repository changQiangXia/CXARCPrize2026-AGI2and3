"""Tests for saved solved-level-memory prompt auditing."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_memory_blocks import (
    audit_prompt,
    build,
    memory_variants,
    truncate_reasoning,
)


BLOCK = """\
=== SOLVED LEVELS (test) ===
Level 1 - cleared after 4 actions.
  Your rule: move right.
  Last actions before it cleared: RIGHT, RIGHT
  Your reasoning in the turn that cleared it: try right.
=== END SOLVED LEVELS ===
"""


class MemoryBlockAuditTests(unittest.TestCase):
    def test_prompt_block_metrics_and_duplicate_count(self) -> None:
        result = audit_prompt(BLOCK + "\n" + BLOCK)
        self.assertEqual(result["blocks"], 2)
        self.assertEqual(result["unique_blocks"], 1)
        self.assertEqual(result["levels"], 2)
        self.assertEqual(result["action_tails"], 2)
        self.assertEqual(result["reasoning_tails"], 2)

    def test_build_reports_duplicate_renders(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            prompts = run / "prompts"
            prompts.mkdir()
            (prompts / "game_p0.log").write_text(
                BLOCK + BLOCK,
                encoding="utf-8",
            )
            report = build(run)
            self.assertEqual(report["games"], 1)
            self.assertEqual(report["rendered_blocks"], 2)
            self.assertEqual(report["unique_blocks"], 1)
            self.assertEqual(report["duplicate_renders"], 1)
            self.assertGreater(report["max_chars"], 0)
            original = report["static_variants"]["M0_off"]
            stripped = report["static_variants"][
                "M3_action_tail_plus_rule"
            ]
            self.assertEqual(original["mean_chars"], 0)
            self.assertGreater(stripped["mean_chars"], 0)
            self.assertGreater(
                stripped["mean_reduction_vs_original"],
                0.2,
            )

    def test_memory_variants_remove_the_requested_components(self) -> None:
        long_block = BLOCK.replace(
            "try right.",
            "try right " + ("carefully " * 40),
        )
        variants = memory_variants(
            [
                long_block.split("\n", 1)[1].rsplit(
                    "=== END SOLVED LEVELS ===",
                    1,
                )[0]
            ]
        )
        self.assertIn(
            "Last actions",
            variants["M1_action_tail_only"][0],
        )
        self.assertNotIn("Your rule", variants["M1_action_tail_only"][0])
        self.assertNotIn(
            "Your reasoning",
            variants["M1_action_tail_only"][0],
        )
        self.assertIn("Your rule", variants["M2_rule_only"][0])
        self.assertNotIn("Last actions", variants["M2_rule_only"][0])
        self.assertNotIn("Your reasoning", variants["M3_action_tail_plus_rule"][0])
        self.assertEqual(
            variants["M3_action_tail_plus_rule"],
            variants["M4_reasoning_on_demand_static"],
        )
        self.assertIn(
            "carefully",
            variants["R100_reasoning_suffix"][0],
        )
        self.assertLess(
            len(variants["R100_reasoning_suffix"][0]),
            len(variants["R200_reasoning_suffix"][0]),
        )
        self.assertNotIn(
            "Your reasoning",
            truncate_reasoning(BLOCK, 0),
        )


if __name__ == "__main__":
    unittest.main()
