from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_agi_boys_notebook import (
    _canonical_source_hash,
    _cell_sources,
)
from src.build_arc3_agi_boys_exact23_candidate import (
    PUBLIC_CANONICAL_SHA256,
    PUBLIC_NOTEBOOK,
    _sanitized_notebook,
    build,
)
from src.validate_arc3_agi_boys_exact23_candidate import validate


class Exact23CandidateTests(unittest.TestCase):
    def test_sanitizer_preserves_all_cell_sources(self) -> None:
        public = __import__("json").loads(
            PUBLIC_NOTEBOOK.read_text(encoding="utf-8")
        )
        sanitized = _sanitized_notebook()
        self.assertEqual(len(sanitized["cells"]), 23)
        self.assertEqual(_cell_sources(sanitized), _cell_sources(public))
        self.assertEqual(
            _canonical_source_hash(sanitized),
            PUBLIC_CANONICAL_SHA256,
        )

    def test_built_candidate_validates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate"
            validation = Path(directory) / "validation.json"
            build(candidate)
            report = validate(candidate, output=validation)
            self.assertTrue(report["ok"], report["failed"])
            self.assertEqual(report["canonical_cell_source_sha256"],
                             PUBLIC_CANONICAL_SHA256)
            self.assertLess(report["notebook_bytes"], 1_000_000)


if __name__ == "__main__":
    unittest.main()
