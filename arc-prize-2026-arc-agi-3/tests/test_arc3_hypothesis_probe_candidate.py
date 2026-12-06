"""Tests for the generated hypothesis-probe candidate."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_hypothesis_probe_candidate import (
    EVIDENCE_MODULE,
    NOTEBOOK_NAME,
    PROBE_MODULE,
    build,
    build_notebook,
)
from src.build_arc3_memory_candidate import build_notebook as build_memory
from src.validate_arc3_hypothesis_probe_candidate import validate


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


class HypothesisProbeCandidateTests(unittest.TestCase):
    def test_only_probe_cells_are_added_to_memory_candidate(self) -> None:
        base_cells = build_memory()["cells"]
        cells = build_notebook()["cells"]
        inserted = [
            cell
            for cell in cells
            if source(cell).startswith(
                "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
            )
            or source(cell).startswith(
                "%%writefile /kaggle/arc3_state_evidence.py\n"
            )
            or source(cell).startswith(
                "# Install the trigger-only hypothesis probe"
            )
        ]
        self.assertEqual(len(inserted), 3)
        stripped = [cell for cell in cells if cell not in inserted]
        self.assertEqual(len(stripped), len(base_cells))
        for base, current in zip(base_cells, stripped):
            current_source = source(current)
            if current_source.startswith(
                "# ARC3 Franzen Memory + Hypothesis Probe Candidate"
            ):
                self.assertEqual(
                    base["cell_type"],
                    "markdown",
                )
                continue
            self.assertEqual(source(base), current_source)

    def test_probe_module_is_embedded_exactly(self) -> None:
        cells = build_notebook()["cells"]
        matches = [
            source(cell)
            for cell in cells
            if source(cell).startswith(
                "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
            )
        ]
        self.assertEqual(len(matches), 1)
        self.assertEqual(
            matches[0].split("\n", 1)[1],
            PROBE_MODULE.read_text(encoding="utf-8"),
        )
        evidence_matches = [
            source(cell)
            for cell in cells
            if source(cell).startswith(
                "%%writefile /kaggle/arc3_state_evidence.py\n"
            )
        ]
        self.assertEqual(len(evidence_matches), 1)
        self.assertEqual(
            evidence_matches[0].split("\n", 1)[1],
            EVIDENCE_MODULE.read_text(encoding="utf-8"),
        )

    def test_generated_candidate_passes_static_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "candidate"
            build(output)
            report = validate(output)
            self.assertTrue(report["ok"], report["failed"])
            self.assertTrue(report["ready_for_local_ab"])
            self.assertFalse(report["ready_for_remote_dev"])
            notebook = json.loads(
                (output / NOTEBOOK_NAME).read_text(encoding="utf-8")
            )
            self.assertTrue(notebook["cells"])


if __name__ == "__main__":
    unittest.main()
