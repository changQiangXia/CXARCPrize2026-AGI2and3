from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.build_arc3_agi_boys_v83_startup_safe_candidate import (
    build,
    build_notebook,
)
from src.build_arc3_composite_candidate import source
from src.validate_arc3_agi_boys_v83_startup_safe_candidate import validate


class StartupSafeCandidateTests(unittest.TestCase):
    def test_only_startup_launcher_and_benchmark_change(self) -> None:
        candidate = build_notebook()
        self.assertEqual(len(candidate["cells"]), 23)
        self.assertIn(
            "ARC3_SERVER_STARTUP_TIMEOUT_S",
            source(candidate["cells"][4]),
        )
        launcher = source(candidate["cells"][12])
        for marker in (
            'env["PYTHONPATH"] = str(clean_py_dir)',
            '"stub" not in str(path).lower()',
            "/usr/local/nvidia/lib64:/usr/lib/x86_64-linux-gnu:",
        ):
            self.assertIn(marker, launcher)
        self.assertIn(
            "GW_ATTEMPTS = 4",
            source(candidate["cells"][20]),
        )

    def test_built_candidate_validates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate"
            validation = Path(directory) / "validation.json"
            build(candidate)
            report = validate(candidate, output=validation)
            self.assertTrue(report["ok"], report["failed"])
            self.assertEqual(report["changed_cell_indices"], [4, 12, 20])


if __name__ == "__main__":
    unittest.main()
