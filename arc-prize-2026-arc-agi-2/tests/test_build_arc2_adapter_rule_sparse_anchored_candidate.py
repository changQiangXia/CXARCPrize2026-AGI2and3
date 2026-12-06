from src.build_arc2_adapter_rule_sparse_anchored_candidate import (
    build_notebook,
)


def test_anchored_adapter_rule_candidate_is_fail_open_and_rank_capped() -> None:
    notebook, checks = build_notebook()
    assert all(checks.values())
    joined = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    )
    assert "%%" + "writefile arc2_anchored_consensus_selector.py" in joined
    assert "from arc2_anchored_consensus_selector import select_all" in joined
    assert "MAX_NOVEL_RANK = 3" in joined
    assert "if rank > MAX_NOVEL_RANK:" in joined
    assert "support < views" in joined
    assert "incumbent_hashes" in joined
    assert "rank == 2 else full_base_hashes" in joined
    assert "arc2_consensus_diversity_selector" not in joined
    assert "Connector assembly fail-open" in joined
    assert "Code-pack expert fail-open" in joined
    assert "exact-rule overlay fail-open" in joined
