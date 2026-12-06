from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.arc2_shape_repair_source import patch_solver_source


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_exact"
    / "candidate_arc2_koushik_v1_exact.ipynb"
)


def _solver_source() -> str:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for cell in notebook["cells"]:
        source = cell.get("source", "")
        text = "".join(source) if isinstance(source, list) else source
        if text.startswith("%%writefile arc_solver.py\n"):
            return text.split("\n", 1)[1]
    raise AssertionError("solver cell not found")


class ShapeRepairSourceTests(unittest.TestCase):
    def test_patch_compiles_and_inserts_one_repair_pass(self) -> None:
        patched = patch_solver_source(_solver_source())
        compile(patched, "<patched-solver>", "exec")
        self.assertEqual(patched.count("ARC_SHAPE_REPAIR"), 1)
        self.assertEqual(
            patched.count("allowed_by_index=allowed_by_index"),
            2,
        )
        self.assertIn("shape repair skipped", patched)
        self.assertIn('subkey + ".shape"', patched)


if __name__ == "__main__":
    unittest.main()
