"""Verified Python-program candidate generation for ARC2.

This module is model-agnostic: it builds a task prompt, extracts a generated
``transform`` function, executes it in an isolated subprocess, requires exact
reproduction of every visible demonstration, and aggregates only verified test
outputs.  Evaluation labels are never part of this module's API.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter
from typing import Any


SYSTEM_PROMPT = (
    "You solve ARC-AGI grid transformations by writing a general Python "
    "function. Infer one rule that maps every demonstration input to its "
    "output. Return code, not prose."
)

INSTRUCTIONS = """\
Write a Python function:

    def transform(grid: list[list[int]]) -> list[list[int]]:
        ...

Requirements:
- Use only the Python standard library and numpy when useful.
- Do not hard-code demonstration or test outputs.
- Reproduce every demonstration exactly.
- Return a rectangular 2D list of integers 0-9, with 1..30 rows and columns.
- Put the complete final program in one ```python code block.
"""

CODE_BLOCK = re.compile(
    r"```(?:python|py)?\s*\n(.*?)```",
    flags=re.DOTALL | re.IGNORECASE,
)

RUNNER = r'''
import contextlib
import copy
import io
import json
import sys
import traceback

marker = "@@ARC2_CODE_RESULT@@"
job = json.loads(sys.stdin.read())


def clean(value):
    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError("output must be a non-empty rectangular list")
    grid = []
    for row in value:
        if hasattr(row, "tolist"):
            row = row.tolist()
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError("each output row must be a non-empty list")
        cleaned = []
        for cell in row:
            integer = int(cell)
            if integer != cell or not 0 <= integer <= 9:
                raise ValueError("cells must be integers 0..9")
            cleaned.append(integer)
        grid.append(cleaned)
    width = len(grid[0])
    if any(len(row) != width for row in grid):
        raise ValueError("output must be rectangular")
    if not (1 <= len(grid) <= 30 and 1 <= width <= 30):
        raise ValueError("output dimensions must be in 1..30")
    return grid


results = []
namespace = {"__name__": "__arc2_generated_program__"}
try:
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        exec(compile(job["program"], "<generated-transform>", "exec"), namespace)
    function = namespace.get("transform")
    if not callable(function):
        raise NameError("program does not define transform(grid)")
except Exception:
    message = traceback.format_exc(limit=3)[-700:]
    results = [{"error": message} for _ in job["inputs"]]
else:
    for input_grid in job["inputs"]:
        try:
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                output = function(copy.deepcopy(input_grid))
            results.append({"output": clean(output)})
        except Exception:
            results.append({"error": traceback.format_exc(limit=3)[-700:]})

sys.stdout.write(marker + json.dumps(results, separators=(",", ":")) + "\n")
'''


def grid_text(grid: list[list[int]]) -> str:
    return "\n".join("".join(str(int(value)) for value in row) for row in grid)


def task_prompt(
    task: dict[str, Any],
    *,
    grid_format: str = "digits",
) -> str:
    """Render visible demonstrations and test inputs without labels."""
    if grid_format not in {"digits", "json"}:
        raise ValueError("grid_format must be digits or json")

    def render(grid: list[list[int]]) -> str:
        if grid_format == "json":
            return json.dumps(grid, separators=(",", ":"))
        return grid_text(grid)

    parts = [INSTRUCTIONS]
    for index, pair in enumerate(task["train"], start=1):
        input_grid = pair["input"]
        output_grid = pair["output"]
        parts.extend(
            [
                f"\n## Demonstration {index}",
                (
                    f"Input ({len(input_grid)}x{len(input_grid[0])}):\n"
                    + render(input_grid)
                ),
                (
                    f"Output ({len(output_grid)}x{len(output_grid[0])}):\n"
                    + render(output_grid)
                ),
            ]
        )
    for index, test_case in enumerate(task["test"], start=1):
        grid = test_case["input"]
        parts.extend(
            [
                f"\n## Test input {index}",
                (
                    f"Input ({len(grid)}x{len(grid[0])}):\n"
                    + render(grid)
                ),
            ]
        )
    parts.append(
        "\nReturn one general program that works for every demonstration and "
        "all listed test inputs."
    )
    return "\n".join(parts)


def message_prompt(
    task: dict[str, Any],
    *,
    grid_format: str = "digits",
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": task_prompt(task, grid_format=grid_format),
        },
    ]


def extract_program(text: str | None) -> str | None:
    if not text:
        return None
    blocks = [
        block.strip()
        for block in CODE_BLOCK.findall(text)
        if "def transform" in block
    ]
    if blocks:
        return blocks[-1]
    marker = text.rfind("def transform")
    if marker < 0:
        return None
    return text[marker:].strip()


def run_program(
    program: str,
    inputs: list[list[list[int]]],
    *,
    timeout_seconds: float = 10.0,
) -> list[dict[str, Any]]:
    """Execute an untrusted candidate program and return per-input results."""
    if not inputs:
        return []
    command = [sys.executable, "-c", RUNNER]
    environment = dict(
        os.environ,
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        PYTHONHASHSEED="0",
    )
    payload = json.dumps(
        {"program": program, "inputs": inputs},
        separators=(",", ":"),
    )
    try:
        completed = subprocess.run(
            command,
            input=payload,
            capture_output=True,
            text=True,
            timeout=max(0.1, timeout_seconds),
            env=environment,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return [
            {"error": f"program exceeded {timeout_seconds:.1f}s"}
            for _ in inputs
        ]
    marker = "@@ARC2_CODE_RESULT@@"
    for line in reversed(completed.stdout.splitlines()):
        if not line.startswith(marker):
            continue
        try:
            results = json.loads(line[len(marker):])
        except json.JSONDecodeError:
            break
        if isinstance(results, list) and len(results) == len(inputs):
            return results
        break
    detail = (completed.stderr or completed.stdout).strip()[-700:]
    return [
        {"error": detail or f"runner exited {completed.returncode}"}
        for _ in inputs
    ]


def evaluate_program(
    program: str,
    task: dict[str, Any],
    *,
    timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    """Run the program on demonstrations first and test inputs only if exact."""
    train_inputs = [pair["input"] for pair in task["train"]]
    train_results = run_program(
        program,
        train_inputs,
        timeout_seconds=timeout_seconds,
    )
    matches = [
        "output" in result
        and result["output"] == pair["output"]
        for result, pair in zip(train_results, task["train"])
    ]
    verified = bool(matches) and all(matches)
    row: dict[str, Any] = {
        "verified": verified,
        "train_matches": matches,
        "train_correct": sum(matches),
        "train_total": len(matches),
        "test": [],
        "errors": [
            result["error"]
            for result in train_results
            if "error" in result
        ],
    }
    if not verified:
        return row
    test_inputs = [case["input"] for case in task["test"]]
    test_results = run_program(
        program,
        test_inputs,
        timeout_seconds=timeout_seconds,
    )
    row["test"] = [
        result.get("output")
        for result in test_results
    ]
    row["errors"].extend(
        result["error"]
        for result in test_results
        if "error" in result
    )
    return row


def aggregate_verified(
    evaluations: list[dict[str, Any]],
    output_count: int,
    *,
    min_support: int = 2,
) -> list[dict[str, Any]]:
    """Aggregate only demo-verified test outputs with a conservative vote."""
    aggregated = []
    verified = [row for row in evaluations if row.get("verified")]
    for output_index in range(output_count):
        groups: dict[str, dict[str, Any]] = {}
        for evaluation in verified:
            test = evaluation.get("test", [])
            if output_index >= len(test):
                continue
            grid = test[output_index]
            if grid is None:
                continue
            key = json.dumps(grid, separators=(",", ":"))
            group = groups.setdefault(
                key,
                {
                    "grid": grid,
                    "support": 0,
                    "programs": [],
                },
            )
            group["support"] += 1
            group["programs"].append(evaluation.get("program"))
        ranked = sorted(
            groups.values(),
            key=lambda group: (
                -group["support"],
                len(json.dumps(group["grid"], separators=(",", ":"))),
                json.dumps(group["grid"], separators=(",", ":")),
            ),
        )
        if not ranked or ranked[0]["support"] < min_support:
            aggregated.append(
                {
                    "output_index": output_index,
                    "status": "abstain",
                    "support": ranked[0]["support"] if ranked else 0,
                    "distinct": len(ranked),
                }
            )
            continue
        top_support = ranked[0]["support"]
        tied = [
            group for group in ranked
            if group["support"] == top_support
        ]
        if len(tied) != 1:
            aggregated.append(
                {
                    "output_index": output_index,
                    "status": "tie",
                    "support": top_support,
                    "distinct": len(ranked),
                }
            )
            continue
        aggregated.append(
            {
                "output_index": output_index,
                "status": "verified_vote",
                "grid": ranked[0]["grid"],
                "support": top_support,
                "distinct": len(ranked),
                "verified_programs": len(verified),
            }
        )
    return aggregated


def candidate_receipt(
    task_id: str,
    task: dict[str, Any],
    programs: list[str | None],
    *,
    timeout_seconds: float = 10.0,
    min_support: int = 2,
) -> dict[str, Any]:
    evaluations = []
    for sample_index, program in enumerate(programs):
        if program is None:
            evaluations.append(
                {
                    "sample_index": sample_index,
                    "program": None,
                    "verified": False,
                    "train_matches": [],
                    "train_correct": 0,
                    "train_total": len(task["train"]),
                    "test": [],
                    "errors": ["no transform program found"],
                }
            )
            continue
        evaluation = evaluate_program(
            program,
            task,
            timeout_seconds=timeout_seconds,
        )
        evaluation["sample_index"] = sample_index
        evaluation["program"] = program
        evaluations.append(evaluation)
    outputs = aggregate_verified(
        evaluations,
        len(task["test"]),
        min_support=min_support,
    )
    return {
        "task_id": task_id,
        "programs": len(programs),
        "programs_extracted": sum(program is not None for program in programs),
        "verified_programs": sum(
            bool(evaluation.get("verified"))
            for evaluation in evaluations
        ),
        "outputs": outputs,
        "evaluations": evaluations,
    }
