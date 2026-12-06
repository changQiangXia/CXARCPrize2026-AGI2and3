from __future__ import annotations

import json
from pathlib import Path

from src.validate_arc2_uncovered_tail_dev_receipt import run_checks


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def test_valid_receipt_requires_real_tail_candidate(tmp_path):
    output = tmp_path / "output"
    inference = output / "inference_outputs"
    inference.mkdir(parents=True)
    challenge_path = tmp_path / "challenges.json"
    _write_json(
        challenge_path,
        {"task-1": {"test": [{"input": [[0]]}]}},
    )
    _write_json(
        output / "arc2_uncovered_tail_status.json",
        {
            "enabled": True,
            "tasks": ["task-1"],
            "returncode": 0,
        },
    )
    _write_json(output / "arc2_uncovered_tail_tasks.json", ["task-1"])
    (inference / "task-1_0.primary").write_text("primary")
    (inference / "task-1_0.tail.p3").write_text("tail")
    _write_json(
        output / "submission.json",
        {
            "task-1": [
                {
                    "attempt_1": [[1]],
                    "attempt_2": [[1]],
                }
            ]
        },
    )
    _write_json(output / "qwen_baseline_submission.json", {})
    _write_json(output / "astra_expert_diagnostics.json", {})
    (output / "kernel.log").write_text("complete")

    report = run_checks(output, challenge_path, "task-1")
    assert report["ok"] is True
    assert report["checks"]["tail_candidate_present"] is True


def test_receipt_rejects_missing_tail_candidate(tmp_path):
    output = tmp_path / "output"
    (output / "inference_outputs").mkdir(parents=True)
    challenge_path = tmp_path / "challenges.json"
    _write_json(
        challenge_path,
        {"task-1": {"test": [{"input": [[0]]}]}},
    )
    _write_json(
        output / "arc2_uncovered_tail_status.json",
        {
            "enabled": True,
            "tasks": ["task-1"],
            "returncode": 0,
        },
    )
    _write_json(output / "arc2_uncovered_tail_tasks.json", ["task-1"])
    (output / "inference_outputs" / "task-1_0.primary").write_text("primary")
    _write_json(
        output / "submission.json",
        {"task-1": [{"attempt_1": [[1]], "attempt_2": [[1]]}]},
    )
    _write_json(output / "qwen_baseline_submission.json", {})
    _write_json(output / "astra_expert_diagnostics.json", {})
    (output / "kernel.log").write_text("complete")

    report = run_checks(output, challenge_path, "task-1")
    assert report["ok"] is False
    assert report["checks"]["tail_candidate_present"] is False
