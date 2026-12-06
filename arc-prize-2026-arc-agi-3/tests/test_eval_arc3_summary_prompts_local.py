"""Tests for local summary-prompt scoring helpers."""

from __future__ import annotations

import unittest

from src.eval_arc3_summary_prompts_local import (
    build_prompts,
    score_summary,
)


class LocalSummaryPromptEvalTests(unittest.TestCase):
    def test_structured_prompt_contains_contract_and_original_ask(self) -> None:
        prompts = build_prompts()
        self.assertIn("current level", prompts["structured"].lower())
        self.assertIn("next 1-3 concrete probes", prompts["structured"])
        self.assertIn(
            "Summarize everything above",
            prompts["structured"],
        )
        self.assertIn("under 900 characters", prompts["compact"])
        self.assertIn("Do not repeat", prompts["compact"])
        for label in (
            "CURRENT:",
            "VERIFIED:",
            "REFUTED:",
            "OPEN:",
            "PLAN:",
            "BUDGET:",
            "LIMITS:",
        ):
            self.assertIn(label, prompts["handoff"])
        self.assertNotEqual(prompts["generic"], prompts["structured"])
        self.assertNotEqual(prompts["structured"], prompts["compact"])
        self.assertNotEqual(prompts["compact"], prompts["handoff"])

    def test_score_summary_reports_exact_fact_and_field_recall(self) -> None:
        summary = (
            "Current level 3 action 47. Verified evidence says blue key opens "
            "red gate. UP failed. Remaining hypotheses: lever or timed switch. "
            "Plan next probe at (7,9). Remaining time 1540; cooldown 2. "
            "Observed facts are separate from assumptions."
        )
        facts = ["level 3", "47", "blue key", "red gate", "(7,9)", "1540"]
        scored = score_summary(summary, facts)
        self.assertEqual(scored["fact_recall"], 1.0)
        self.assertTrue(all(scored["field_coverage"].values()))

    def test_score_summary_reports_label_and_budget_compliance(self) -> None:
        summary = "\n".join(
            (
                "CURRENT: level 2, step 10, action DOWN.",
                "VERIFIED: observation confirmed by action.",
                "REFUTED: failed LEFT was unsafe.",
                "OPEN: unresolved hypothesis.",
                "PLAN: next probe RIGHT.",
                "BUDGET: remaining 20.",
                "LIMITS: assumption separated from observation.",
            )
        )
        scored = score_summary(summary, ["level 2", "step 10", "DOWN"])
        self.assertEqual(scored["label_coverage_rate"], 1.0)
        self.assertTrue(scored["char_budget_pass"])
        self.assertEqual(scored["board_dump_lines"], 0)


if __name__ == "__main__":
    unittest.main()
