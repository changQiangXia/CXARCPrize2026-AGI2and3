"""Tests for the task-agnostic connector assembly expert."""

from __future__ import annotations

import json
from pathlib import Path

from src.arc2_connector_assembly_expert import expert_guess


ROOT = Path(__file__).resolve().parents[1]


def test_cbebaa_public_evaluation_outputs() -> None:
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
    task = challenges["cbebaa4b"]
    for index, test_case in enumerate(task["test"]):
        prediction, diagnostics = expert_guess(
            task["train"],
            test_case["input"],
        )
        assert diagnostics["status"] == "confident"
        assert prediction == solutions["cbebaa4b"][index]


def test_unrelated_task_abstains() -> None:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    task = challenges["271d71e2"]
    prediction, diagnostics = expert_guess(
        task["train"],
        task["test"][0]["input"],
    )
    assert prediction is None
    assert diagnostics["status"] == "abstain"
