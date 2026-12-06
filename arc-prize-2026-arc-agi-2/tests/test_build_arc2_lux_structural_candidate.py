from src.build_arc2_lux_structural_candidate import build_notebook


def test_lux_structural_builder_preserves_dual_pass_anchor() -> None:
    notebook, checks = build_notebook()
    assert all(checks.values())
    joined = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    )
    assert joined.count(
        "%%writefile arc2_consensus_diversity_selector.py\n"
    ) == 1
    assert "sel_a = select_all(dec_a.decoded_results)[0]" in joined
    assert "sel_p = select_all(pooled.decoded_results)[0]" in joined
    assert "sel_a[bk][1]" in joined
