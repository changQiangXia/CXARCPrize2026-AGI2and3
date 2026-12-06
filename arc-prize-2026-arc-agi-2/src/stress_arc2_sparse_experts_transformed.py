"""Stress sparse experts under D4 transforms and color permutations."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from src.arc2_code_pack_expert import expert_guess as code_pack_guess
from src.arc2_connector_assembly_expert import expert_guess as connector_guess


def _transform_grid(
    grid: list[list[int]],
    *,
    rotation: int,
    transpose: bool,
    color_map: list[int],
) -> list[list[int]]:
    value = np.asarray(grid, dtype=int)
    if transpose:
        value = value.T
    value = np.rot90(value, rotation)
    return np.asarray(color_map, dtype=int)[value].tolist()


def _transform_task(
    task: dict,
    solution: list[list[int]],
    *,
    rotation: int,
    transpose: bool,
    color_map: list[int],
) -> tuple[dict, list[list[int]]]:
    transformed = {
        "train": [
            {
                "input": _transform_grid(
                    pair["input"],
                    rotation=rotation,
                    transpose=transpose,
                    color_map=color_map,
                ),
                "output": _transform_grid(
                    pair["output"],
                    rotation=rotation,
                    transpose=transpose,
                    color_map=color_map,
                ),
            }
            for pair in task["train"]
        ],
        "test": [
            {
                "input": _transform_grid(
                    item["input"],
                    rotation=rotation,
                    transpose=transpose,
                    color_map=color_map,
                )
            }
            for item in task["test"]
        ],
    }
    return transformed, _transform_grid(
        solution,
        rotation=rotation,
        transpose=transpose,
        color_map=color_map,
    )


def run(challenges_path: Path, solutions_path: Path, variants: int) -> dict:
    challenges = json.loads(challenges_path.read_text(encoding="utf-8"))
    solutions = json.loads(solutions_path.read_text(encoding="utf-8"))
    report = {
        "connector": {"cases": [], "exact": 0, "failures": 0},
        "code_pack": {"cases": [], "exact": 0, "failures": 0},
    }
    for seed in range(variants):
        rng = np.random.RandomState(seed + 20261102)
        rotation = seed % 4
        transpose = bool((seed // 4) % 2)
        color_map = rng.permutation(10).tolist()
        if color_map == list(range(10)):
            color_map = color_map[::-1]

        connector_task = challenges["cbebaa4b"]
        for index in range(len(connector_task["test"])):
            transformed, expected = _transform_task(
                connector_task,
                solutions["cbebaa4b"][index],
                rotation=rotation,
                transpose=transpose,
                color_map=color_map,
            )
            prediction, diagnostics = connector_guess(
                transformed["train"],
                transformed["test"][index]["input"],
            )
            exact = prediction == expected
            report["connector"]["exact"] += int(exact)
            report["connector"]["failures"] += int(not exact)
            report["connector"]["cases"].append(
                {
                    "seed": seed,
                    "output": index,
                    "rotation": rotation,
                    "transpose": transpose,
                    "color_map": color_map,
                    "exact": exact,
                    "diagnostics": diagnostics,
                }
            )

        code_task = challenges["f560132c"]
        transformed, expected = _transform_task(
            code_task,
            solutions["f560132c"][1],
            rotation=rotation,
            transpose=transpose,
            color_map=color_map,
        )
        prediction, diagnostics = code_pack_guess(
            transformed["train"],
            transformed["test"][1]["input"],
        )
        exact = prediction == expected
        report["code_pack"]["exact"] += int(exact)
        report["code_pack"]["failures"] += int(not exact)
        report["code_pack"]["cases"].append(
            {
                "seed": seed,
                "rotation": rotation,
                "transpose": transpose,
                "color_map": color_map,
                "exact": exact,
                "diagnostics": diagnostics,
            }
        )
    report["variants"] = variants
    report["challenge_sha256"] = hashlib.sha256(
        challenges_path.read_bytes()
    ).hexdigest()
    report["solution_sha256"] = hashlib.sha256(
        solutions_path.read_bytes()
    ).hexdigest()
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenges", type=Path, required=True)
    parser.add_argument("--solutions", type=Path, required=True)
    parser.add_argument("--variants", type=int, default=16)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.challenges, args.solutions, args.variants)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                name: {
                    "exact": values["exact"],
                    "failures": values["failures"],
                }
                for name, values in report.items()
                if isinstance(values, dict)
            },
            indent=2,
            sort_keys=True,
        )
    )
    if any(values["failures"] for values in report.values() if isinstance(values, dict)):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
