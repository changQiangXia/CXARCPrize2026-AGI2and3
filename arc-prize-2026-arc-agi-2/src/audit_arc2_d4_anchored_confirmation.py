"""Audit the anchored rank-2 adapter over a cached control/treatment panel."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(
    0,
    str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"),
)

from arc2_anchored_diversity_selector import overlay_anchored_novelty  # noqa: E402
from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _adapter_id(sample_id: str) -> str:
    prefix, suffix = sample_id.split(".out", 1)
    return f"{prefix}.p3.out{suffix}"


def _telemetry(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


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


def _valid_submission(submission: dict) -> bool:
    for outputs in submission.values():
        for output in outputs:
            for slot in ("attempt_1", "attempt_2"):
                grid = output.get(slot)
                if (
                    not isinstance(grid, list)
                    or not grid
                    or not isinstance(grid[0], list)
                    or not 1 <= len(grid) <= 30
                    or not 1 <= len(grid[0]) <= 30
                ):
                    return False
                width = len(grid[0])
                if any(
                    len(row) != width
                    or any(
                        not isinstance(value, int) or not 0 <= value <= 9
                        for value in row
                    )
                    for row in grid
                ):
                    return False
    return True


def audit(
    *,
    panel_root: Path,
    control_outputs: Path,
    treatment_outputs: Path,
    control_telemetry: Path,
    treatment_telemetry: Path,
) -> dict:
    solutions = _load(panel_root / "solutions.json")
    tasks = sorted(solutions)
    data = ArcDataset.from_file(
        panel_root / "challenges.json"
    ).load_replies(panel_root / "solutions.json")
    multi = data.split_multi_replies()
    keys = set(multi.keys)

    control_decoder = ArcDecoder(multi, 2)
    control_decoder.load_decoded_results(str(control_outputs))
    control_samples = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in keys
    }
    control_decoder.decoded_results = control_samples
    control_selection = control_decoder.run_selection_algo()
    control = data.get_submission(control_selection)

    treatment_decoder = ArcDecoder(multi, 2)
    treatment_decoder.load_decoded_results(str(treatment_outputs))
    adapter_samples = {
        key: {
            _adapter_id(sample_id): sample
            for sample_id, sample in samples.items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        for key, samples in treatment_decoder.decoded_results.items()
        if key in keys
    }
    combined = {
        key: {**control_samples.get(key, {}), **adapter_samples.get(key, {})}
        for key in keys
    }
    treated, diagnostics = overlay_anchored_novelty(
        combined,
        control,
        max_novel_rank=2,
        skip_full_support=True,
    )

    control_score, control_solved = _score(control, solutions)
    treated_score, treated_solved = _score(treated, solutions)
    control_rows = _telemetry(control_telemetry)
    treatment_rows = _telemetry(treatment_telemetry)
    control_tasks = sorted(
        {row["task"] for row in control_rows if row.get("task") in set(tasks)}
    )
    treatment_tasks = sorted(
        {row["task"] for row in treatment_rows if row.get("task") in set(tasks)}
    )
    control_timeouts = sorted(
        {
            row["task"]
            for row in control_rows
            if row.get("task") in set(tasks) and row.get("timed_out")
        }
    )
    treatment_timeouts = sorted(
        {
            row["task"]
            for row in treatment_rows
            if row.get("task") in set(tasks) and row.get("timed_out")
        }
    )
    changed = {
        key: info
        for key, info in diagnostics.items()
        if info.get("selected")
    }
    checks = {
        "control_all_tasks": control_tasks == tasks,
        "treatment_all_tasks": treatment_tasks == tasks,
        "no_control_timeouts": not control_timeouts,
        "no_treatment_timeouts": not treatment_timeouts,
        "zero_losses": not (control_solved - treated_solved),
        "net_new_output": bool(treated_solved - control_solved),
        "valid_schema": _valid_submission(treated),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(treated[task][index]["attempt_1"]),
            )
            for task in tasks
            for index in range(len(solutions[task]))
        ),
        "all_changes_rank_two": all(
            info.get("novel_adapter_rank") == 2
            for info in changed.values()
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_D4_ANCHORED_RANK2_CONFIRMATION",
        "competition": "arc-prize-2026-arc-agi-2",
        "panel": str(panel_root),
        "tasks": tasks,
        "outputs": len(keys),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
            "telemetry_tasks": control_tasks,
            "timeouts": control_timeouts,
        },
        "treated": {
            "score": treated_score,
            "delta_points": treated_score - control_score,
            "gained": sorted(treated_solved - control_solved),
            "lost": sorted(control_solved - treated_solved),
            "changed_outputs": changed,
            "telemetry_tasks": treatment_tasks,
            "timeouts": treatment_timeouts,
        },
        "checks": checks,
        "decision": (
            "advance_anchored_d4"
            if all(checks.values())
            else "reject_or_hold_anchored_d4"
        ),
        "claim_boundary": (
            "Post-prediction audit of an already frozen control/treatment "
            "panel. No labels are read by the solver."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--control-outputs", type=Path, required=True)
    parser.add_argument("--treatment-outputs", type=Path, required=True)
    parser.add_argument("--control-telemetry", type=Path, required=True)
    parser.add_argument("--treatment-telemetry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(
        panel_root=args.panel_root.resolve(),
        control_outputs=args.control_outputs.resolve(),
        treatment_outputs=args.treatment_outputs.resolve(),
        control_telemetry=args.control_telemetry.resolve(),
        treatment_telemetry=args.treatment_telemetry.resolve(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
