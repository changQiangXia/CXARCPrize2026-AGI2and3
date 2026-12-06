from __future__ import annotations

from src.build_arc2_triple_pass_frozen_exact_candidate import (
    KERNEL_ID,
    build,
)
from src.validate_arc2_triple_pass_frozen_exact_candidate import (
    validate,
)


def test_triple_pass_frozen_exact_candidate_builds(tmp_path) -> None:
    manifest = build(tmp_path)
    report = validate(tmp_path)
    assert manifest["kernel_id"] == KERNEL_ID
    assert report["ok"] is True
    assert all(report["checks"].values())
    assert not report["compile_errors"]
    assert report["notebook_bytes"] < 1_000_000
    assert manifest["authorization"] == {
        "kernel_push_authorized": False,
        "remote_dev_authorized": False,
        "competition_submission_authorized": False,
    }
