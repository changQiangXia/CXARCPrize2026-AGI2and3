"""Tests for the connector dev diagnostic package."""

from __future__ import annotations

from src.build_arc2_connector_dev_diagnostic_candidate import build


def test_connector_dev_diagnostic_builds(tmp_path) -> None:
    output = tmp_path / "candidate"
    manifest = build(output)
    assert manifest["diagnostic_only"] is True
    assert manifest["debug_tasks"] == ["cbebaa4b"]
    assert all(manifest["construction_checks"].values())
