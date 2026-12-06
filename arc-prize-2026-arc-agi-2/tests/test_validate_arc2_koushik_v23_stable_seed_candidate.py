"""Validation tests for the stable-seed Koushik/V23 candidate."""

from __future__ import annotations

from src.build_arc2_koushik_v23_stable_seed_candidate import build
from src.validate_arc2_koushik_v23_stable_seed_candidate import validate


def test_v23_stable_seed_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["stable_seed_used_once"] is True
