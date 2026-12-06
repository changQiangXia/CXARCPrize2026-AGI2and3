"""Tests for the local ARC3 dev-experiment portfolio."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_dev_portfolio import DEFAULT_PORTFOLIO, validate


class DevPortfolioTests(unittest.TestCase):
    def test_current_portfolio_is_ready_but_not_authorized(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = validate(
                DEFAULT_PORTFOLIO,
                output=Path(directory) / "readiness.json",
            )
        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_user_selection"])
        self.assertFalse(report["remote_execution_authorized"])
        self.assertFalse(report["submission_authorized"])

    def test_rejects_missing_approval_and_non_stage0_protocol(self) -> None:
        portfolio = json.loads(DEFAULT_PORTFOLIO.read_text(encoding="utf-8"))
        portfolio["approval_required_for_each_remote_run"] = False
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = root / "plan.json"
            memory_plan = json.loads(
                (
                    DEFAULT_PORTFOLIO.parent
                    / "experiments"
                    / "plans"
                    / "memory_attribution_4p.json"
                ).read_text(encoding="utf-8")
            )
            memory_plan["execution_protocol"]["stage0_passes_per_arm"] = 2
            plan.write_text(
                json.dumps(memory_plan),
                encoding="utf-8",
            )
            portfolio["experiments"][0]["plan"] = str(plan)
            path = root / "portfolio.json"
            path.write_text(
                json.dumps(portfolio),
                encoding="utf-8",
            )
            report = validate(
                path,
                output=root / "readiness.json",
            )
        self.assertFalse(report["ok"])
        self.assertIn("approval_required", report["failed"])
        self.assertIn(
            "memory-attribution:stage0_one_pass",
            report["failed"],
        )


if __name__ == "__main__":
    unittest.main()
