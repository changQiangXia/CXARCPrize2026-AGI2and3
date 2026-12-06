"""Validation tests for deterministic staged-LOO candidate."""

from __future__ import annotations

from src.build_arc2_koushik_staged_loo_stable_seed_candidate import build
from src.validate_arc2_koushik_staged_loo_stable_seed_candidate import validate


def test_stable_seed_staged_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["stable_seed_used_once"] is True
    assert report["checks"]["solver_compiles"] is True
