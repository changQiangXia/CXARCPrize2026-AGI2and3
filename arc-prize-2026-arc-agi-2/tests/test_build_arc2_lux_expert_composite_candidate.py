from src.build_arc2_lux_expert_composite_candidate import build_notebook


def test_lux_expert_composite_contains_all_ordered_layers() -> None:
    notebook, checks = build_notebook()
    assert all(checks.values())
    joined = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    )
    finalizer = joined.index("finalizer_code = r'''")
    rules = joined.index("overlay_unique_rules(")
    sparse = joined.index("for expert_name, expert in experts:")
    assert finalizer < rules < sparse
    assert "run_name='.b'" in joined
    assert "ARC_SKIP_TASKS_FILE" in joined
