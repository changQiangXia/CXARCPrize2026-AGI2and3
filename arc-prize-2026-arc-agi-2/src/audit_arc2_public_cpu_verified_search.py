"""Evaluate a public CPU-only verified ARC search as a candidate generator.

The black-box solver is loaded from the downloaded public notebook at runtime.
It sees only task demonstrations and test inputs. Evaluation solutions are
opened after every task has completed and are used only to audit score.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import types
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "verified_search"
    / "rc-arc2-cpu-verified-search.ipynb"
)
EXPECTED_SHA256 = "9fb0dab7875aa2744e5c51c4052614354e1dad1db8c158956b2038278c285239"

_SOLVER = None


def _module_source(notebook: dict[str, Any], name: str) -> str:
    prefix = f"%%writefile /kaggle/working/{name}.py"
    for cell in notebook["cells"]:
        source = "".join(cell.get("source", []))
        if source.startswith(prefix):
            return "\n".join(source.splitlines()[1:])
    raise RuntimeError(f"missing notebook module: {name}")


def _install_modules() -> types.ModuleType:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    primitives = types.ModuleType("primitives2")
    primitives.__file__ = "<public-primitives2>"
    sys.modules["primitives2"] = primitives
    exec(
        compile(_module_source(notebook, "primitives2"), "<primitives2>", "exec"),
        primitives.__dict__,
    )
    solver = types.ModuleType("public_verified_solver")
    solver.__file__ = "<public-solver>"
    sys.modules["public_verified_solver"] = solver
    exec(
        compile(_module_source(notebook, "solver"), "<solver>", "exec"),
        solver.__dict__,
    )
    return solver


def _worker(payload: dict[str, Any]) -> dict[str, Any]:
    global _SOLVER
    if _SOLVER is None:
        _SOLVER = _install_modules()
    task = payload["task"]
    result = _SOLVER.solve_task(
        task,
        payload["task_id"],
        max_depth=payload["max_depth"],
        time_limit=payload["time_limit"],
        max_states=payload["max_states"],
        beam=payload["beam"],
    )

    per_output = []
    for index in range(len(task["test"])):
        all_predictions = []
        for fit in result.fits:
            if index >= len(fit.test_out):
                continue
            grid = fit.test_out[index]
            if grid is None:
                continue
            key = (tuple(grid.shape), grid.tobytes())
            if all(existing["key"] != key for existing in all_predictions):
                all_predictions.append(
                    {
                        "key": key,
                        "grid": grid.astype(int).tolist(),
                        "program": fit.program,
                        "cost": float(fit.cost),
                    }
                )
        ranked = _SOLVER.rank_predictions(result, len(task["test"]), 2)
        ranked_rows = [
            {
                "grid": grid.astype(int).tolist(),
                "program": program,
                "cost": float(cost),
            }
            for grid, program, cost in ranked[index]
        ]
        all_predictions.sort(key=lambda item: (item["cost"], len(item["program"])))
        per_output.append(
            {
                "ranked": ranked_rows,
                "unique_verified_grids": len(all_predictions),
                "agreed_grid": (
                    all_predictions[0]["grid"]
                    if len(all_predictions) == 1
                    else None
                ),
                "agreed_program": (
                    all_predictions[0]["program"]
                    if len(all_predictions) == 1
                    else None
                ),
            }
        )
    return {
        "task_id": payload["task_id"],
        "outputs": per_output,
        "fits": len(result.fits),
        "states": int(result.n_states),
        "elapsed_seconds": float(result.elapsed),
        "timed_out": bool(result.timed_out),
    }


def _score(submission: dict[str, Any], solutions: dict[str, Any]) -> tuple[float, dict[str, bool]]:
    output_solved = {}
    task_units = 0.0
    for task_id, answers in solutions.items():
        solved = 0
        for index, truth in enumerate(answers):
            row = submission[task_id][index]
            correct = any(
                np.array_equal(
                    np.asarray(row[name], dtype=int), np.asarray(truth, dtype=int)
                )
                for name in ("attempt_1", "attempt_2")
            )
            output_solved[f"{task_id}_{index}"] = bool(correct)
            solved += int(correct)
        task_units += solved / len(answers)
    return 100.0 * task_units / len(solutions), output_solved


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--time-limit", type=float, default=3.0)
    parser.add_argument("--max-states", type=int, default=20000)
    parser.add_argument("--beam", type=int, default=80)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC2_PUBLIC_CPU_VERIFIED_SEARCH_20261101.json",
    )
    args = parser.parse_args()

    actual_sha256 = hashlib.sha256(NOTEBOOK.read_bytes()).hexdigest()
    if actual_sha256 != EXPECTED_SHA256:
        raise RuntimeError(
            f"public solver notebook changed: {actual_sha256} != {EXPECTED_SHA256}"
        )

    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    baselines = {
        "local_astra": ROOT / "research" / "submission_local_astra.json",
        "seed0_astra": ROOT / "research" / "submission_seed0_astra.json",
        "seed1_astra": ROOT / "research" / "submission_seed1_astra.json",
    }

    started = time.time()
    records = []
    payloads = [
        {
            "task_id": task_id,
            "task": task,
            "max_depth": args.depth,
            "time_limit": args.time_limit,
            "max_states": args.max_states,
            "beam": args.beam,
        }
        for task_id, task in sorted(challenges.items())
    ]
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = {executor.submit(_worker, payload): payload["task_id"] for payload in payloads}
        for future in as_completed(futures):
            record = future.result()
            records.append(record)
            if len(records) % 10 == 0 or record["fits"]:
                print(
                    f"[{len(records)}/{len(payloads)}] {record['task_id']} "
                    f"fits={record['fits']} states={record['states']} "
                    f"timeout={record['timed_out']}",
                    flush=True,
                )
    records.sort(key=lambda row: row["task_id"])

    policy_reports = {}
    for name, path in baselines.items():
        baseline = json.loads(path.read_text())
        base_score, base_solved = _score(baseline, solutions)

        strict = json.loads(json.dumps(baseline))
        fill_duplicate = json.loads(json.dumps(baseline))
        top1 = json.loads(json.dumps(baseline))
        changed = {"strict": [], "fill_duplicate": [], "top1": []}
        for record in records:
            task_id = record["task_id"]
            for index, output in enumerate(record["outputs"]):
                row = strict[task_id][index]
                agreed = output["agreed_grid"]
                ranked = output["ranked"]
                if agreed is not None and agreed not in (row["attempt_1"], row["attempt_2"]):
                    strict[task_id][index]["attempt_2"] = agreed
                    changed["strict"].append(f"{task_id}_{index}")

                duplicate = row["attempt_1"] == row["attempt_2"]
                if duplicate and ranked:
                    grid = ranked[0]["grid"]
                    if grid not in (row["attempt_1"], row["attempt_2"]):
                        fill_duplicate[task_id][index]["attempt_2"] = grid
                        changed["fill_duplicate"].append(f"{task_id}_{index}")

                if agreed is None and ranked:
                    grid = ranked[0]["grid"]
                    if grid not in (row["attempt_1"], row["attempt_2"]):
                        top1[task_id][index]["attempt_2"] = grid
                        changed["top1"].append(f"{task_id}_{index}")

        policies = {
            "baseline": (baseline, base_score, base_solved, []),
            "strict_all_rules_agree": (strict, None, None, changed["strict"]),
            "fill_duplicate_with_top1": (
                fill_duplicate,
                None,
                None,
                changed["fill_duplicate"],
            ),
            "replace_second_with_top1": (top1, None, None, changed["top1"]),
        }
        policy_reports[name] = {}
        for policy, (submission, known_score, known_solved, changed_keys) in policies.items():
            score, solved = _score(submission, solutions)
            if known_score is None:
                gained = sorted(
                    key for key, value in solved.items() if value and not base_solved[key]
                )
                lost = sorted(
                    key for key, value in base_solved.items() if value and not solved[key]
                )
            else:
                gained, lost = [], []
            policy_reports[name][policy] = {
                "score": score,
                "delta": score - base_score,
                "gained": gained,
                "lost": lost,
                "changed": changed_keys,
                "attempt_1_unchanged": all(
                    submission[task_id][index]["attempt_1"]
                    == baseline[task_id][index]["attempt_1"]
                    for task_id in challenges
                    for index in range(len(challenges[task_id]["test"]))
                ),
            }

    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "public_solver": {
            "kernel": "ruicodex/rc-arc2-cpu-verified-search",
            "notebook_sha256": actual_sha256,
            "attribution": "Public MIT-0 CPU verified program search; loaded read-only.",
        },
        "settings": {
            "workers": args.workers,
            "depth": args.depth,
            "time_limit_seconds": args.time_limit,
            "max_states": args.max_states,
            "beam": args.beam,
        },
        "counts": {
            "tasks": len(records),
            "tasks_with_fits": sum(bool(row["fits"]) for row in records),
            "outputs_with_ranked_prediction": sum(
                bool(output["ranked"]) for row in records for output in row["outputs"]
            ),
            "outputs_with_agreed_prediction": sum(
                output["agreed_grid"] is not None
                for row in records
                for output in row["outputs"]
            ),
            "timed_out_tasks": sum(row["timed_out"] for row in records),
            "elapsed_wall_seconds": time.time() - started,
        },
        "policies": policy_reports,
        "task_records": records,
        "claim_boundary": (
            "Public-evaluation candidate-generation audit. Labels were opened only "
            "after all searches completed. No dev, push, or scoring action."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output), "counts": report["counts"]}, indent=2))


if __name__ == "__main__":
    main()
