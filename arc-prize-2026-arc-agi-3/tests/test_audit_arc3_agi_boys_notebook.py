"""Tests for the public AGI Boys notebook migration audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_agi_boys_notebook import audit


class AgiBoysNotebookAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = audit()

    def test_audit_passes(self) -> None:
        self.assertEqual(self.report["failed"], [])
        self.assertTrue(self.report["ok"])

    def test_public_source_and_runtime_are_directly_migrated(self) -> None:
        checks = self.report["checks"]
        self.assertTrue(checks["v83_and_v86_cell_sources_identical"])
        self.assertTrue(checks["project_patch_contains_public_patch_prefix"])
        self.assertTrue(checks["base_candidate_setup_env_block_exact"])
        self.assertTrue(
            self.report["source"][
                "project_patch_extends_public_with_linux_argv_fix"
            ]
        )

    def test_best_and_latest_versions_are_not_confused(self) -> None:
        versions = self.report["versions"]
        self.assertEqual(versions["best_version"], 83)
        self.assertEqual(versions["best_public_lb"], "35.35")
        self.assertEqual(versions["latest_version"], 86)
        self.assertEqual(versions["latest_public_lb"], "0.00")


if __name__ == "__main__":
    unittest.main()
