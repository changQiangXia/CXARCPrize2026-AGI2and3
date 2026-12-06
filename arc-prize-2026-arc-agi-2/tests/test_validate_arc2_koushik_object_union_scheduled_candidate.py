"""Validation tests for cheap-first Koushik object-union candidate."""

from __future__ import annotations

from src.build_arc2_koushik_object_union_scheduled_candidate import build
from src.validate_arc2_koushik_object_union_scheduled_candidate import (
    validate,
)


def test_scheduled_koushik_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["cost_order_present"] is True
