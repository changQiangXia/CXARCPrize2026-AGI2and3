"""Audit the adapter-C tail on the fixed public-evaluation eligibility panel."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(
    ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
))

from arc2_anchored_diversity_selector import (  # noqa: E402
    overlay_anchored_novelty,
)


PANEL_ROOT = ROOT / "research" / "arc2_adapter_tail_public16"
RUN_ROOT = Path("/root/arc2_artifacts/runs/arc2_adapter_tail_public16")
OUTPUT = ROOT / "research" / "ARC2_ADAPTER_TAIL_PUBLIC16_20261101.json"
CONTROL_POOL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved = set()
    for task, outputs in solutions.items():
        for index, truth in enumerate(outputs):
            target = np.asarray(truth)
            row = submission[task][index]
            if any(
                np.asarray(row[slot]).shape == target.shape
                and np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
    total = sum(
        sum(key.startswith(f"{task}_") for key in solved) / len(outputs)
        for task, outputs in solutions.items()
    )
    return total, solved


def _adapter_sample_id(sample_id: str) -> str:
    prefix, suffix = sample_id.split(".out", 1)
    return f"{prefix}.p3.out{suffix}"


def audit() -> dict:
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset

    manifest = _load(PANEL_ROOT / "panel_manifest.json")
    tasks = manifest["tasks"]
    solutions = _load(PANEL_ROOT / "solutions.json")
    control = _load(ROOT / manifest["control_submission"])
    data = ArcDataset.from_file(
        PANEL_ROOT / "challenges.json"
    ).load_replies(PANEL_ROOT / "solutions.json")
    expected_keys = set(data.split_multi_replies().keys)

    control_decoder = ArcDecoder(data.split_multi_replies(), 2)
    control_decoder.load_decoded_results(str(CONTROL_POOL))
    control_decoder.decoded_results = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in expected_keys
    }

    treatment_decoder = ArcDecoder(data.split_multi_replies(), 2)
    treatment_decoder.load_decoded_results(
        str(RUN_ROOT / "treatment_outputs")
    )
    treatment_decoder.decoded_results = {
        key: samples
        for key, samples in treatment_decoder.decoded_results.items()
        if key in expected_keys
    }

    combined = {}
    adapter_counts = {}
    for key in sorted(expected_keys):
        base_samples = control_decoder.decoded_results.get(key, {})
        adapter_samples = {
            _adapter_sample_id(sample_id): sample
            for sample_id, sample in treatment_decoder.decoded_results.get(
                key, {}
            ).items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        combined[key] = {**base_samples, **adapter_samples}
        adapter_counts[key] = len(
            {
                tuple(map(tuple, np.asarray(sample["solution"])))
                for sample in adapter_samples.values()
            }
        )
    treated, diagnostics = overlay_anchored_novelty(
        combined,
        control,
        skip_full_support=True,
    )
    for key, diagnostics_row in diagnostics.items():
        diagnostics_row["adapter_candidate_count"] = adapter_counts.get(
            key, 0
        )

    control_score, control_solved = _score(control, solutions)
    treated_score, treated_solved = _score(treated, solutions)
    telemetry_path = RUN_ROOT / "treatment_telemetry.jsonl"
    telemetry = [
        json.loads(line)
        for line in telemetry_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ] if telemetry_path.is_file() else []
    completed_tasks = sorted({row["task"] for row in telemetry})
    timeouts = sorted(
        {row["task"] for row in telemetry if row.get("timed_out")}
    )
    treatment_files = [
        path
        for path in (RUN_ROOT / "treatment_outputs").glob("*")
        if path.is_file()
    ]
    dependencies_present = bool(treatment_files)
    gains = sorted(treated_solved - control_solved)
    losses = sorted(control_solved - treated_solved)
    previously_observed = set(
        manifest["promotion_gate"]["previously_observed_adapter_gains"]
    )
    independent_gains = [
        key for key in gains if key not in previously_observed
    ]
    checks = {
        "all_tasks_terminal": completed_tasks == sorted(tasks),
        "no_timeout": not timeouts,
        "attempt_1_unchanged": all(
            treated[task][index]["attempt_1"]
            == control[task][index]["attempt_1"]
            for task in tasks
            for index in range(len(solutions[task]))
        ),
        "net_new_exact": bool(gains),
        "independent_net_new_exact": bool(independent_gains),
        "no_known_loss": not losses,
        "treatment_outputs_present": dependencies_present,
        "treatment_candidate_files": len(treatment_files),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_ADAPTER_TAIL_PUBLIC16",
        "candidate_adapter": manifest["adapter"],
        "control_score": control_score,
        "treated_score": treated_score,
        "delta_points": treated_score - control_score,
        "gains": gains,
        "independent_gains": independent_gains,
        "losses": losses,
        "changed_outputs": sum(
            row.get("selected", False) for row in diagnostics.values()
        ),
        "diagnostics": diagnostics,
        "telemetry": {
            "runs": len(telemetry),
            "tasks": completed_tasks,
            "timeouts": timeouts,
            "elapsed_seconds": sum(
                float(row.get("elapsed", 0.0)) for row in telemetry
            ),
        },
        "checks": checks,
        "decision": (
            "promote_adapter_tail"
            if all(checks.values())
            else "reject_or_extend_adapter_tail"
        ),
        "claim_boundary": (
            "Fixed answer-free eligibility panel selected from cached primary "
            "view support. Labels are used only after adapter outputs are "
            "frozen. No remote action or scoring authorization."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = audit()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
