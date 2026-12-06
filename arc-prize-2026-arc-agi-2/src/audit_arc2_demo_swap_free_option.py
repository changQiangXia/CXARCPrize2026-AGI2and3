"""Audit duplicate-only demo-swap free options on the public 172 outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def _grid_key(grid: list) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(int(value) for value in row) for row in grid)


def _same(left: list, right: list) -> bool:
    return _grid_key(left) == _grid_key(right)


def _dc_value(candidate: dict, arm: str) -> float:
    values = candidate.get(f"dc_{arm}")
    if values is None:
        return float("nan")
    array = np.asarray(values, dtype=float)
    return float(np.nanmean(array)) if np.isfinite(array).any() else float("nan")


def _challenger(entry: dict, arm: str) -> list | None:
    candidates = entry.get("candidates", [])
    if len(candidates) < 2 or not _same(candidates[0]["grid"], candidates[1]["grid"]):
        return None
    first = candidates[0]["grid"]
    ranked = sorted(
        range(1, min(6, len(candidates))),
        key=lambda index: (
            not np.isfinite(_dc_value(candidates[index], arm)),
            _dc_value(candidates[index], arm)
            if np.isfinite(_dc_value(candidates[index], arm))
            else 0.0,
            index,
        ),
    )
    for index in ranked:
        grid = candidates[index]["grid"]
        if not _same(first, grid):
            return grid
    return None


def _agreed_challenger(entry: dict) -> list | None:
    candidates = entry.get("candidates", [])
    if len(candidates) < 3 or not _same(candidates[0]["grid"], candidates[1]["grid"]):
        return None
    ttt = _challenger(entry, "ttt")
    base = _challenger(entry, "base")
    if ttt is None or base is None:
        return None
    return ttt if _same(ttt, base) else None


def _evaluate(
    outputs: dict[str, dict],
    solutions: dict[str, list],
    chooser,
) -> dict:
    per_task = {task: 0 for task in solutions}
    rows = {}
    for key, entry in outputs.items():
        task, index_text = key.rsplit("_", 1)
        index = int(index_text)
        truth = np.asarray(solutions[task][index], dtype=int)
        candidates = entry.get("candidates", [])
        if not candidates:
            rows[key] = {"exact": False, "changed": False}
            continue
        first = np.asarray(candidates[0]["grid"], dtype=int)
        second = np.asarray(
            candidates[1]["grid"] if len(candidates) > 1 else candidates[0]["grid"],
            dtype=int,
        )
        challenger = chooser(entry)
        changed = False
        if challenger is not None and _same(challenger, candidates[0]["grid"]) is False:
            second = np.asarray(challenger, dtype=int)
            changed = True
        exact = np.array_equal(first, truth) or np.array_equal(second, truth)
        rows[key] = {"exact": bool(exact), "changed": bool(changed)}
        if exact:
            per_task[task] += 1
    score = sum(
        per_task[task] / len(solutions[task])
        for task in solutions
    )
    changed = [key for key, row in rows.items() if row["changed"]]
    gains = [
        key for key, row in rows.items()
        if row["exact"] and row["changed"]
    ]
    return {
        "tasks": len(solutions),
        "outputs": sum(len(values) for values in solutions.values()),
        "score": score,
        "changed": changed,
        "gains": gains,
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--instrumented-root",
        type=Path,
        default=Path("/root/arc2_artifacts/public_candice_instrumented/full/instr"),
    )
    parser.add_argument(
        "--solutions",
        type=Path,
        default=Path("input/arc-agi_evaluation_solutions.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("research/ARC2_DEMO_SWAP_FREE_OPTION_20261102.json"),
    )
    args = parser.parse_args()
    outputs = {}
    for path in sorted(args.instrumented_root.glob("*.json")):
        payload = json.loads(path.read_text())
        outputs.update(payload["outputs"])
    solutions = json.loads(args.solutions.read_text())
    policies = {
        "dc_ttt": lambda entry: _challenger(entry, "ttt"),
        "dc_base": lambda entry: _challenger(entry, "base"),
        "dc_agreed": _agreed_challenger,
    }
    results = {name: _evaluate(outputs, solutions, chooser) for name, chooser in policies.items()}
    control = _evaluate(outputs, solutions, lambda entry: None)
    for result in results.values():
        result["control_score"] = control["score"]
        result["delta_points"] = result["score"] - control["score"]
    report = {
        "schema_version": 1,
        "instrumented_root": str(args.instrumented_root),
        "control": {
            "score": control["score"],
            "changed": control["changed"],
            "gains": control["gains"],
        },
        "policies": results,
        "claim_boundary": "Labels score a duplicate-only free option after prediction; no Kaggle action.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    for name, result in results.items():
        print(name, {
            "score": result["score"],
            "changed": len(result["changed"]),
            "gains": len(result["gains"]),
            "gains_keys": result["gains"],
        })


if __name__ == "__main__":
    main()
