from src.build_arc2_evgen_consensus_sparse_candidate import build_notebook


def test_evgen_consensus_candidate_keeps_base_and_overlay_guards() -> None:
    notebook, checks = build_notebook()
    assert all(checks.values())
    joined = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    )
    assert (
        "selected_a=select_all(decA.decoded_results)[0]" in joined
    )
    assert (
        "selected_p=select_all(pooled.decoded_results)[0]" in joined
    )
    assert "%%writefile arc2_consensus_diversity_selector.py" in joined
    assert "overlay_unique_rules(" in joined
    assert "connector_assembly_expert.py" in joined
    assert "arc2_code_pack_expert.py" in joined
    assert 'before["attempt_1"] == after["attempt_1"]' in joined
