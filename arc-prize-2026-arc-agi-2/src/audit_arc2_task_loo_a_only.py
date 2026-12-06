"""Audit a one-pass task-LOO run against a frozen A+B control pool."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

from arc_decoder import ArcDecoder, hashable  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402


CONTROL = WORK / "full_eval_passA"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _score(
    submission: dict,
    solutions: dict,
) -> tuple[float, set[str]]:
    solved = set()
    for task_id, truth_outputs in solutions.items():
        for index, truth in enumerate(truth_outputs):
            if any(
                np.array_equal(
                    np.asarray(
                        submission[task_id][index][attempt],
                        dtype=int,
                    ),
                    np.asarray(truth, dtype=int),
                )
                for attempt in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task_id}_{index}")
    units = sum(
        sum(
            f"{task_id}_{index}" in solved
            for index in range(len(truth_outputs))
        )
        / len(truth_outputs)
        for task_id, truth_outputs in solutions.items()
    )
    return 100.0 * units / len(solutions), solved


def _decoder(data, output_dir: Path, *, a_only: bool):
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(output_dir))
    keys = set(data.split_multi_replies().keys)
    decoder.decoded_results = {
        key: {
            sample_id: sample
            for sample_id, sample in samples.items()
            if not a_only
            or ".p2" not in sample_id.split(".out", 1)[0]
        }
        for key, samples in decoder.decoded_results.items()
        if key in keys
    }
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if samples
    }
    return decoder


def audit(
    panel_root: Path,
    run_root: Path,
    *,
    require_net_new: bool = True,
) -> dict:
    challenges = json.loads(
        (panel_root / "challenges.json").read_text(encoding="utf-8")
    )
    solutions = json.loads(
        (panel_root / "solutions.json").read_text(encoding="utf-8")
    )
    data = ArcDataset.from_file(
        panel_root / "challenges.json"
    ).load_replies(panel_root / "solutions.json")
    data = data.change_keys(
        list(challenges),
        keep_flags=True,
    )
    control_decoder = _decoder(data, CONTROL, a_only=False)
    treatment_decoder = _decoder(
        data,
        run_root / "treatment_outputs",
        a_only=True,
    )
    control_selection = control_decoder.run_selection_algo()
    treatment_selection = treatment_decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    treatment = data.get_submission(treatment_selection)
    control_score, control_solved = _score(control, solutions)
    treatment_score, treatment_solved = _score(treatment, solutions)
    oracle = {}
    diagnostics = {}
    for task_id, outputs in solutions.items():
        for index, target in enumerate(outputs):
            key = f"{task_id}_{index}"
            control_exact = any(
                np.array_equal(
                    np.asarray(sample["solution"], dtype=int),
                    np.asarray(target, dtype=int),
                )
                for sample in control_decoder.decoded_results.get(
                    key,
                    {},
                ).values()
            )
            treatment_exact = any(
                np.array_equal(
                    np.asarray(sample["solution"], dtype=int),
                    np.asarray(target, dtype=int),
                )
                for sample in treatment_decoder.decoded_results.get(
                    key,
                    {},
                ).values()
            )
            oracle[key] = {
                "control": control_exact,
                "treatment": treatment_exact,
                "newly_covered": treatment_exact and not control_exact,
                "lost": control_exact and not treatment_exact,
            }
            diagnostics[key] = {
                "attempt_1": treatment[task_id][index]["attempt_1"],
                "attempt_2": treatment[task_id][index]["attempt_2"],
                "key": key,
            }
    rows = [
        json.loads(line)
        for line in (
            run_root / "treatment_telemetry.jsonl"
        ).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    a_rows = [row for row in rows if row.get("pass_name") == "A"]
    checks = {
        "all_tasks_terminal": {
            row["task"] for row in a_rows
        }
        == set(challenges),
        "no_a_timeouts": not any(
            row.get("timed_out") for row in a_rows
        ),
        "zero_selected_losses": not (
            control_solved - treatment_solved
        ),
    }
    if require_net_new:
        checks["net_new_selected_output"] = bool(
            treatment_solved - control_solved
        )
    return {
        "schema_version": 1,
        "panel": str(panel_root / "panel_manifest.json"),
        "panel_manifest_sha256": _sha(
            panel_root / "panel_manifest.json"
        ),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "treatment_a_only": {
            "score": treatment_score,
            "solved": sorted(treatment_solved),
            "gained": sorted(
                treatment_solved - control_solved
            ),
            "lost": sorted(
                control_solved - treatment_solved
            ),
        },
        "delta_points": treatment_score - control_score,
        "a_runs": [
            {
                key: row.get(key)
                for key in (
                    "task",
                    "train_steps",
                    "train_loss",
                    "elapsed",
                    "timed_out",
                )
            }
            for row in a_rows
        ],
        "oracle": oracle,
        "diagnostics": diagnostics,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Labels were opened only after the one-pass A candidates were "
            "frozen. This audit does not include suffix-B candidates."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preservation-only", action="store_true")
    args = parser.parse_args()
    report = audit(
        args.panel_root.resolve(),
        args.run_root.resolve(),
        require_net_new=not args.preservation_only,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
