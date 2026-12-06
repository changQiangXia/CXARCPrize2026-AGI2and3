"""Tests for the same-source ARC3 nonregressive v3 control."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_composite_candidate import source
from src.build_arc3_nonregressive_candidate import (
    build_notebook as build_treatment_notebook,
)
from src.build_arc3_nonregressive_v3_control import (
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    build,
    build_metadata,
    build_notebook,
)
from src.validate_arc3_nonregressive_v3_control import validate


class NonregressiveV3ControlTests(unittest.TestCase):
    def test_default_profile_is_v3(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            'environ.get("ARC3_COMPOSITE_PROFILE", "v3")',
            text,
        )
        self.assertNotIn(
            'environ.get("ARC3_COMPOSITE_PROFILE", "safe")',
            text,
        )

    def test_only_title_and_profile_cells_differ(self) -> None:
        treatment = build_treatment_notebook()
        control = build_notebook()
        differing = [
            index
            for index, (left, right) in enumerate(
                zip(treatment["cells"], control["cells"])
            )
            if source(left) != source(right)
        ]
        self.assertEqual(len(treatment["cells"]), len(control["cells"]))
        self.assertEqual(len(differing), 2)

    def test_metadata_uses_private_control_identity(self) -> None:
        metadata = build_metadata()
        self.assertEqual(metadata["id"], KERNEL_ID)
        self.assertEqual(metadata["title"], KERNEL_TITLE)
        self.assertTrue(metadata["is_private"])

    def test_build_is_below_limit_and_records_no_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "control"
            manifest = build(output)
            self.assertTrue((output / NOTEBOOK_NAME).is_file())
            self.assertTrue(manifest["upload"]["below_limit"])
            self.assertFalse(
                manifest["authorization"]["kernel_push_authorized"]
            )
            self.assertFalse(
                manifest["authorization"]["remote_dev_authorized"]
            )
            self.assertFalse(
                manifest["authorization"][
                    "competition_submission_authorized"
                ]
            )
            persisted = json.loads(
                (output / "candidate_manifest.json").read_text()
            )
            self.assertEqual(persisted, manifest)
            report = validate(
                output,
                output=output / "readiness.json",
            )
            self.assertTrue(report["ok"], report["failed"])


if __name__ == "__main__":
    unittest.main()
