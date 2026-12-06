"""Tests for the Evgen V21 sparse-expert candidate."""

from __future__ import annotations

import hashlib

from src.build_arc2_evgen_v21_sparse_experts_candidate import (
    RULE_MODULES,
    build,
    rule_payload_source,
)
from src.validate_arc2_evgen_v21_sparse_experts_candidate import validate


def test_evgen_sparse_candidate_validates(tmp_path) -> None:
    output = tmp_path / "candidate"
    build(output)
    report = validate(output)
    assert report["ok"] is True
    assert report["checks"]["base_source_hash_exact"] is True
    assert report["checks"]["both_experts_imported"] is True


def test_rule_payload_round_trip(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    exec(compile(rule_payload_source(), "rule_payload.py", "exec"), {})
    for name, (_, expected_hash) in RULE_MODULES.items():
        assert hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() == (
            expected_hash
        )
