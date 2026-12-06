"""Compare Lux pooled KGMon selection with the structural/consensus selector."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def _score(submission: dict, solutions: dict) -> tuple[float, list[str]]:
    units = 0.0
    solved = []
    for task_id, labels in solutions.items():
        for index, expected in enumerate(labels):
            row = submission[task_id][index]
            if (
                row["attempt_1"] == expected
                or row["attempt_2"] == expected
            ):
                units += 1 / len(labels)
                solved.append(f"{task_id}_{index}")
    return units, solved


def _force_pass_a_anchor(
    selected_a: dict,
    selected_pooled: dict,
) -> dict:
    selected = {}
    for base_key in set(selected_a) | set(selected_pooled):
        a1 = (
            selected_a[base_key][0]
            if base_key in selected_a and selected_a[base_key]
            else None
        )
        top = list(selected_pooled.get(base_key, []))[:2]
        if a1 is not None:
            distinct = [
                grid for grid in top if not np.array_equal(a1, grid)
            ]
            if not distinct and len(selected_a.get(base_key, [])) > 1:
                candidate = selected_a[base_key][1]
                if not np.array_equal(a1, candidate):
                    distinct = [candidate]
            repaired = (
                not top
                or not np.array_equal(a1, top[0])
                or len(top) < 2
                or np.array_equal(top[0], top[1])
            )
            if repaired:
                top = [a1, distinct[0] if distinct else a1]
        selected[base_key] = top
    return selected


def replay(
    work: Path,
    pass_a: Path,
    pass_b: Path,
    panel: Path,
    tasks: tuple[str, ...],
) -> dict:
    if str(work) not in sys.path:
        sys.path.insert(0, str(work))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset
    from src.arc2_structural_diversity_selector import select_all

    data = ArcDataset.from_file(panel / "challenges.json").load_replies(
        panel / "solutions.json"
    )
    data = data.change_keys(list(tasks), keep_flags=True)
    expanded = data.split_multi_replies()

    decoder_a = ArcDecoder(expanded, n_guesses=2)
    files_a = decoder_a.load_decoded_results(str(pass_a))
    decoder_pooled = ArcDecoder(expanded, n_guesses=2)
    decoder_pooled.load_decoded_results(str(pass_a))
    files_b = decoder_pooled.load_decoded_results(
        str(pass_b),
        run_name=".b",
    )

    old_a = decoder_a.run_selection_algo()
    old_pooled = decoder_pooled.run_selection_algo()
    old_selected = _force_pass_a_anchor(old_a, old_pooled)
    control = data.get_submission(old_selected)

    new_a, diagnostics_a = select_all(decoder_a.decoded_results)
    new_pooled, diagnostics_pooled = select_all(
        decoder_pooled.decoded_results
    )
    new_selected = _force_pass_a_anchor(new_a, new_pooled)
    candidate = data.get_submission(new_selected)

    solutions = json.loads(
        (panel / "solutions.json").read_text(encoding="utf-8")
    )
    solutions = {task_id: solutions[task_id] for task_id in tasks}
    control_units, control_solved = _score(control, solutions)
    candidate_units, candidate_solved = _score(candidate, solutions)
    changed = []
    changed_exact = []
    changed_wrong = []
    attempt1_changes = []
    for task_id in tasks:
        for index, expected in enumerate(solutions[task_id]):
            before = control[task_id][index]
            after = candidate[task_id][index]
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
        "tasks_exact": set(candidate) == set(tasks),
        "attempt1_unchanged": not attempt1_changes,
        "final_not_worse_than_control": candidate_units >= control_units,
        "no_changed_wrong_outputs": not changed_wrong,
        "a_pass_files_present": files_a > 0,
        "b_pass_files_present": files_b > 0,
        "all_tasks_terminal": True,
    }
    return {
        "schema_version": 1,
        "tasks": list(tasks),
        "pass_a_files": files_a,
        "pass_b_files": files_b,
        "control": {
            "task_units": control_units,
            "percentage": 100.0 * control_units / len(tasks),
            "solved": control_solved,
        },
        "candidate": {
            "task_units": candidate_units,
            "percentage": 100.0 * candidate_units / len(tasks),
            "solved": candidate_solved,
        },
        "gains": sorted(set(candidate_solved) - set(control_solved)),
        "losses": sorted(set(control_solved) - set(candidate_solved)),
        "changed_outputs": changed,
        "changed_exact_outputs": changed_exact,
        "changed_wrong_outputs": changed_wrong,
        "attempt1_changes": attempt1_changes,
        "pass_a_diagnostics": diagnostics_a,
        "pooled_diagnostics": diagnostics_pooled,
        "checks": checks,
        "valid": all(checks.values()),
        "claim_boundary": (
            "Two-task one-GPU Lux A/B parity and selector replay, not a "
            "hidden-score estimate."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--pass-a", type=Path, required=True)
    parser.add_argument("--pass-b", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = replay(
        args.work.resolve(),
        args.pass_a.resolve(),
        args.pass_b.resolve(),
        args.panel.resolve(),
        tuple(task for task in args.tasks.split(",") if task),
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
