"""Tests for ARC3 dev push authorization guards."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.push_arc3_matched_dev import (
    EVIDENCE_SMOKE_PLAN,
    LENGTH_STUB_SCORING_PROMPT_PLAN,
    LENGTH_STUB_SCORING_AUTO_DIFF_PLAN,
    LENGTH_STUB_SCORING_MEMORY_OFF_PLAN,
    LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_PLAN,
    LENGTH_STUB_SCORING_MEMORY_NO_REASONING_PLAN,
    LENGTH_STUB_SCORING_NOOP_GUARD_PLAN,
    LENGTH_STUB_SCORING_STEP_VERIFY_PLAN,
    LENGTH_STUB_SAFE_PLAN,
    SCORING_HARDENING_PLAN,
    SUMMARY_RESCUE_PLAN,
    validate_plan,
)


class PushArc3MatchedDevTests(unittest.TestCase):
    def test_dry_run_does_not_claim_pending_authorization(self) -> None:
        report = validate_plan(EVIDENCE_SMOKE_PLAN, execute=False)
        self.assertTrue(report["ok"], report)
        self.assertEqual(
            set(report["checks"]),
            {"competition_submission_disabled"},
        )

    def test_execute_fails_closed_without_authorization(self) -> None:
        for path in (
            EVIDENCE_SMOKE_PLAN,
            SCORING_HARDENING_PLAN,
            SUMMARY_RESCUE_PLAN,
            LENGTH_STUB_SAFE_PLAN,
            LENGTH_STUB_SCORING_PROMPT_PLAN,
            LENGTH_STUB_SCORING_STEP_VERIFY_PLAN,
            LENGTH_STUB_SCORING_AUTO_DIFF_PLAN,
            LENGTH_STUB_SCORING_MEMORY_OFF_PLAN,
            LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_PLAN,
            LENGTH_STUB_SCORING_MEMORY_NO_REASONING_PLAN,
            LENGTH_STUB_SCORING_NOOP_GUARD_PLAN,
        ):
            report = validate_plan(path, execute=True)
            self.assertFalse(report["ok"])
            self.assertIn("kernel_push_authorized", report["failed"])
            self.assertIn("remote_dev_authorized", report["failed"])

    def test_summary_rescue_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(SUMMARY_RESCUE_PLAN, execute=False)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_length_stub_safe_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(LENGTH_STUB_SAFE_PLAN, execute=False)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_length_stub_prompt_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(LENGTH_STUB_SCORING_PROMPT_PLAN, execute=False)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_step_verify_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(
            LENGTH_STUB_SCORING_STEP_VERIFY_PLAN,
            execute=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_auto_diff_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(
            LENGTH_STUB_SCORING_AUTO_DIFF_PLAN,
            execute=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_memory_off_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(
            LENGTH_STUB_SCORING_MEMORY_OFF_PLAN,
            execute=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_rule_only_memory_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(
            LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_PLAN,
            execute=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_memory_no_reasoning_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(
            LENGTH_STUB_SCORING_MEMORY_NO_REASONING_PLAN,
            execute=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_noop_guard_dry_run_is_ready_but_not_authorized(self) -> None:
        report = validate_plan(
            LENGTH_STUB_SCORING_NOOP_GUARD_PLAN,
            execute=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["status"], "ready_waiting_for_authorization")

    def test_execute_requires_non_scoring_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(
                json.dumps(
                    {
                        "plan_id": "fixture",
                        "authorization": {
                            "kernel_push_authorized": True,
                            "remote_dev_authorized": True,
                            "competition_submission_authorized": False,
                        },
                    }
                ),
                encoding="utf-8",
            )
            self.assertTrue(validate_plan(path, execute=True)["ok"])


if __name__ == "__main__":
    unittest.main()
