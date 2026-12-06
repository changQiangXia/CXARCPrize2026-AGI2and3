"""Compare aggressive and anchored adapter selectors on a frozen adapter panel."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(
    0,
    str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"),
)

import arc2_anchored_consensus_selector as anchored  # noqa: E402
import arc2_consensus_diversity_selector as aggressive  # noqa: E402
from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved = set()
    units = 0.0
    for task, expected_outputs in solutions.items():
        hits = 0
        for index, expected in enumerate(expected_outputs):
            target = np.asarray(expected)
            row = submission[task][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
                hits += 1
        units += hits / len(expected_outputs)
    return units, solved


def _adapter_samples(samples: dict) -> dict:
    adapter = {}
    for sample_id, sample in samples.items():
        source = sample_id.split(".out", 1)[0]
        if ".p2" in source:
            continue
        adapter[f"{source}.p3.out{sample_id.split('.out', 1)[1]}"] = sample
    return adapter


def _per_task_units(
    solved: set[str],
    solutions: dict,
) -> np.ndarray:
    values = []
    for task, outputs in solutions.items():
        hits = sum(f"{task}_{index}" in solved for index in range(len(outputs)))
        values.append(hits / len(outputs))
    return np.asarray(values, dtype=float)


def _bootstrap_delta(
    control_units: np.ndarray,
    treatment_units: np.ndarray,
    *,
    iterations: int = 20000,
    seed: int = 20261102,
) -> dict[str, float | list[float]]:
    deltas = treatment_units - control_units
    rng = np.random.default_rng(seed)
    samples = np.empty(iterations, dtype=float)
    for index in range(iterations):
        selected = rng.integers(
            0,
            len(deltas),
            size=len(deltas),
        )
        samples[index] = float(np.mean(deltas[selected]))
    return {
        "delta_points": float(np.mean(deltas) * 100.0),
        "bootstrap_95_ci_points": [
            float(np.quantile(samples, 0.025) * 100.0),
            float(np.quantile(samples, 0.975) * 100.0),
        ],
        "probability_positive": float(np.mean(samples > 0.0)),
    }


def audit(
    *,
    panel_root: Path,
    output_root: Path,
    control_root: Path,
    control_submission: Path,
) -> dict[str, Any]:
    solutions = json.loads(
        (panel_root / "solutions.json").read_text(encoding="utf-8")
    )
    supplied_control = json.loads(
        control_submission.read_text(encoding="utf-8")
    )
    data = ArcDataset.from_file(
        panel_root / "challenges.json"
    ).load_replies(panel_root / "solutions.json")
    expanded = data.split_multi_replies()
    keys = set(expanded.keys)

    control_decoder = ArcDecoder(expanded, n_guesses=2)
    control_decoder.load_decoded_results(str(control_root))
    base_samples = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in keys
    }
    # Compare adapter policies against the exact base-only selection used by
    # the finalizer.  The supplied full submission can contain postprocessing
    # from other passes and would otherwise create a false attempt-1 mismatch.
    base_selected, _ = aggressive.select_all(base_samples)
    control = data.get_submission(base_selected)
    treatment_decoder = ArcDecoder(expanded, n_guesses=2)
    treatment_decoder.load_decoded_results(str(output_root))
    adapter_samples = {
        key: _adapter_samples(samples)
        for key, samples in treatment_decoder.decoded_results.items()
        if key in keys
    }
    combined = {
        key: {
            **base_samples.get(key, {}),
            **adapter_samples.get(key, {}),
        }
        for key in keys
    }

    control_score, control_solved = _score(control, solutions)
    control_units = _per_task_units(control_solved, solutions)
    reports = {}
    for name, selector in (
        ("aggressive", aggressive),
        ("anchored", anchored),
    ):
        selected, diagnostics = selector.select_all(combined)
        submission = data.get_submission(selected)
        score, solved = _score(submission, solutions)
        changed = [
            key
            for key, info in diagnostics.items()
            if info.get("alternate_filled", info.get("selected", False))
        ]
        reports[name] = {
            "score": score,
            "delta_points": score - control_score,
            "solved": sorted(solved),
            "gained": sorted(solved - control_solved),
            "lost": sorted(control_solved - solved),
            "changed_outputs": sorted(changed),
            "diagnostics": diagnostics,
            "bootstrap": _bootstrap_delta(
                control_units,
                _per_task_units(solved, solutions),
            ),
        }

    checks = {
        "all_panel_tasks_covered": all(
            set(reports[name]["diagnostics"]) == keys for name in reports
        ),
        "aggressive_has_observed_loss": bool(reports["aggressive"]["lost"]),
        "anchored_has_no_loss": not reports["anchored"]["lost"],
        "anchored_has_gain": bool(reports["anchored"]["gained"]),
        "all_scores_beat_control": all(
            report["score"] > control_score
            for report in reports.values()
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_ADAPTER_SELECTOR_COMPARISON",
        "panel_root": str(panel_root),
        "output_root": str(output_root),
        "control_root": str(control_root),
        "control_submission_reference": str(control_submission),
        "control_reference_task_count": len(supplied_control),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "selectors": reports,
        "checks": checks,
        "decision": (
            "prefer_anchored_zero_loss_selector"
            if (
                checks["anchored_has_no_loss"]
                and checks["anchored_has_gain"]
                and checks["aggressive_has_observed_loss"]
            )
            else "manual_review"
        ),
        "claim_boundary": (
            "This is a fixed public-evaluation panel, not a hidden-score "
            "estimate. The selector audit uses labels only after both "
            "candidate selections have been computed."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--control-root", type=Path, required=True)
    parser.add_argument("--control-submission", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(
        panel_root=args.panel_root.resolve(),
        output_root=args.output_root.resolve(),
        control_root=args.control_root.resolve(),
        control_submission=args.control_submission.resolve(),
    )
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
