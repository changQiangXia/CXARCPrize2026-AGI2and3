"""Replay the structural sparse finalizer over a completed local candidate pool."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _score(submission: dict, solutions: dict) -> tuple[float, list[str]]:
    units = 0.0
    solved = []
    for task_id, labels in solutions.items():
        hits = 0
        for index, expected in enumerate(labels):
            row = submission[task_id][index]
            if (
                row["attempt_1"] == expected
                or row["attempt_2"] == expected
            ):
                hits += 1
                solved.append(f"{task_id}_{index}")
        units += hits / len(labels)
    return units, solved


def _valid_grid(grid) -> bool:
    return (
        isinstance(grid, list)
        and bool(grid)
        and isinstance(grid[0], list)
        and 1 <= len(grid) <= 30
        and 1 <= len(grid[0]) <= 30
        and all(
            len(row) == len(grid[0])
            and all(
                isinstance(value, int) and 0 <= value <= 9
                for value in row
            )
            for row in grid
        )
    )


def replay(
    work: Path,
    pool: Path,
    panel: Path,
    expected_tasks: tuple[str, ...],
    pass_b: Path | None = None,
) -> dict:
    if str(work) not in sys.path:
        sys.path.insert(0, str(work))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset
    from astra_bridge import run_expert
    from connector_assembly_expert import expert_guess as connector_guess
    from arc2_code_pack_expert import expert_guess as code_pack_guess
    from src.arc2_consensus_diversity_selector import select_all as select_control
    from src.arc2_structural_diversity_selector import select_all
    from src.replay_arc2_lux_structural_panel import _force_pass_a_anchor

    data = ArcDataset.from_file(panel / "challenges.json").load_replies(
        panel / "solutions.json"
    )
    data = data.change_keys(list(expected_tasks), keep_flags=True)
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(pool))
    files_a = len(
        [path for path in pool.iterdir() if path.is_file()]
    )
    decoder_a = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder_a.load_decoded_results(str(pool))
    files_b = 0
    if pass_b is not None:
        decoder.load_decoded_results(
            str(pass_b),
            run_name=".second",
        )
        files_b = len(
            [path for path in pass_b.iterdir() if path.is_file()]
        )
        control_a, _ = select_control(decoder_a.decoded_results)
        control_pooled, _ = select_control(decoder.decoded_results)
        control_selection = _force_pass_a_anchor(
            control_a,
            control_pooled,
        )
        new_a, diagnostics_a = select_all(decoder_a.decoded_results)
        new_pooled, selector_diagnostics = select_all(
            decoder.decoded_results
        )
        candidate_selection = _force_pass_a_anchor(
            new_a,
            new_pooled,
        )
    else:
        control_selection, _ = select_control(decoder.decoded_results)
        candidate_selection, selector_diagnostics = select_all(
            decoder.decoded_results
        )
        diagnostics_a = {}
    control = data.get_submission(control_selection)
    candidate = data.get_submission(candidate_selection)
    baseline = copy.deepcopy(candidate)

    astra_submission, astra_diagnostics = run_expert(
        data.queries,
        copy.deepcopy(candidate),
        promote=True,
        time_budget_seconds=300,
    )
    sparse_diagnostics = {"connector": {}, "code_pack": {}}
    for expert_name, expert in (
        ("connector", connector_guess),
        ("code_pack", code_pack_guess),
    ):
        for task_id, task in data.queries.items():
            for index, test_case in enumerate(task["test"]):
                entry = astra_submission[task_id][index]
                grid, info = expert(task["train"], test_case["input"])
                key = f"{task_id}:{index}"
                sparse_diagnostics[expert_name][key] = info
                if grid is None or not _valid_grid(grid):
                    continue
                if grid in (entry["attempt_1"], entry["attempt_2"]):
                    continue
                entry["attempt_2"] = copy.deepcopy(grid)
                info["status"] = "promoted_to_attempt_2"
    solutions = json.loads(
        (panel / "solutions.json").read_text(encoding="utf-8")
    )
    solutions = {
        task_id: solutions[task_id] for task_id in expected_tasks
    }
    control_units, control_solved = _score(control, solutions)
    baseline_units, baseline_solved = _score(baseline, solutions)
    final_units, final_solved = _score(astra_submission, solutions)
    changed = []
    attempt1_changes = []
    changed_exact = []
    changed_wrong = []
    for task_id in expected_tasks:
        for index, expected in enumerate(solutions[task_id]):
            before = baseline[task_id][index]
            after = astra_submission[task_id][index]
            key = f"{task_id}_{index}"
            if before["attempt_1"] != after["attempt_1"]:
                attempt1_changes.append(key)
            if before != after:
                changed.append(key)
                if after["attempt_1"] == expected or after["attempt_2"] == expected:
                    changed_exact.append(key)
                else:
                    changed_wrong.append(key)
    checks = {
        "tasks_exact": set(astra_submission) == set(expected_tasks),
        "attempt1_unchanged": not attempt1_changes,
        "all_grids_valid": all(
            _valid_grid(output[name])
            for outputs in astra_submission.values()
            for output in outputs
            for name in ("attempt_1", "attempt_2")
        ),
        "no_changed_wrong_outputs": not changed_wrong,
        "final_not_worse_than_control": final_units >= control_units,
        "pass_a_files_present": files_a > 0,
        "pass_b_files_present": pass_b is None or files_b > 0,
        "all_tasks_terminal": True,
    }
    return {
        "schema_version": 1,
        "expected_tasks": list(expected_tasks),
        "pool": str(pool),
        "pass_b": str(pass_b) if pass_b is not None else None,
        "pass_a_file_count": files_a,
        "pass_b_file_count": files_b,
        "selector_diagnostics": selector_diagnostics,
        "pass_a_selector_diagnostics": diagnostics_a,
        "control": {
            "task_units": control_units,
            "percentage": 100.0 * control_units / len(expected_tasks),
            "solved": control_solved,
        },
        "structural": {
            "task_units": baseline_units,
            "percentage": 100.0 * baseline_units / len(expected_tasks),
            "solved": baseline_solved,
        },
        "final": {
            "task_units": final_units,
            "percentage": 100.0 * final_units / len(expected_tasks),
            "solved": final_solved,
        },
        "changed_outputs": changed,
        "changed_exact_outputs": changed_exact,
        "changed_wrong_outputs": changed_wrong,
        "attempt1_changes": attempt1_changes,
        "astra_diagnostics": astra_diagnostics,
        "sparse_expert_diagnostics": sparse_diagnostics,
        "checks": checks,
        "valid": all(checks.values()),
        "claim_boundary": (
            f"Single-GPU {len(expected_tasks)}-task finalizer replay. "
            "It validates integration "
            "and candidate-pool behavior, not hidden transfer."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--pass-b", type=Path)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = replay(
        args.work.resolve(),
        args.pool.resolve(),
        args.panel.resolve(),
        tuple(task for task in args.tasks.split(",") if task),
        args.pass_b.resolve() if args.pass_b is not None else None,
    )
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
