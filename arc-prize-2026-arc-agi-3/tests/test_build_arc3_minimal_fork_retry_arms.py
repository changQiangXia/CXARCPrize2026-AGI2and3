"""Tests for the minimal fork/retry matched-arm matrix."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.build_arc3_minimal_fork_retry_arms import build_arms
from src.validate_arc3_minimal_fork_retry_arms import validate


class MinimalForkRetryArmTests(unittest.TestCase):
    def test_matrix_builds_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            matrix = build_arms(root / "arms")
            report = validate(
                root / "arms",
                output=root / "readiness.json",
            )
            with self.assertRaises(RuntimeError):
                build_arms(root / "arms")

        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_local_ab"])
        self.assertFalse(report["ready_for_remote_dev"])
        self.assertEqual(
            set(matrix["arms"]),
            {
                "memory_control",
                "probe_reset_control",
                "fork_only",
                "retry_only",
                "combined_stack",
            },
        )
        self.assertEqual(
            matrix["stages"]["stage1"]["arms"],
            [
                "memory_control",
                "probe_reset_control",
                "retry_only",
            ],
        )
        self.assertEqual(
            matrix["stages"]["stage2"]["arms"],
            [
                "probe_reset_control",
                "fork_only",
                "retry_only",
                "combined_stack",
            ],
        )
        self.assertEqual(
            matrix["stages"]["stage3"]["arms"],
            [
                "probe_reset_control",
                "retry_only",
                "combined_stack",
            ],
        )
        self.assertEqual(
            matrix["stages"]["stage3"]["target_passes_per_arm"],
            8,
        )
        self.assertEqual(
            matrix["arms"]["combined_stack"]["switches"][
                "ARC3_HP_EARLY_FORK"
            ],
            "1",
        )
        self.assertEqual(
            matrix["arms"]["memory_control"]["switches"][
                "ARC3_HYPOTHESIS_PROBE"
            ],
            "0",
        )


if __name__ == "__main__":
    unittest.main()
