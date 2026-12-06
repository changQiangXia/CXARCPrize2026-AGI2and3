import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_safe_empty"
    / "candidate_arc2_koushik_v1_astra_safe_empty.ipynb"
)


def _source(cell):
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def test_only_finalizer_changes():
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    candidate = json.loads(CANDIDATE.read_text(encoding="utf-8"))
    assert len(candidate["cells"]) == len(control["cells"]) == 12
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control["cells"], candidate["cells"])
        )
        if _source(left) != _source(right)
    ]
    assert changed == [10]


def test_safe_empty_rule_is_narrow():
    finalizer = _source(
        json.loads(CANDIDATE.read_text(encoding="utf-8"))["cells"][10]
    )
    compile(finalizer, "<finalizer>", "exec")
    assert 'if row["attempt_2"] == [[0]]:' in finalizer
    assert 'row["attempt_2"] = copy.deepcopy(test_case["input"])' in finalizer
    assert "safe empty attempt_2 fills:" in finalizer
