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


def _load_extended():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        BASE_SOURCE,
    )
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base

    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus",
        ROOT / "src" / "exact_rule_library_plus.py",
    )
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    sys.modules["exact_rule_library_plus"] = plus

    extended_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_extended_test",
        ROOT / "src" / "exact_rule_library_extended.py",
    )
    extended = importlib.util.module_from_spec(extended_spec)
    extended_spec.loader.exec_module(extended)
    return extended


def test_object_remap_bank_adds_safe_signature_and_rejects_wrong_one() -> None:
    extended = _load_extended()
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_training_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    task = challenges["342dd610"]
    prediction = extended._object_remap_prediction(
        task,
        task["test"][0]["input"],
    )
    assert prediction is not None
    assert np.array_equal(
        np.asarray(prediction),
        np.asarray(solutions["342dd610"][0]),
    )

    rejected = challenges["df9fd884"]
    assert (
        extended._object_remap_prediction(
            rejected,
            rejected["test"][0]["input"],
        )
        is None
    )
