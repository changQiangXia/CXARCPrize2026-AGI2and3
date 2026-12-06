"""Smoke-test hidden-set submission assembly without model inference."""

from __future__ import annotations

import argparse
import hashlib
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

from arc_loader import ArcDataset  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--challenges",
        type=Path,
        default=ROOT / "input" / "arc-agi_test_challenges.json",
    )
    parser.add_argument(
        "--sample",
        type=Path,
        default=ROOT / "input" / "sample_submission.json",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    payload = args.challenges.read_bytes()
    data = ArcDataset.from_file(args.challenges)
    sample_submission = json.loads(args.sample.read_text())
    submission = data.get_submission({})
    fallback_keys = data.complete_submission_with_fallback(
        {},
        submission,
    )
    data.assert_submission_complete(submission)
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "challenges": str(args.challenges),
        "challenges_sha256": hashlib.sha256(payload).hexdigest(),
        "task_count": len(submission),
        "output_count": sum(len(outputs) for outputs in submission.values()),
        "fallback_output_count": len(fallback_keys),
        "attempt_keys_valid": all(
            set(output) == {"attempt_1", "attempt_2"}
            for outputs in submission.values()
            for output in outputs
        ),
        "task_ids_match_sample": (
            set(submission) == set(sample_submission)
        ),
        "output_counts_match_sample": all(
            len(submission[task_id]) == len(sample_submission[task_id])
            for task_id in sample_submission
        ),
        "schema_complete": True,
        "note": (
            "Fallback-only schema smoke; model inference is not exercised."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"tasks={report['task_count']} "
        f"outputs={report['output_count']} "
        f"fallbacks={report['fallback_output_count']} "
        "schema_complete=true"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
