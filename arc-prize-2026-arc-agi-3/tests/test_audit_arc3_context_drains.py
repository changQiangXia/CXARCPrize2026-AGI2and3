"""Regression tests for context-drain and note-heading auditing."""

from __future__ import annotations

import unittest

from src.audit_arc3_context_drains import (
    DEFAULT_TRANSCRIPTS,
    DEFAULT_VERIFICATION,
    audit_transcripts,
)


class ContextDrainAuditTests(unittest.TestCase):
    def test_memory_dev_has_thirteen_drains(self) -> None:
        report = audit_transcripts(
            DEFAULT_TRANSCRIPTS,
            DEFAULT_VERIFICATION,
        )
        self.assertEqual(report["summary"]["games"], 10)
        self.assertEqual(report["summary"]["games_with_drain"], 10)
        self.assertEqual(report["summary"]["drains"], 13)

    def test_model_uses_plan_but_not_structured_goal_headings(self) -> None:
        report = audit_transcripts(
            DEFAULT_TRANSCRIPTS,
            DEFAULT_VERIFICATION,
        )
        headings = report["model_note_headings"]
        self.assertGreater(headings["Plan:"], 0)
        self.assertEqual(headings["Goal model:"], 0)
        self.assertEqual(headings["World model:"], 0)

    def test_explicit_rule_label_has_high_capture_rate(self) -> None:
        report = audit_transcripts(
            DEFAULT_TRANSCRIPTS,
            DEFAULT_VERIFICATION,
        )
        compliance = report["explicit_label_compliance"]
        self.assertEqual(compliance["rule_requests"], 48)
        self.assertEqual(compliance["rules_captured"], 46)
        self.assertGreaterEqual(compliance["capture_rate"], 0.95)


if __name__ == "__main__":
    unittest.main()
