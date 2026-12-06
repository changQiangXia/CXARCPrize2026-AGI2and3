"""Validation tests for the source-bound NVARC rule-union candidate."""

from __future__ import annotations

from src.build_arc2_nvarc_staged_loo_rule_union_candidate import build
from src.validate_arc2_nvarc_staged_loo_rule_union_candidate import validate


def test_rule_union_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["rule_overlay_after_selection"] is True
    assert report["checks"]["under_one_megabyte"] is True
