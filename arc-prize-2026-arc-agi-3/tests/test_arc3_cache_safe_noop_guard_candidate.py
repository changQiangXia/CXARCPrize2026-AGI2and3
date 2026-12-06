"""Tests for the cache-safe plus known-no-op guard candidate."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.build_arc3_cache_safe_noop_guard_candidate import (
    STAGE0_PLAN,
    _differing_cells,
    build,
    build_notebook,
)
from src.build_arc3_composite_candidate import source
from src.build_arc3_evidence_loop_candidate import (
    build as build_parent_candidate,
)
from src.validate_arc3_cache_safe_noop_guard_candidate import (
    _guard_behavior,
    validate,
)


class CacheSafeNoopGuardCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build_parent_candidate("treatment", force=True)
        build_parent_candidate("control", force=True)
        build(force=True)

    def test_notebook_is_single_variable_branch(self) -> None:
        notebook = build_notebook()
        self.assertEqual(_differing_cells(), [0, 30])
        profile = source(notebook["cells"][30])
        self.assertIn('"ARC3_NOOP_REPEAT_GUARD": "1"', profile)
        self.assertIn('"ARC3_REPEAT_STATE_GUARD": "0"', profile)
        self.assertIn('"ARC3_DEATH_REPEAT_GUARD": "0"', profile)
        self.assertIn('"ARC3_DEATH_LEDGER": "0"', profile)

    def test_embedded_guard_blocks_once_then_allows_override(self) -> None:
        behavior = _guard_behavior(build_notebook())
        self.assertTrue(all(behavior.values()), behavior)

    def test_validator_passes(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report["failed"])
        self.assertEqual(report["differing_cell_indices"], [0, 30])
        plan = json.loads(STAGE0_PLAN.read_text(encoding="utf-8"))
        self.assertEqual(
            report["ready_for_remote_dev"],
            plan["authorization"]["remote_dev_authorized"],
        )

    def test_plan_authorization_matches_explicit_approval(self) -> None:
        plan = json.loads(STAGE0_PLAN.read_text(encoding="utf-8"))
        self.assertEqual(plan["passes_per_arm"], 1)
        self.assertFalse(
            plan["authorization"]["competition_submission_authorized"]
        )
        if plan["authorization"]["remote_dev_authorized"]:
            approval_path = Path(
                plan.get(
                    "approval_record",
                    "research/ARC3_DEV_APPROVAL_20261026.json",
                )
            )
            approval = json.loads(
                approval_path.read_text(encoding="utf-8")
            )
            self.assertIn(
                approval["approval_text"],
                {
                    "交dev",
                    "修复之后重新推。建议拉下来日志分析一波先",
                    "全部失败，拉取回执，继续改进",
                },
            )
            self.assertFalse(
                approval["protocol"]["competition_scoring_authorized"]
            )


if __name__ == "__main__":
    unittest.main()
