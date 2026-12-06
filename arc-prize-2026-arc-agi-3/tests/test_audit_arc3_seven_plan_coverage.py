"""Tests for the seven-plan ARC3 coverage audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_seven_plan_coverage import (
    PLAN_DOCS,
    ROWS,
    build,
    render_markdown,
)


class SevenPlanCoverageTests(unittest.TestCase):
    def test_all_seven_plans_are_covered(self) -> None:
        self.assertEqual(set(PLAN_DOCS), {
            "architecture",
            "machine_learning",
            "attention",
            "data",
            "postprocessing",
            "routing",
            "frontier",
        })
        self.assertEqual({row["plan"] for row in ROWS}, set(PLAN_DOCS))

    def test_report_has_no_missing_evidence(self) -> None:
        report = build()
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["summary"]["plans"], 7)
        self.assertEqual(report["summary"]["rows"], len(ROWS))

    def test_remote_only_rows_have_blockers(self) -> None:
        remote = [
            row for row in ROWS if row["status"] == "remote_only"
        ]
        self.assertTrue(remote)
        self.assertTrue(all(row.get("blocker") for row in remote))

    def test_markdown_names_every_plan(self) -> None:
        rendered = render_markdown(build())
        for plan in PLAN_DOCS:
            self.assertIn(f"## {plan}", rendered)


if __name__ == "__main__":
    unittest.main()
