"""Tests for verified ARC2 Python-program candidates."""

from __future__ import annotations

from src.arc2_code_program_agent import (
    aggregate_verified,
    candidate_receipt,
    evaluate_program,
    extract_program,
    task_prompt,
)


TASK = {
    "train": [
        {"input": [[0, 1]], "output": [[1, 0]]},
        {"input": [[1, 0]], "output": [[0, 1]]},
    ],
    "test": [{"input": [[0, 0]]}],
}


def test_prompt_hides_answers_for_test_inputs() -> None:
    prompt = task_prompt(TASK)
    assert "Demonstration 1" in prompt
    assert "Test input 1" in prompt
    assert prompt.count("Output (") == 2


def test_extract_last_transform_block() -> None:
    text = """
```python
def transform(grid):
    return grid
```
```python
def transform(grid):
    return [row[::-1] for row in grid]
```
"""
    program = extract_program(text)
    assert program is not None
    assert "row[::-1]" in program


def test_demo_verified_program_is_executed_safely() -> None:
    program = """\
def transform(grid):
    return [row[::-1] for row in grid]
"""
    evaluation = evaluate_program(program, TASK, timeout_seconds=3)
    assert evaluation["verified"] is True
    assert evaluation["train_matches"] == [True, True]
    assert evaluation["test"] == [[[0, 0]]]


def test_wrong_program_never_reaches_test_inputs() -> None:
    program = """\
def transform(grid):
    return grid
"""
    evaluation = evaluate_program(program, TASK, timeout_seconds=3)
    assert evaluation["verified"] is False
    assert evaluation["test"] == []


def test_aggregation_requires_independent_support() -> None:
    program = """\
def transform(grid):
    return [row[::-1] for row in grid]
"""
    evaluations = []
    for index in range(2):
        row = evaluate_program(program, TASK, timeout_seconds=3)
        row["program"] = program
        row["sample_index"] = index
        evaluations.append(row)
    outputs = aggregate_verified(evaluations, 1, min_support=2)
    assert outputs[0]["status"] == "verified_vote"
    assert outputs[0]["grid"] == [[0, 0]]


def test_candidate_receipt_is_label_free_and_rejects_unsupported_vote() -> None:
    program = """\
def transform(grid):
    return [row[::-1] for row in grid]
"""
    receipt = candidate_receipt(
        "task",
        TASK,
        [program, None],
        timeout_seconds=3,
        min_support=2,
    )
    assert receipt["verified_programs"] == 1
    assert receipt["outputs"][0]["status"] == "abstain"
    assert TASK["test"][0] == {"input": [[0, 0]]}
