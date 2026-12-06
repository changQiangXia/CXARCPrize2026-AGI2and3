"""Validation tests for the Koushik task-LOO shadow candidate."""

from __future__ import annotations

from src.build_arc2_koushik_task_loo_object_union_skip_candidate import build
from src.validate_arc2_koushik_task_loo_object_union_skip_candidate import (
    validate,
)


def test_task_loo_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["notebook_bytes"] < 1_000_000
    assert report["checks"]["solver_compiles"] is True
