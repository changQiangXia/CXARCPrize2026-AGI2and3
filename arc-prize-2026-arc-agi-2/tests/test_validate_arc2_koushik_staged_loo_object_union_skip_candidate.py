"""Validation tests for the staged-LOO candidate."""

from __future__ import annotations

from src.build_arc2_koushik_staged_loo_object_union_skip_candidate import (
    build,
)
from src.validate_arc2_koushik_staged_loo_object_union_skip_candidate import (
    validate,
)


def test_staged_loo_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["base_train_before_loo"] is True
    assert report["checks"]["solver_compiles"] is True
