"""Tests for cross-level action-trace transfer accounting."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_action_trace_transfer import audit, successful_level_sequences


class ActionTraceTransferTests(unittest.TestCase):
    def test_level_sequences_and_transition_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            events = root / "events"
            events.mkdir()
            rows = [
                {
                    "type": "action",
                    "level": 1,
                    "executed_actions": ["RESET"],
                    "level_completed": False,
                },
                {
                    "type": "action",
                    "level": 1,
                    "executed_actions": ["RIGHT", "DOWN"],
                    "level_completed": False,
                },
                {
                    "type": "action",
                    "level": 1,
                    "executed_actions": ["RIGHT"],
                    "level_completed": True,
                },
                {
                    "type": "action",
                    "level": 2,
                    "executed_actions": ["RIGHT", "UP"],
                    "level_completed": True,
                },
            ]
            path = events / "aa00-deadbeef_p0_events.jsonl"
            path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            sequences = successful_level_sequences(path)
            output = root / "audit.json"
            payload = audit(events, output=output)
            self.assertTrue(output.is_file())
        self.assertEqual(sequences[1], ["RIGHT", "DOWN", "RIGHT"])
        self.assertEqual(sequences[2], ["RIGHT", "UP"])
        self.assertEqual(payload["summary"]["adjacent_transitions"], 1)
        transition = payload["transitions"][0]
        self.assertEqual(transition["first_action_match"], 1)
        self.assertAlmostEqual(transition["position_match_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
