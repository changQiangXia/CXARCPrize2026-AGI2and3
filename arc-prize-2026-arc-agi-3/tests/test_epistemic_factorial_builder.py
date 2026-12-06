"""Tests for the six-arm epistemic factorial builder."""

from __future__ import annotations

import unittest

from src.build_arc3_epistemic_factorial import ARMS, arm_notebook


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


class EpistemicFactorialBuilderTests(unittest.TestCase):
    def test_expected_six_arms_are_defined(self) -> None:
        self.assertEqual(
            set(ARMS),
            {
                "control",
                "role_goal",
                "routing_supervisor",
                "effect_model",
                "full",
                "deterministic_lean",
            },
        )

    def test_lean_arm_has_all_deterministic_switches_on(self) -> None:
        switches = ARMS["deterministic_lean"]["switches"]
        for key in (
            "ARC3_EPISTEMIC_CONTROLLER",
            "ARC3_EPISTEMIC_ROLES",
            "ARC3_EPISTEMIC_GOALS",
            "ARC3_EPISTEMIC_ROUTING",
            "ARC3_EPISTEMIC_SUPERVISOR",
            "ARC3_EPISTEMIC_CANDIDATES",
            "ARC3_EPISTEMIC_WORLD_MODEL",
        ):
            self.assertEqual(switches[key], "1")
        self.assertEqual(switches["ARC3_EPISTEMIC_EFFECT_MODEL"], "0")
        self.assertEqual(switches["ARC3_EPISTEMIC_CLICK_MODEL"], "0")

    def test_lean_notebook_embeds_declared_defaults(self) -> None:
        notebook = arm_notebook("deterministic_lean")
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            'setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")',
            text,
        )
        self.assertIn(
            'setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")',
            text,
        )
        self.assertIn(
            "ARC3 Goal-First Epistemic Factorial - Deterministic Lean Arm",
            text,
        )


if __name__ == "__main__":
    unittest.main()
