from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
BASE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)


def _load_plus():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_SOURCE,
    )
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base
    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus_test",
        ROOT / "src" / "exact_rule_library_plus.py",
    )
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    return plus


def test_supplemental_rules_add_two_exact_test_outputs() -> None:
    plus = _load_plus()
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    expected = {
        "0c9aba6e",
        "195ba7dc",
        "00576224",
        "00d62c1b",
    }
    activated = set()
    for task_id in expected:
        predictions = plus.supplemental_predictions(
            challenges[task_id],
            challenges[task_id]["test"][0]["input"],
        )
        assert predictions
        grids = {
            json.dumps(grid, separators=(",", ":"))
            for grid in predictions.values()
        }
        assert len(grids) == 1
        assert np.array_equal(
            np.asarray(next(iter(predictions.values()))),
            np.asarray(solutions[task_id][0]),
        )
        activated.add(task_id)
    assert activated == expected
