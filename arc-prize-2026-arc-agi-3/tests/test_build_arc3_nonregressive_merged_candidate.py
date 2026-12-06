"""Tests for the merged nonregressive ARC3 candidate."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_composite_candidate import source
from src.build_arc3_nonregressive_candidate import (
    build_notebook as build_safe_notebook,
)
from src.build_arc3_nonregressive_merged_candidate import (
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    build,
    build_metadata,
    build_notebook,
)
from src.validate_arc3_nonregressive_merged_candidate import validate


class NonregressiveMergedCandidateTests(unittest.TestCase):
    def test_default_profile_is_merged(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            'environ.get("ARC3_COMPOSITE_PROFILE", "merged")',
            text,
        )
        self.assertIn('elif _PROFILE == "merged":', text)

    def test_only_title_and_profile_cells_differ_from_safe(self) -> None:
        safe = build_safe_notebook()
        merged = build_notebook()
        differing = [
            index
            for index, (left, right) in enumerate(
                zip(safe["cells"], merged["cells"])
            )
            if source(left) != source(right)
        ]
        self.assertEqual(len(safe["cells"]), len(merged["cells"]))
        self.assertEqual(len(differing), 2)

    def test_metadata_identity(self) -> None:
        metadata = build_metadata()
        self.assertEqual(metadata["id"], KERNEL_ID)
        self.assertEqual(metadata["title"], KERNEL_TITLE)
        self.assertTrue(metadata["is_private"])

    def test_build_and_validate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "merged"
            manifest = build(output)
            self.assertTrue((output / NOTEBOOK_NAME).is_file())
            self.assertTrue(manifest["upload"]["below_limit"])
            self.assertFalse(
                manifest["authorization"]["kernel_push_authorized"]
            )
            self.assertFalse(
                manifest["authorization"]["remote_dev_authorized"]
            )
            report = validate(
                output,
                output=output / "readiness.json",
            )
            self.assertTrue(report["ok"], report["failed"])
            persisted = json.loads(
                (output / "candidate_manifest.json").read_text()
            )
            self.assertEqual(persisted, manifest)


if __name__ == "__main__":
    unittest.main()
