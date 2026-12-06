"""Measure rank fusion when a public seed archive is used as a pseudo pass."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
sys.path.insert(0, str(LOCAL_WORK))
sys.path.insert(0, str(ROOT / "src"))

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402
from audit_nvarc_candidates import load_candidates  # noqa: E402
from evaluate_full_local_candidate import score_results  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--inference-dir",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--seed-archive",
        type=Path,
        required=True,
    )
    parser.add_argument("--quantile", type=float, default=0.4)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(args.inference_dir))
    primary_samples, _secondary_samples = decoder.split_passes(
        decoder.decoded_results
    )
    primary_decoder = ArcDecoder(None, 2)
    primary_decoder.decoded_results = primary_samples
    primary_results = primary_decoder.run_selection_algo()

    seed = load_candidates(args.seed_archive, "seed_overlay")
    for output_key, samples in seed.items():
        bucket = decoder.decoded_results.setdefault(output_key, {})
        for sample_id, sample in samples.items():
            bucket[f"{sample_id}.p2"] = sample
    fused_results = decoder.run_rank_fusion_selection_algo(
        quantile=args.quantile
    )

    primary = score_results(primary_results, solutions)
    fused = score_results(fused_results, solutions)
    gained = sorted(
        set(fused["solved_outputs"]) - set(primary["solved_outputs"])
    )
    lost = sorted(
        set(primary["solved_outputs"]) - set(fused["solved_outputs"])
    )
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "inference_dir": str(args.inference_dir.resolve()),
        "seed_archive": str(args.seed_archive.resolve()),
        "quantile": args.quantile,
        "primary_task_units": primary["task_units"],
        "primary_percentage": primary["percentage"],
        "fused_task_units": fused["task_units"],
        "fused_percentage": fused["percentage"],
        "gained_outputs": gained,
        "lost_outputs": lost,
        "status": "diagnostic_pseudo_pass_not_confirmation",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"primary={primary['percentage']:.3f}% "
        f"fused={fused['percentage']:.3f}% "
        f"gained={len(gained)} lost={len(lost)}"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
