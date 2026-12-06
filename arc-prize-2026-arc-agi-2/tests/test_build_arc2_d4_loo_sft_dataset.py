"""Tests for the D4-augmented leave-one-demonstration-out SFT builder."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest

from src.build_arc2_d4_loo_sft_dataset import build


class Arc2D4LooSftDatasetTests(unittest.TestCase):
    def test_small_build_is_task_disjoint_and_balanced(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "dataset"
            manifest = build(
                output_dir=output,
                max_tasks=3,
                max_seq_length=8192,
                geometries=("identity", "rot180"),
            )
            self.assertGreater(manifest["rows"], 0)
            self.assertEqual(manifest["tasks_with_rows"], 3)
            self.assertEqual(
                manifest["leakage_checks"]["task_ids_intersect_evaluation"],
                [],
            )
            self.assertEqual(
                manifest["leakage_checks"][
                    "task_ids_intersect_provided_test"
                ],
                [],
            )
            self.assertEqual(
                manifest["rows_per_geometry"],
                {"identity": manifest["rows"] // 2, "rot180": manifest["rows"] // 2},
            )
            rows = [
                json.loads(line)
                for line in (output / "train.jsonl").read_text(
                    encoding="utf-8"
                ).splitlines()
                if line
            ]
            self.assertEqual(len(rows), manifest["rows"])
            self.assertEqual(len({row["text_sha256"] for row in rows}), len(rows))
            self.assertEqual(
                {row["geometry"] for row in rows},
                {"identity", "rot180"},
            )


if __name__ == "__main__":
    unittest.main()
