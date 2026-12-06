from __future__ import annotations

from src.build_arc2_rule_skip_union_candidate import KERNEL_ID, build
from src.validate_arc2_rule_skip_union_candidate import validate


def test_rule_skip_union_candidate_builds(tmp_path) -> None:
    manifest = build(tmp_path)
    report = validate(tmp_path)
    assert manifest["kernel_id"] == KERNEL_ID
    assert report["ok"] is True
    assert all(report["checks"].values())
    assert not report["compile_errors"]
    assert report["notebook_bytes"] < 1_000_000
    assert manifest["verified_search"]["program_allowlist_count"] == 46
    assert manifest["verified_search"]["test_shaped"][
        "unique_exact_outputs"
    ] == 81
    assert manifest["rule_skip"][
        "test_shaped_fully_covered_tasks"
    ] == 75
