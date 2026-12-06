"""Tests for the top3 action-prior memory candidate."""

from __future__ import annotations

import unittest

from src.build_arc3_top3_action_prior_candidate import (
    build_metadata,
    build_notebook,
    patched_memory_source,
    source,
)


class Top3ActionPriorCandidateTests(unittest.TestCase):
    def test_patched_memory_source_contains_the_prior_contract(self) -> None:
        text = patched_memory_source()
        self.assertIn("def action_prior(", text)
        self.assertIn("action_prior: bool = False", text)
        self.assertIn("action_prior_min_actions: int = 30", text)
        self.assertIn("Next-level control candidate prior", text)
        self.assertIn("evidence, not command", text)
        self.assertIn('action.startswith("MOUSE(")', text)

    def test_patched_module_ranks_control_history(self) -> None:
        namespace: dict = {}
        exec(
            compile(
                patched_memory_source(),
                "<patched-memory>",
                "exec",
            ),
            namespace,
        )
        prior = namespace["action_prior"](
            [
                {
                    "actions": [
                        "UP",
                        "SPACE",
                        "ACTION1",
                        "MOUSE(ROW=2, COL=3)",
                    ]
                }
            ],
            3,
        )
        self.assertEqual(prior, ["UP", "INTERACT"])
        self.assertEqual(
            namespace["action_prior"](
                [{"actions": ["UP", "UP"]}],
                3,
                30,
            ),
            [],
        )

    def test_notebook_enables_prior_without_changing_lean_defaults(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "1")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR_LIMIT", "3")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS", "30")',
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

    def test_metadata_points_to_top3_prior_kernel(self) -> None:
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/arc3-top3-action-prior-epistemic-lean",
        )
        self.assertEqual(
            metadata["title"],
            "ARC3 Top3 Action Prior Epistemic Lean",
        )


if __name__ == "__main__":
    unittest.main()
