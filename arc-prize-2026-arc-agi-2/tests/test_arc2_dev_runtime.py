"""Static regression checks for a meaningful ARC2 kernel dev run."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "candidate_nvarc_adaptive.ipynb"
)


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


class Arc2DevRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        cls.sources = [cell_source(cell) for cell in cls.notebook["cells"]]
        cls.joined = "\n".join(cls.sources)

    def test_dev_budget_exceeds_model_startup(self) -> None:
        self.assertIn(
            "global_end_time = T0 + "
            "(12 * 3600 - 900 if RERUN else 4 * 3600)",
            self.joined,
        )

    def test_dev_tasks_are_explicit_four_task_probe(self) -> None:
        self.assertIn(
            'ARC_COMMIT_TASKS="0934a4d8,36a08778,981571dc,aa4ec2a5"',
            self.joined,
        )
        self.assertNotIn("else 32 * 60", self.joined)

    def test_inference_outputs_are_read_from_working_directory(self) -> None:
        self.assertIn(
            'os.environ["ARC_OUT_DIR"] = '
            '"/kaggle/working/inference_outputs"',
            self.joined,
        )
        self.assertIn(
            'os.environ["ARC_COMMIT_TASKS"] = '
            '"0934a4d8,36a08778,981571dc,aa4ec2a5"',
            self.joined,
        )
        self.assertIn(
            'decoder.load_decoded_results(inference_dir)',
            self.joined,
        )
        self.assertNotIn(
            'decoder.load_decoded_results("/kaggle/inference_outputs")',
            self.joined,
        )

    def test_dev_fails_when_no_adaptive_candidates_exist(self) -> None:
        self.assertIn(
            "dev validation produced no adaptive candidates",
            self.joined,
        )
        self.assertIn(
            "dev validation produced candidates outside committed tasks",
            self.joined,
        )
        self.assertIn('"selected_outputs": sorted(results)', self.joined)


if __name__ == "__main__":
    unittest.main()
