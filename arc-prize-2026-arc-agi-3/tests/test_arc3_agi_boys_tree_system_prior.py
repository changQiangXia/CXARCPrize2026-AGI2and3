from __future__ import annotations

from src.audit_arc3_agi_boys_tree_system_prior_runtime import (
    run_checks as system_prior_runtime_checks,
)
from src.build_arc3_agi_boys_tree_system_prior_candidate import (
    CONTROL_NOTEBOOK,
    INSERTION_INDEX,
    build_notebook,
)
from src.build_arc3_composite_candidate import source


def test_system_prior_candidate_preserves_agi_boys_control() -> None:
    control = __import__("json").loads(CONTROL_NOTEBOOK.read_text())
    notebook = build_notebook()
    assert len(notebook["cells"]) == len(control["cells"]) + 3
    assert notebook["cells"][INSERTION_INDEX]["cell_type"] == "markdown"
    assert all(
        source(notebook["cells"][index]) == source(control["cells"][index])
        for index in range(1, INSERTION_INDEX)
    )
    assert all(
        source(notebook["cells"][INSERTION_INDEX + 3 + offset])
        == source(control["cells"][index])
        for offset, index in enumerate(
            range(INSERTION_INDEX, len(control["cells"]))
        )
    )
    activation = source(notebook["cells"][INSERTION_INDEX + 2])
    assert "A private runtime prior ranks" in activation
    assert '_TREE_ADVISOR_STATUS["prompt_channel"] = "system"' in activation


def test_system_prior_runtime_injects_and_removes_prior() -> None:
    report = system_prior_runtime_checks()
    assert report["ok"] is True
    assert report["checks"]["triggered_system_injection"] is True
    assert report["checks"]["novel_removes_prior"] is True
    assert report["checks"]["user_prior_absent"] is True
