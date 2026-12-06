from __future__ import annotations

import json
import textwrap
from pathlib import Path

from src.audit_arc3_agi_boys_tree_system_prior_runtime import (
    run_checks as host_runtime_checks,
)
from src.build_arc3_agi_boys_tree_effect_prior_candidate import (
    BASE_NOTEBOOK,
    build_metadata,
    build_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_prior"
    / "arc3_agi_boys_tree_effect_prior.ipynb"
)


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def test_builder_changes_only_title_and_activation() -> None:
    base = json.loads(BASE_NOTEBOOK.read_text())
    notebook = build_notebook()
    assert len(notebook["cells"]) == len(base["cells"])
    changed = [
        index
        for index, (before, after) in enumerate(
            zip(base["cells"], notebook["cells"])
        )
        if _source(before) != _source(after)
    ]
    assert changed == [0, 40, 41]
    module = _source(notebook["cells"][40])
    assert "margin = advice.get(\"margin\")" in module
    assert "margin={float(margin):.6f}; " in module
    assert "candidates, cached_margin = self._cache.pop(key)" in module
    assert "self._cache[key] = (candidates, margin)" in module
    activation = _source(notebook["cells"][41])
    assert "A private runtime prior ranks" not in activation
    assert "Previous action caused no visible change" in activation
    assert "A read-only immediate-effect model predicts" in activation
    assert "margin >= 0.20" in activation
    assert "min_margin=0.04" in activation
    assert build_metadata()["id"] == (
        "intoxicatinglips/arc3-agi-boys-tree-effect-prior"
    )


def test_effect_prior_host_runtime_keeps_system_channel_safe() -> None:
    notebook = json.loads(CANDIDATE_NOTEBOOK.read_text())
    embedded = _source(notebook["cells"][40]).split("\n", 1)[1]
    activation = _source(notebook["cells"][41])
    start = activation.index("_SYSTEM_PRIOR_USER_RE =")
    start = activation.rfind("\n", 0, start) + 1
    marker = "_sys_agent._arc3_tree_system_prior_installed = True"
    end = activation.index(marker) + len(marker)
    bridge_source = textwrap.dedent(activation[start:end]).strip()
    high = host_runtime_checks(
        advisor_source=embedded,
        bridge_source=bridge_source,
        expected_prior=(
            "Previous action caused no visible change. Highest "
            "immediate-effect candidates: LEFT, DOWN. Test one before "
            "repeating that no-op."
        ),
        prior_marker="Previous action caused no visible change.",
        mock_probabilities=(0.1, 0.3, 0.6, 0.1),
    )
    low = host_runtime_checks(
        advisor_source=embedded,
        bridge_source=bridge_source,
        expected_prior=(
            "A read-only immediate-effect model predicts that LEFT and DOWN "
            "are the two most likely board-changing actions."
        ),
        prior_marker="A read-only immediate-effect model predicts",
        mock_probabilities=(0.1, 0.35, 0.5, 0.1),
    )
    assert high["ok"] is True
    assert low["ok"] is True
    assert high["checks"]["triggered_system_injection"] is True
    assert low["checks"]["triggered_system_injection"] is True
    assert high["checks"]["novel_removes_prior"] is True
    assert low["checks"]["novel_removes_prior"] is True
    assert high["checks"]["mouse_last_skipped"] is True
    assert low["checks"]["mouse_last_skipped"] is True
