"""Validation tests for compact Astra/rule candidate."""

from __future__ import annotations

from src.build_arc2_nvarc_staged_loo_astra_rule_candidate import build
from src.validate_arc2_nvarc_staged_loo_astra_rule_candidate import validate


def test_astra_rule_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["under_one_megabyte"] is True
