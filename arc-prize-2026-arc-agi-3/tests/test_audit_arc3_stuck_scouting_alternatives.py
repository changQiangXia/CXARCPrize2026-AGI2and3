from __future__ import annotations

import unittest

from src.audit_arc3_stuck_scouting_alternatives import _controls


class StuckScoutingAuditTests(unittest.TestCase):
    def test_controls_preserve_primitive_order(self) -> None:
        self.assertEqual(
            _controls({7, 4, 1, 5, 6}),
            ["UP", "RIGHT", "SPACE", "ACTION7"],
        )

    def test_controls_ignore_unavailable(self) -> None:
        self.assertEqual(_controls({2, 3}), ["DOWN", "LEFT"])


if __name__ == "__main__":
    unittest.main()
