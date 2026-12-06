from __future__ import annotations

import json

from src.build_arc2_anchored_diversity_candidate import (
    NEW_KERNEL_ID,
    NEW_TITLE,
    OUTPUT,
    transform,
)


def test_anchored_candidate_transform_checks() -> None:
    notebook, metadata, manifest, checks = transform()
    assert all(checks.values())
    assert metadata["id"] == NEW_KERNEL_ID
    assert metadata["title"] == NEW_TITLE
    assert manifest["construction_checks"]["selector_anchor_equals_primary_top1"]
    source = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )
    assert "overlay_anchored_novelty(" in source
    assert "qwen_baseline_submission," in source
    assert "alternate_rejected_unanchored" in source


def test_anchored_candidate_artifact_is_present() -> None:
    metadata = json.loads(
        (OUTPUT / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (OUTPUT / "candidate_manifest.json").read_text(encoding="utf-8")
    )
    assert metadata["id"] == NEW_KERNEL_ID
    assert manifest["authorization"]["kernel_push_authorized"] is False
