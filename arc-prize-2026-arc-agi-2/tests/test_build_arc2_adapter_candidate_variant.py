"""Tests for exact adapter candidate substitution."""

from __future__ import annotations

import unittest

from src.build_arc2_adapter_candidate_variant import transform


class BuildArc2AdapterCandidateVariantTests(unittest.TestCase):
    def test_substitution_removes_template_identity(self) -> None:
        notebook, metadata, manifest, checks = transform(
            adapter_dataset="example/new-adapter",
            adapter_sha256="a" * 64,
            kernel_id="example/new-kernel",
            kernel_title="New kernel",
            dev_tasks="11111111,22222222",
        )
        self.assertTrue(all(checks.values()))
        self.assertEqual(metadata["dataset_sources"], ["example/new-adapter"])
        self.assertEqual(metadata["id"], "example/new-kernel")
        self.assertEqual(manifest["variant"]["adapter_sha256"], "a" * 64)
        self.assertEqual(len(notebook["cells"]), 15)


if __name__ == "__main__":
    unittest.main()
