"""Replay ARC2 selection from a failed dev run without repeating GPU inference."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = ("0934a4d8", "36a08778", "981571dc", "aa4ec2a5")
KNOWN_CORRECT = {
    "36a08778_0",
    "36a08778_1",
    "981571dc_0",
    "aa4ec2a5_0",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input")
    parser.add_argument("--replay-dir", type=Path)
    parser.add_argument("--expected-tasks", default=",".join(DEFAULT_TASKS))
    args = parser.parse_args()

    replay_dir = args.replay_dir or args.run_dir / "local_replay"
    replay_dir.mkdir(parents=True, exist_ok=True)
    inference_dir = args.run_dir / "inference_outputs"
    if not inference_dir.is_dir():
        raise FileNotFoundError(inference_dir)

    sys.path.insert(0, str(args.run_dir.resolve()))
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset

    data = ArcDataset.from_file(
        args.input_dir / "arc-agi_evaluation_challenges.json"
    )
    data = data.load_replies(
        args.input_dir / "arc-agi_evaluation_solutions.json"
    )
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(inference_dir))
    results = decoder.run_rank_fusion_selection_algo()

    expected_tasks = set(filter(None, args.expected_tasks.split(",")))
    selected_tasks = {key.rsplit("_", 1)[0] for key in results}
    if not selected_tasks:
        raise RuntimeError("local replay selected no adaptive candidates")
    unexpected = sorted(selected_tasks - expected_tasks)
    if unexpected:
        raise RuntimeError(f"selected unexpected tasks: {unexpected}")

    submission = data.get_submission(results)
    fallback_keys = data.complete_submission_with_fallback(
        results,
        submission,
    )
    data.assert_submission_complete(submission)
    score = data.validate_submission(submission)
    solved_outputs = []
    for task_id, answers in data.replies.items():
        for index, answer in enumerate(answers):
            output = submission[task_id][index]
            if any(
                output.get(f"attempt_{attempt}") == answer
                for attempt in (1, 2)
            ):
                solved_outputs.append(f"{task_id}_{index}")

    submission_path = replay_dir / "submission.json"
    submission_path.write_text(json.dumps(submission), encoding="utf-8")
    report = {
        "task_count": len(submission),
        "selected_output_count": len(results),
        "selected_outputs": sorted(results),
        "fallback_output_count": len(fallback_keys),
        "fallback_outputs": fallback_keys,
        "score_task_units": score,
        "score_percentage": 100.0 * score / len(data.keys),
        "solved_outputs": sorted(solved_outputs),
        "known_dev_correct_reproduced": sorted(KNOWN_CORRECT & set(solved_outputs)),
        "all_known_dev_correct_reproduced": KNOWN_CORRECT <= set(solved_outputs),
        "valid": (
            KNOWN_CORRECT <= set(solved_outputs)
            and score >= 3.0
            and selected_tasks <= expected_tasks
        ),
    }
    (replay_dir / "selection_manifest.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
