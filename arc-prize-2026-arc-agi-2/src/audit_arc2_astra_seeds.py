"""Apply the Astra postprocessor to the public two-seed NVARC archives."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc2_astra_expert import run
from src.audit_nvarc_candidates import exact_kgmon_rank, load_candidates, score_outputs, output_weights


ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = (
    ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s0" / "cands_seed0.tar",
    ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s1" / "cands_seed1.tar",
)


def _submission(data, selected: dict[str, list[np.ndarray]]):
    submission = data.get_submission(selected)
    data.complete_submission_with_fallback(selected, submission)
    data.assert_submission_complete(submission)
    return submission


def main() -> None:
    sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))
    from arc_loader import ArcDataset

    input_dir = ROOT / "input"
    data = ArcDataset.from_file(input_dir / "arc-agi_evaluation_challenges.json")
    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    weights = output_weights(solutions)
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    reports = []
    with tempfile.TemporaryDirectory() as temporary:
        temp = Path(temporary)
        for index, archive in enumerate(ARCHIVES):
            candidates = load_candidates(archive, f"seed{index}")
            selected = {
                key: exact_kgmon_rank(samples)
                for key, samples in candidates.items()
            }
            submission = _submission(data, selected)
            baseline = temp / f"baseline_seed{index}.json"
            baseline.write_text(
                json.dumps(submission),
                encoding="utf-8",
            )
            baseline_score, baseline_solved = score_outputs(
                selected,
                truth,
                weights,
                len(solutions),
            )
            report = run(
                ROOT
                / "research"
                / "kernels"
                / "evgendvorkin-boyko-nvarc"
                / "arc-2-2026-4-4-local-boyko-nvarc.ipynb",
                baseline,
                input_dir,
                ROOT / "research" / f"ARC2_ASTRA_SEED{index}_AUDIT.json",
                ROOT / "research" / f"submission_seed{index}_astra.json",
                promote=True,
                budget_seconds=300,
            )
            reports.append(
                {
                    "seed": index,
                    "archive": str(archive),
                    "baseline_score": baseline_score,
                    "baseline_solved": len(baseline_solved),
                    "astra_before": report["before"],
                    "astra_after": report["after"],
                    "delta_points": report["delta_points"],
                    "gained": report["gained_outputs"],
                    "lost": report["lost_outputs"],
                    "promoted": report["promoted_keys"],
                }
            )
    output = ROOT / "research" / "ARC2_ASTRA_TWO_SEED_AUDIT.json"
    output.write_text(
        json.dumps(reports, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(reports, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
