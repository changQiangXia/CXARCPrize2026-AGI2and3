"""Select local NVARC candidates and write a format-checked submission."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

WORK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK_DIR))

from arc_decoder import ArcDecoder
from arc_loader import ArcDataset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--inference-dir", type=Path, required=True)
    parser.add_argument("--submission", type=Path, required=True)
    args = parser.parse_args()

    data = ArcDataset.from_file(args.input_dir / "arc-agi_evaluation_challenges.json")
    data = data.load_replies(args.input_dir / "arc-agi_evaluation_solutions.json")
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(args.inference_dir))
    results = decoder.run_rank_fusion_selection_algo()
    submission = data.get_submission(results)
    fallback_keys = data.complete_submission_with_fallback(
        results,
        submission,
    )
    data.assert_submission_complete(submission)

    args.submission.parent.mkdir(parents=True, exist_ok=True)
    args.submission.write_text(json.dumps(submission), encoding="utf-8")
    score = data.validate_submission(submission)
    manifest_path = args.submission.with_suffix(
        args.submission.suffix + ".manifest.json"
    )
    manifest_path.write_text(
        json.dumps(
            {
                "task_count": len(submission),
                "selected_output_count": len(results),
                "fallback_outputs": fallback_keys,
                "score_task_units": score,
                "score_percentage": 100.0 * score / len(data.keys),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("tasks in submission:", len(submission))
    print(
        "fallback outputs:",
        len(fallback_keys),
        fallback_keys[:10],
    )
    print("local evaluation task units:", score)
    print(
        "local evaluation percentage:",
        100.0 * score / len(data.keys),
    )
    print("selection manifest:", manifest_path)


if __name__ == "__main__":
    main()
