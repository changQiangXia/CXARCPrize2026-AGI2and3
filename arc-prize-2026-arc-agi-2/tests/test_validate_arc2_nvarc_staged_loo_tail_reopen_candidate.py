"""Validation tests for the tail-reopen scheduler candidate."""

from __future__ import annotations

from src.build_arc2_nvarc_staged_loo_tail_reopen_candidate import build
from src.validate_arc2_nvarc_staged_loo_tail_reopen_candidate import validate


def test_tail_reopen_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["tail_reopen_condition_exact"] is True
