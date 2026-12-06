"""Tests for adapter candidate variant validation."""

from __future__ import annotations

import tempfile
from pathlib import Path

from src.build_arc2_adapter_candidate_variant import build
from src.validate_arc2_adapter_candidate_variant import validate


def test_variant_round_trip() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        output = Path(temporary) / "candidate"
        build(
            adapter_dataset="example/new-adapter",
            adapter_sha256="b" * 64,
            output_dir=output,
            kernel_id="example/new-kernel",
            kernel_title="New kernel",
            dev_tasks="11111111,22222222",
        )
        report = validate(output)
        assert report["ok"], report["checks"]
