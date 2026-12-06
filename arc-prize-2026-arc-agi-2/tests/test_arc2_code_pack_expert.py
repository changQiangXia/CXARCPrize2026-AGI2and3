"""Tests for the 2x2 code-panel packing expert."""

from __future__ import annotations

import json
from pathlib import Path

from src.arc2_code_pack_expert import expert_guess


ROOT = Path(__file__).resolve().parents[1]


def test_f560_second_test_output() -> None:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    task = challenges["f560132c"]
    prediction, diagnostics = expert_guess(
        task["train"],
        task["test"][1]["input"],
    )
    assert diagnostics["status"] == "confident"
    assert prediction == solutions["f560132c"][1]


def test_f560_three_by_three_code_output_abstains() -> None:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    task = challenges["f560132c"]
    prediction, diagnostics = expert_guess(
        task["train"],
        task["test"][0]["input"],
    )
    assert prediction is None
    assert diagnostics["status"] == "abstain"
