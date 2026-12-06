"""Tests for transcript-derived ARC3 no-op guard auditing."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_noop_guard_outputs import audit_run


def _write_requests(root: Path) -> None:
    messages = [
        {
            "role": "tool",
            "content": (
                "{'executed': False, 'blocked_action': 'UP', "
                "'stop_reason': 'known_noop'}"
            ),
        },
        {"role": "assistant", "tool_calls": [{"id": "a"}]},
        {
            "role": "tool",
            "content": (
                "{'executed': True, 'action_display': 'RIGHT', "
                "'stop_reason': 'gameplay_changed'}"
            ),
        },
        {
            "role": "tool",
            "content": (
                "{'executed': False, 'blocked_action': 'LEFT', "
                "'stop_reason': 'known_noop'}"
            ),
        },
        {"role": "assistant", "tool_calls": [{"id": "b"}]},
        {
            "role": "tool",
            "content": (
                "{'executed': True, 'action_display': 'LEFT', "
                "'stop_reason': 'gameplay_changed'}"
            ),
        },
    ]
    path = root / "game1-fixture_p0_requests.jsonl"
    path.write_text(
        json.dumps({"messages": messages}) + "\n",
        encoding="utf-8",
    )


class NoopGuardOutputAuditTests(unittest.TestCase):
    def test_scans_all_snapshots_and_deduplicates_tool_calls(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_requests(root)
            path = next(root.glob("*_requests.jsonl"))
            payload = json.loads(path.read_text(encoding="utf-8"))
            with path.open("a", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {"messages": payload["messages"][-2:]}
                    )
                    + "\n"
                )
            report = audit_run(
                root,
                expected_noop_repeat_guard="1",
                expected_games=["game1"],
            )
            self.assertTrue(report["ok"], report["checks"])
            self.assertEqual(report["refusal_events"], 2)
            self.assertEqual(report["immediate_overrides"], 1)
            self.assertEqual(report["redirected_after_refusal"], 1)

    def test_counts_refusal_override_and_redirect(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_requests(root)
            report = audit_run(
                root,
                expected_noop_repeat_guard="1",
                expected_games=["game1"],
            )
            self.assertTrue(report["ok"], report["checks"])
            self.assertEqual(report["refusal_events"], 2)
            self.assertEqual(report["immediate_overrides"], 1)
            self.assertEqual(report["redirected_after_refusal"], 1)
            self.assertEqual(report["unresolved_refusals"], 0)
            self.assertTrue(report["activated"])
            self.assertFalse(report["inert_on_observed_run"])

    def test_guard_disabled_rejects_observed_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_requests(root)
            report = audit_run(
                root,
                expected_noop_repeat_guard="0",
            )
            self.assertFalse(report["ok"])
            self.assertFalse(
                report["checks"]["refusals_absent_when_guard_disabled"]
            )

    def test_missing_request_logs_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = audit_run(Path(directory))
            self.assertFalse(report["ok"])
            self.assertFalse(report["checks"]["request_logs_found"])


if __name__ == "__main__":
    unittest.main()
