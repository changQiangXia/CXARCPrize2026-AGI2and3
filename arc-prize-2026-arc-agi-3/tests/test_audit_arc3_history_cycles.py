"""Tests for action signatures used by the history-cycle audit."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.audit_arc3_history_cycles import _action_signature, _rate


class HistoryCycleAuditTests(unittest.TestCase):
    def test_mouse_signature_normalizes_benchmark_data(self) -> None:
        self.assertEqual(
            _action_signature(
                {"id": "ACTION6", "data": {"x": 4, "y": 7}}
            ),
            "MOUSE(row=7,col=4)",
        )
        self.assertEqual(
            _action_signature({"id": "ACTION4", "data": {}}),
            "ACTION4",
        )
        self.assertEqual(_rate(1, 4), 0.25)
        self.assertEqual(_rate(1, 0), 1.0)

    def test_saved_cycle_audit_invariants(self) -> None:
        path = Path("research/ARC3_HISTORY_CYCLE_AUDIT_20261029.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        all_rows = payload["summary"]["all"]
        self.assertEqual(payload["summary"]["runs"], 500)
        self.assertEqual(payload["summary"]["replay_errors"], 0)
        self.assertLessEqual(
            all_rows["repeated_noop_state_action"],
            all_rows["exact_noop"],
        )
        self.assertLessEqual(
            all_rows["repeated_noop_state_action"],
            all_rows["repeated_state_action"],
        )
        self.assertEqual(all_rows["repeated_noop_state_action"], 2272)
        self.assertEqual(all_rows["actionable_repeated_noop"], 387)
        self.assertGreater(
            all_rows["level1_repeated_noop"],
            all_rows["actionable_repeated_noop"],
        )
        self.assertEqual(
            payload["summary"]["positive_score"][
                "actionable_repeated_noop"
            ],
            387,
        )
        self.assertEqual(
            payload["summary"]["zero_score"][
                "actionable_repeated_noop"
            ],
            0,
        )
        self.assertGreater(
            payload["summary"]["zero_score"]["level1_repeated_noop"],
            0,
        )


if __name__ == "__main__":
    unittest.main()
