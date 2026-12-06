"""Validation checks for the low-risk length/dead-stub candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_memory_v3_length_stub_safe_candidate import validate


class MemoryV3LengthStubSafeTests(unittest.TestCase):
    def test_candidate_passes_all_fail_closed_checks(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report["failed"])
        self.assertEqual(report["extra_cell_indexes"], [7, 22])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)
        self.assertTrue(report["checks"]["scored_memory_byte_exact"])
        self.assertTrue(report["checks"]["scored_harness_patch_byte_exact"])
        self.assertTrue(report["checks"]["scored_gameplay_policy_env_exact"])


if __name__ == "__main__":
    unittest.main()
