"""Score verified Leg C outputs with an attempt-2-only, fail-open merge."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved: set[str] = set()
    for task, outputs in solutions.items():
        for index, truth in enumerate(outputs):
            target = np.asarray(truth)
            row = submission[task][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
    score = sum(
        sum(key.startswith(f"{task}_") for key in solved) / len(outputs)
        for task, outputs in solutions.items()
    )
    return score, solved


def _valid_grid(grid: object) -> bool:
    if (
        not isinstance(grid, list)
        or not grid
        or not isinstance(grid[0], list)
        or not 1 <= len(grid) <= 30
        or not 1 <= len(grid[0]) <= 30
    ):
        return False
    width = len(grid[0])
    return all(
        len(row) == width
        and all(isinstance(value, int) and 0 <= value <= 9 for value in row)
        for row in grid
    )


def audit(
    *,
    panel_root: Path,
    control_outputs: Path,
    induction_results: Path,
) -> dict:
    challenges = _load(panel_root / "challenges.json")
    solutions = _load(panel_root / "solutions.json")
    data = ArcDataset.from_file(
        panel_root / "challenges.json"
    ).load_replies(panel_root / "solutions.json")
    multi = data.split_multi_replies()
    keys = set(multi.keys)
    decoder = ArcDecoder(multi, 2)
    decoder.load_decoded_results(str(control_outputs))
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in keys
    }
    control = data.get_submission(decoder.run_selection_algo())
    results = _load(induction_results)
    treated = json.loads(json.dumps(control))
    rows = {}
    for task, outputs in challenges.items():
        rec = results.get(task, {})
        rec_outputs = rec.get("outputs", []) if isinstance(rec, dict) else []
        for index, _test in enumerate(outputs.get("test", [])):
            key = f"{task}_{index}"
            row = treated[task][index]
            before = np.asarray(row["attempt_2"])
            candidate = None
            if (
                isinstance(rec, dict)
                and rec.get("verified")
                and index < len(rec_outputs)
                and isinstance(rec_outputs[index], dict)
            ):
                candidate = rec_outputs[index].get("attempt")
            valid = _valid_grid(candidate)
            changed = False
            if valid and not np.array_equal(before, np.asarray(candidate)):
                row["attempt_2"] = candidate
                changed = True
            rows[key] = {
                "verified": bool(isinstance(rec, dict) and rec.get("verified")),
                "candidate_present": valid,
                "attempt_2_changed": changed,
            }
    control_score, control_solved = _score(control, solutions)
    treated_score, treated_solved = _score(treated, solutions)
    checks = {
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(treated[task][index]["attempt_1"]),
            )
            for task, outputs in solutions.items()
            for index in range(len(outputs))
        ),
        "valid_merged_grids": all(
            _valid_grid(row["attempt_2"])
            for outputs in treated.values()
            for row in outputs
        ),
        "zero_losses": not (control_solved - treated_solved),
        "net_new_output": bool(treated_solved - control_solved),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_LEGC_ATTEMPT2_ONLY",
        "panel": str(panel_root),
        "verified_tasks": sum(
            bool(rec.get("verified"))
            for rec in results.values()
            if isinstance(rec, dict)
        ),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "treated": {
            "score": treated_score,
            "delta_points": treated_score - control_score,
            "gained": sorted(treated_solved - control_solved),
            "lost": sorted(control_solved - treated_solved),
        },
        "rows": rows,
        "checks": checks,
        "decision": (
            "advance_legc"
            if all(checks.values())
            else "reject_or_hold_legc"
        ),
        "claim_boundary": (
            "Post-prediction scoring of a verified-DSL experiment; labels "
            "never enter the solver or merge."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--control-outputs", type=Path, required=True)
    parser.add_argument("--induction-results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(
        panel_root=args.panel_root.resolve(),
        control_outputs=args.control_outputs.resolve(),
        induction_results=args.induction_results.resolve(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
