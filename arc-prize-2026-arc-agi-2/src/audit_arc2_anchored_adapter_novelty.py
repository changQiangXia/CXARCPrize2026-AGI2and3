"""Reproduce the two development gains under the anchored adapter gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(
    ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
))

from arc2_anchored_diversity_selector import (  # noqa: E402
    overlay_anchored_novelty,
)


CONTROL_POOL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)
CONTROL_SUBMISSION = ROOT / "research" / "submission_local_astra.json"
OUTPUT = ROOT / "research" / "ARC2_ANCHORED_ADAPTER_NOVELTY_20261101.json"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _adapter_id(sample_id: str) -> str:
    prefix, suffix = sample_id.split(".out", 1)
    return f"{prefix}.p3.out{suffix}"


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved = set()
    for task, outputs in solutions.items():
        for index, truth in enumerate(outputs):
            target = np.asarray(truth)
            row = submission[task][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
    total = sum(
        sum(key.startswith(f"{task}_") for key in solved) / len(outputs)
        for task, outputs in solutions.items()
    )
    return total, solved


def evaluate_panel(
    name: str,
    panel_root: Path,
    treatment_outputs: Path,
    *,
    max_novel_rank: int | None = None,
) -> dict:
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset

    solutions = _load(panel_root / "solutions.json")
    control = _load(CONTROL_SUBMISSION)
    data = ArcDataset.from_file(
        panel_root / "challenges.json"
    ).load_replies(panel_root / "solutions.json")
    keys = set(data.split_multi_replies().keys)

    control_decoder = ArcDecoder(data.split_multi_replies(), 2)
    control_decoder.load_decoded_results(str(CONTROL_POOL))
    control_samples = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in keys
    }
    adapter_decoder = ArcDecoder(data.split_multi_replies(), 2)
    adapter_decoder.load_decoded_results(str(treatment_outputs))
    adapter_samples = {
        key: {
            _adapter_id(sample_id): sample
            for sample_id, sample in samples.items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        for key, samples in adapter_decoder.decoded_results.items()
        if key in keys
    }
    combined = {
        key: {**control_samples.get(key, {}), **adapter_samples.get(key, {})}
        for key in keys
    }
    treated, diagnostics = overlay_anchored_novelty(
        combined,
        control,
        max_novel_rank=max_novel_rank,
        skip_full_support=True,
    )

    control_score, control_solved = _score(control, solutions)
    treated_score, treated_solved = _score(treated, solutions)
    return {
        "panel": name,
        "tasks": sorted(solutions),
        "outputs": len(keys),
        "control_score": control_score,
        "treated_score": treated_score,
        "delta_points": treated_score - control_score,
        "gains": sorted(treated_solved - control_solved),
        "losses": sorted(control_solved - treated_solved),
        "changed_outputs": sum(
            diagnostics[key].get("selected", False)
            for key in keys
        ),
        "unanchored_rejections": sum(
            diagnostics[key].get("alternate_rejected_unanchored", False)
            for key in keys
        ),
        "anchor_diagnostics": diagnostics,
    }


def audit(max_novel_rank: int | None = None) -> dict:
    panels = {
        "pilot8": evaluate_panel(
            "pilot8",
            Path("/root/arc2_artifacts/panels/arc2_sft_pilot8"),
            Path("/root/arc2_artifacts/runs/arc2_d4_pilot8/treatment_outputs"),
            max_novel_rank=max_novel_rank,
        ),
        "eval16": evaluate_panel(
            "eval16",
            ROOT / "research" / "arc2_nabidnur_sft_confirmation16_eval",
            ROOT
            / "research"
            / "arc2_nabidnur_sft_confirmation16_eval_run"
            / "treatment_outputs",
            max_novel_rank=max_novel_rank,
        ),
    }
    return panels


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--max-novel-rank", type=int)
    args = parser.parse_args()
    report = audit(args.max_novel_rank)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
