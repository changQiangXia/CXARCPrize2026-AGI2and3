"""Audit the conservative rank-3 cross-pool near-miss overlay."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))

from arc2_rank3_near_miss_selector import (  # noqa: E402
    overlay_rank3_near_miss,
)
from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved: set[str] = set()
    for task, outputs in solutions.items():
        for index, target in enumerate(outputs):
            target = np.asarray(target)
            row = submission[task][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
    return sum(
        sum(key.startswith(f"{task}_") for key in solved) / len(outputs)
        for task, outputs in solutions.items()
    ), solved


def _evaluate(panel_root: Path, control_outputs: Path, adapter_outputs: Path) -> dict:
    challenges = panel_root / "challenges.json"
    solutions_path = panel_root / "solutions.json"
    data = ArcDataset.from_file(challenges).load_replies(solutions_path)
    expected = set(data.split_multi_replies().keys)
    solutions = _load(solutions_path)

    control_decoder = ArcDecoder(data.split_multi_replies(), 2)
    control_decoder.load_decoded_results(str(control_outputs))
    control_samples = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in expected
    }
    control_decoder.decoded_results = control_samples
    baseline = data.get_submission(control_decoder.run_selection_algo())

    adapter_decoder = ArcDecoder(data.split_multi_replies(), 2)
    adapter_decoder.load_decoded_results(str(adapter_outputs))
    adapter_samples = {}
    for key, samples in adapter_decoder.decoded_results.items():
        if key not in expected:
            continue
        renamed = {}
        for sample_id, sample in samples.items():
            if ".p2" in sample_id.split(".out", 1)[0]:
                continue
            prefix, suffix = sample_id.rsplit(".out", 1)
            renamed[f"{prefix}.p3.out{suffix}"] = sample
        adapter_samples[key] = renamed

    treated, diagnostics = overlay_rank3_near_miss(
        control_samples=control_samples,
        adapter_samples=adapter_samples,
        baseline_submission=baseline,
    )
    control_score, control_solved = _score(baseline, solutions)
    treated_score, treated_solved = _score(treated, solutions)
    return {
        "panel": str(panel_root),
        "outputs": len(expected),
        "control_score": control_score,
        "treated_score": treated_score,
        "delta_points": treated_score - control_score,
        "gains": sorted(treated_solved - control_solved),
        "losses": sorted(control_solved - treated_solved),
        "changed_outputs": {
            key: value
            for key, value in diagnostics.items()
            if value.get("selected")
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--control-outputs", type=Path, required=True)
    parser.add_argument("--adapter-outputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = _evaluate(
        args.panel_root.resolve(),
        args.control_outputs.resolve(),
        args.adapter_outputs.resolve(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
