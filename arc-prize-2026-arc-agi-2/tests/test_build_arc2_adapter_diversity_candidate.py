from __future__ import annotations

from src.build_arc2_adapter_diversity_candidate import build


def test_adapter_diversity_candidate_construction() -> None:
    manifest = build(write=False)
    assert all(manifest["construction_checks"].values())
    assert manifest["treatment"]["base_main_pass"] is True
    assert manifest["treatment"]["base_uncertain_tail_pass"] is True
    assert manifest["treatment"]["adapter_confident_contested_tail"] is True
    assert manifest["treatment"]["attempt1_frozen"] is True
    assert manifest["authorization"]["remote_dev_authorized"] is False
