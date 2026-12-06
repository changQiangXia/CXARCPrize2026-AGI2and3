"""Tests for the observed-goal predicate candidate builder."""

from __future__ import annotations

import unittest

from src.build_arc3_frontier_epistemic_lean_candidate import (
    build_notebook as build_lean_notebook,
)
from src.build_arc3_goal_predicate_candidate import (
    GOAL_MODULE,
    build_metadata,
    build_notebook,
)


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


class GoalPredicateCandidateBuilderTests(unittest.TestCase):
    def test_adds_only_goal_module_and_activation_to_lean(self) -> None:
        lean = build_lean_notebook()
        candidate = build_notebook()
        self.assertEqual(len(candidate["cells"]), len(lean["cells"]) + 2)
        self.assertEqual(
            sum(
                source(cell).startswith(
                    "%%writefile /kaggle/arc3_goal_predicate_verifier.py\n"
                )
                for cell in candidate["cells"]
            ),
            1,
        )
        self.assertEqual(
            sum(
                "GOAL_PREDICATE_VERIFIER_STATUS" in source(cell)
                for cell in candidate["cells"]
            ),
            1,
        )

    def test_module_prompt_and_switch_are_embedded(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            GOAL_MODULE.read_text(encoding="utf-8"),
            text,
        )
        self.assertIn(
            'setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")',
            text,
        )
        self.assertIn("OBSERVED GOAL PREDICATE VERIFIER", text)
        self.assertIn("_sandbox_bootstrap.py", text)

    def test_title_metadata_and_control_contract(self) -> None:
        notebook = build_notebook()
        self.assertTrue(
            source(notebook["cells"][0]).startswith(
                "# ARC3 Franzen Lean + Observed Goal Predicate Verifier"
            )
        )
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/"
            "arc3-observed-goal-predicate-epistemic-lean",
        )
        self.assertEqual(
            metadata["code_file"],
            "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb",
        )


if __name__ == "__main__":
    unittest.main()
