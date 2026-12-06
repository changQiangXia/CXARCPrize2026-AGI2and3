"""Validation tests for the source-bound NVARC staged candidate."""

from __future__ import annotations

from src.build_arc2_nvarc_staged_loo_candidate import build
from src.validate_arc2_nvarc_staged_loo_candidate import validate


def test_nvarc_staged_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["stable_seed_used"] is True
    assert report["checks"]["base_train_before_loo"] is True
