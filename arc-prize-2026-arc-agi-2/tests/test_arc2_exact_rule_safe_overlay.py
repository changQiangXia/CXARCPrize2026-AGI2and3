from __future__ import annotations

import json
from pathlib import Path

from src.arc2_exact_rule_safe_overlay import (
    apply_safe_rules,
    unique_exact_rule_prediction,
)


ROOT = Path(__file__).resolve().parents[1]


def _challenges() -> dict:
    return json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )


def test_known_training_placeholder_has_unambiguous_rule() -> None:
    task = _challenges()["007bbfb7"]
    prediction, reasons, groups = unique_exact_rule_prediction(
        task,
        task["test"][0]["input"],
    )
    assert prediction is not None
    assert reasons
    assert groups == 1


def test_safe_overlay_never_changes_distinct_attempts() -> None:
    task = _challenges()["007bbfb7"]
    base = {"007bbfb7": [{"attempt_1": [[1]], "attempt_2": [[2]]}]}
    updated, summary = apply_safe_rules({"007bbfb7": task}, base)
    assert updated == base
    assert summary["activated_count"] == 0
    assert summary["attempt_1_unchanged"] is True


def test_safe_overlay_fills_duplicate_attempt() -> None:
    task = _challenges()["007bbfb7"]
    base = {
        "007bbfb7": [
            {"attempt_1": task["test"][0]["input"], "attempt_2": task["test"][0]["input"]}
        ]
    }
    updated, summary = apply_safe_rules({"007bbfb7": task}, base)
    assert updated["007bbfb7"][0]["attempt_1"] == base["007bbfb7"][0]["attempt_1"]
    assert updated["007bbfb7"][0]["attempt_2"] != base["007bbfb7"][0]["attempt_2"]
    assert summary["activated"] == ["007bbfb7:0"]
