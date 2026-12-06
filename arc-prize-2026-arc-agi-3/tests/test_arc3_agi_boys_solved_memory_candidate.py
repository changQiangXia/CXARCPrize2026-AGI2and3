from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_agi_boys_solved_memory_candidate import (
    build,
    build_notebook,
)
from src.build_arc3_composite_candidate import source
from src.validate_arc3_agi_boys_solved_memory_candidate import validate


class AgiBoysSolvedMemoryCandidateTests(unittest.TestCase):
    def test_builder_changes_only_identity_and_profile(self) -> None:
        notebook = build_notebook()
        self.assertEqual(len(notebook["cells"]), 45)
        self.assertIn("Solved Memory", source(notebook["cells"][0]))
        self.assertIn(
            'os.environ.get("ARC3_COMPOSITE_PROFILE", "v3")',
            source(notebook["cells"][30]),
        )

    def test_built_candidate_validates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidate"
            validation_path = Path(directory) / "validation.json"
            build(output)
            report = validate(output, output=validation_path)
            self.assertTrue(report["ok"], report["failed"])
            self.assertEqual(report["changed_cell_indices"], [0, 30])
            self.assertTrue(validation_path.is_file())
            manifest = json.loads(
                (output / "candidate_manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(
                manifest["promotion_status"],
                "held_public_memory_family_within_noise",
            )


if __name__ == "__main__":
    unittest.main()
