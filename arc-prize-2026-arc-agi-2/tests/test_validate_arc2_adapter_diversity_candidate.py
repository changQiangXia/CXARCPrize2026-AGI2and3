from __future__ import annotations

from src.build_arc2_adapter_diversity_candidate import OUTPUT_DIR
from src.validate_arc2_adapter_diversity_candidate import validate


def test_adapter_diversity_candidate_static_validation() -> None:
    report = validate(OUTPUT_DIR)
    assert report["ok"], report["checks"]
    assert report["notebook_bytes"] < 1_000_000
