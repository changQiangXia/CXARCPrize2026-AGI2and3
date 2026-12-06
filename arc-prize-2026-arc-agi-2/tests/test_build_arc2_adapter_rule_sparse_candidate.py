from src.build_arc2_adapter_rule_sparse_candidate import build_notebook


def test_adapter_rule_sparse_candidate_has_all_fail_open_layers() -> None:
    notebook, checks = build_notebook()
    assert all(checks.values())
    assert len(notebook["cells"]) == 19
    sources = [
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    ]
    joined = "\n".join(sources)
    assert "_RULE_PAYLOADS =" in sources[3]
    assert "[exact-rule prefilter]" in sources[4]
    assert "%%writefile connector_assembly_expert.py" in joined
    assert "%%writefile arc2_code_pack_expert.py" in joined
    assert "overlay_unique_rules(" in joined
    assert "submission = rule_submission" in joined
    assert 'before["attempt_1"] == after["attempt_1"]' in joined
    assert "Connector assembly fail-open" in joined
    assert "Code-pack expert fail-open" in joined
    assert "exact-rule overlay fail-open" in joined
    assert "env = dict(\n    os.environ,\n" in joined
    assert "ARC_GLOBAL_ADAPTER_FILE=adapter_file" in joined
