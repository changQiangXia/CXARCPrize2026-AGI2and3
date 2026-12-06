"""Tests for ARC2 global meta-SFT dataset construction."""

from __future__ import annotations

import unittest

from src.build_arc2_global_meta_sft_dataset import build


class GlobalMetaSFTDatasetTests(unittest.TestCase):
    def test_dataset_is_task_disjoint(self) -> None:
        manifest = build(limit=16, max_seq_length=4096)
        self.assertEqual(manifest["written_samples"], 16)
        self.assertEqual(
            manifest["leakage_checks"][
                "selected_intersects_evaluation"
            ],
            [],
        )
        self.assertEqual(
            manifest["leakage_checks"][
                "selected_intersects_provided_test"
            ],
            [],
        )
        self.assertLessEqual(manifest["max_token_count"], 4096)


if __name__ == "__main__":
    unittest.main()

