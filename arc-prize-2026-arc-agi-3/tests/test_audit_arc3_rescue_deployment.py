"""Deployment audit checks for the de-adapted and low-risk candidates."""

from __future__ import annotations

import unittest

from src.audit_arc3_rescue_deployment import build_report


class RescueDeploymentAuditTests(unittest.TestCase):
    def test_all_deadapted_candidates_have_exact_deployment_metadata(self) -> None:
        report = build_report()
        self.assertEqual(
            set(report["candidates"]),
            {
                "H66",
                "H67",
                "H68",
                "H69",
                "H70",
                "H71",
                "H72",
                "H73",
                "H74",
                "H75",
                "H76",
                "H77",
                "H78",
                "H79",
                "H80",
                "H81",
                "H82",
                "H83",
                "H84",
                "H85",
                "H86",
            },
        )
        for name, result in report["candidates"].items():
            self.assertTrue(result["ok"], f"{name}: {result['failed']}")


if __name__ == "__main__":
    unittest.main()
