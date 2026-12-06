"""Tests for the score-first deterministic ARC3 composite builder."""

from __future__ import annotations

import json
import unittest

from src.build_arc3_composite_candidate import (
    GOAL_MODULE,
    HARNESS_PATCH,
    compress_writefile_cells,
    embedded_file_source,
    build_metadata,
    build_notebook,
    source,
)


class CompositeCandidateBuilderTests(unittest.TestCase):
    def test_notebook_combines_all_surviving_mechanisms(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn("ARC3 Score-First Deterministic Composite", text)
        self.assertEqual(
            text.count(
                'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "1")'
            ),
            1,
        )
        self.assertEqual(
            text.count(
                'os.environ.setdefault("ARC3_PHASE_FAILURE_GUARD", "1")'
            ),
            1,
        )
        self.assertEqual(
            text.count(
                'setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")'
            ),
            1,
        )
        self.assertIn(GOAL_MODULE.read_text(encoding="utf-8"), text)

    def test_failed_alternatives_remain_disabled(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            'os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")',
            text,
        )
        self.assertIn(
            'os.environ.setdefault("ARC3_PHASE_FAILURE_HINTS", "0")',
            text,
        )
        self.assertNotIn(
            'setdefault("ARC3_PHASE_FAILURE_KEY_MODE"',
            text,
        )

    def test_kaggle_inputs_use_unique_marker_resolution(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn("def _resolve_arc3_input(", text)
        self.assertIn('"benchmark_initial.pkl"', text)
        self.assertIn('"requirements.lock"', text)
        self.assertIn(
            '"intel-qwen3.8-flash-next-w4a16-autoround"',
            text,
        )
        self.assertIn(
            '"albucino-qwen3-8-flash-next-drafter"',
            text,
        )
        self.assertIn("ARC_WHEELS_DIR = _resolve_arc3_named_dir(", text)
        self.assertIn(
            'Path(ARC_WHEELS_DIR).parent / "environment_files"',
            text,
        )

    def test_metadata_points_to_composite_kernel(self) -> None:
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/arc3-score-first-deterministic-composite",
        )
        self.assertEqual(
            metadata["title"],
            "ARC3 Score-First Deterministic Composite",
        )
        self.assertEqual(
            metadata["competition_sources"],
            ["arc-prize-2026-arc-agi-3"],
        )

    def test_large_embedded_files_are_lossless_and_below_limit(self) -> None:
        notebook = compress_writefile_cells(build_notebook())
        payload, count = embedded_file_source(
            notebook,
            "/kaggle/harness-changes.patch",
        )
        self.assertEqual(count, 1)
        self.assertEqual(
            payload,
            HARNESS_PATCH.read_text(encoding="utf-8"),
        )
        goal, goal_count = embedded_file_source(
            notebook,
            "/kaggle/arc3_goal_predicate_verifier.py",
        )
        self.assertEqual(goal_count, 1)
        self.assertEqual(
            goal,
            GOAL_MODULE.read_text(encoding="utf-8"),
        )
        encoded = json.dumps(
            notebook,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        self.assertLess(len(encoded), 1_000_000)


if __name__ == "__main__":
    unittest.main()
