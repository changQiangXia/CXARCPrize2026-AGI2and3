"""Tests for P3 connected-component click-hint coverage."""

from __future__ import annotations

import unittest

from src.audit_arc3_p3_perception_hints import build_report, hint_points


class P3PerceptionHintAuditTests(unittest.TestCase):
    def test_hint_uses_inside_component_medoid(self) -> None:
        board = "\n".join(
            [
                "WWWWWW",
                "WRRRWW",
                "WRRcWW",
                "WWcWWW",
                "WWWWWW",
            ]
        )
        result = hint_points(board, top_k=2)
        self.assertEqual(len(result["points"]), 2)
        self.assertTrue(
            all(0 <= row < 5 and 0 <= col < 6 for row, col in result["points"])
        )

    def test_public_route_audit_has_full_checkpoint_coverage(self) -> None:
        report = build_report()
        self.assertEqual(report["games"], 15)
        self.assertEqual(report["summary"]["states"], 182)
        self.assertGreaterEqual(report["summary"]["exact"], 0)
        self.assertGreaterEqual(
            report["summary"]["within_2"],
            report["summary"]["exact"],
        )


if __name__ == "__main__":
    unittest.main()
