from src.build_arc2_adapter_sparse_experts_candidate import build_notebook


def test_adapter_sparse_candidate_keeps_safety_checks() -> None:
    notebook, checks = build_notebook()
    assert all(checks.values())
    assert len(notebook["cells"]) == 17
    sources = [
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    ]
    joined = "\n".join(sources)
    assert "%%writefile connector_assembly_expert.py" in joined
    assert "%%writefile arc2_code_pack_expert.py" in joined
    assert "before[\"attempt_1\"] == after[\"attempt_1\"]" in joined
    assert "Connector assembly fail-open" in joined
    assert "Code-pack expert fail-open" in joined
    assert "selection_diagnostics.json" in sources[15]
