"""Validation tests for full Koushik object-union stable seed."""

from __future__ import annotations

from src.build_arc2_koushik_object_union_stable_seed_candidate import build
from src.validate_arc2_koushik_object_union_stable_seed_candidate import (
    validate,
)


def test_koushik_object_union_stable_seed_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["attempt1_guard_present"] is True
