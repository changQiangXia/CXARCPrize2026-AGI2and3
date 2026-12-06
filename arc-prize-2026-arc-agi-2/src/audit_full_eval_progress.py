"""Audit completed tasks from an in-progress serial ARC-AGI-2 TTT run."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
sys.path.insert(0, str(LOCAL_WORK))

from arc_decoder import ArcDecoder, ranked_kgmon  # noqa: E402

if __package__:
    from .audit_nvarc_candidates import load_candidates, ranked_groups
else:
    from audit_nvarc_candidates import load_candidates, ranked_groups


def completed_pass_a_tasks(telemetry: Path) -> set[str]:
    completed = set()
    if not telemetry.is_file():
        return completed
    for line in telemetry.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            record.get("pass_name") == "A"
            and not record.get("timed_out", False)
        ):
            completed.add(str(record.get("task")))
    return completed


def completed_pass_a_from_log(log_path: Path) -> set[str]:
    pattern = re.compile(
        r"\[Rank \d+\] finished (\S+) \(A\) in [0-9.]+s"
    )
    if not log_path.is_file():
        return set()
    return {
        match.group(1)
        for match in pattern.finditer(
            log_path.read_text(encoding="utf-8", errors="replace")
        )
    }


def primary_samples(decoded_results: dict) -> dict:
    decoder = ArcDecoder(None, 2)
    decoder.decoded_results = decoded_results
    primary, _secondary = decoder.split_passes(decoded_results)
    return primary


def output_weights(
    solutions: dict[str, list[list[list[int]]]],
) -> dict[str, float]:
    return {
        f"{task}_{index}": 1.0 / len(outputs)
        for task, outputs in solutions.items()
        for index in range(len(outputs))
    }


def audit(
    inference_dir: Path,
    telemetry: Path,
    seed_archives: list[Path],
    *,
    run_log: Path | None = None,
) -> dict:
    completed_from_telemetry = completed_pass_a_tasks(telemetry)
    completed = (
        completed_from_telemetry | completed_pass_a_from_log(run_log)
        if run_log is not None
        else completed_from_telemetry
    )
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    completed &= set(challenges)
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    decoder = ArcDecoder(None, 2)
    decoder.load_decoded_results(str(inference_dir))
    local = primary_samples(decoder.decoded_results)
    completed_keys = {
        key
        for key in truth
        if key.rsplit("_", 1)[0] in completed
    }

    seed_candidates = [
        load_candidates(path, f"seed{index}")
        for index, path in enumerate(seed_archives)
    ]
    rows = []
    local_oracle = local_top1 = local_top2 = 0
    seed_oracle = [0 for _ in seed_candidates]
    seed_top2 = [0 for _ in seed_candidates]
    for output_key in sorted(completed_keys):
        task, index_text = output_key.rsplit("_", 1)
        samples = local.get(output_key, {})
        ranked = ranked_kgmon(samples)
        true_rank = next(
            (
                rank
                for rank, (_, grid) in enumerate(ranked, start=1)
                if np.array_equal(grid, truth[output_key])
            ),
            None,
        )
        local_oracle += true_rank is not None
        local_top1 += true_rank == 1
        local_top2 += true_rank is not None and true_rank <= 2
        seed_row = []
        for seed_index, candidates in enumerate(seed_candidates):
            ranked_seed = ranked_groups(
                candidates.get(output_key, {}),
                lambda group: group.kgmon,
            )
            seed_rank = next(
                (
                    rank
                    for rank, group in enumerate(ranked_seed, start=1)
                    if np.array_equal(group.grid, truth[output_key])
                ),
                None,
            )
            seed_oracle[seed_index] += seed_rank is not None
            seed_top2[seed_index] += seed_rank is not None and seed_rank <= 2
            seed_row.append(
                {
                    "seed": seed_index,
                    "n_unique": len(ranked_seed),
                    "truth_rank": seed_rank,
                }
            )
        rows.append(
            {
                "output_key": output_key,
                "task": task,
                "test_index": int(index_text),
                "weight": weights[output_key],
                "local_n_unique": len(ranked),
                "local_truth_rank": true_rank,
                "seeds": seed_row,
            }
        )

    completed_weight = sum(weights[key] for key in completed_keys)
    local_top2_weight = sum(
        weights[row["output_key"]]
        for row in rows
        if row["local_truth_rank"] is not None
        and row["local_truth_rank"] <= 2
    )
    by_task = defaultdict(list)
    for row in rows:
        by_task[row["task"]].append(row)
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evidence_status": (
            "partial run; successful telemetry and run-log tasks only"
            if run_log is not None
            else "partial run; successful telemetry tasks only"
        ),
        "completed_tasks": sorted(completed),
        "completed_task_count": len(completed),
        "total_tasks": len(challenges),
        "completed_outputs": len(rows),
        "completed_output_weight": completed_weight,
        "local": {
            "oracle_outputs": local_oracle,
            "top1_outputs": local_top1,
            "top2_outputs": local_top2,
            "top2_weight_fraction": (
                local_top2_weight / completed_weight
                if completed_weight
                else 0.0
            ),
            "contribution_points_on_120_tasks": (
                100.0 * local_top2_weight / len(challenges)
            ),
        },
        "seed_reference": [
            {
                "seed": index,
                "archive": str(path),
                "oracle_outputs": seed_oracle[index],
                "top2_outputs": seed_top2[index],
            }
            for index, path in enumerate(seed_archives)
        ],
        "task_summary": {
            task: {
                "outputs": len(task_rows),
                "local_top2": sum(
                    row["local_truth_rank"] is not None
                    and row["local_truth_rank"] <= 2
                    for row in task_rows
                ),
                "local_oracle": sum(
                    row["local_truth_rank"] is not None
                    for row in task_rows
                ),
            }
            for task, task_rows in sorted(by_task.items())
        },
        "outputs": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inference-dir", type=Path, required=True)
    parser.add_argument("--telemetry", type=Path, required=True)
    parser.add_argument(
        "--log",
        type=Path,
        help="run-specific log; preferred over possibly shared telemetry",
    )
    parser.add_argument("--seed", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    seeds = args.seed or [
        ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s0"
        / "cands_seed0.tar",
        ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s1"
        / "cands_seed1.tar",
    ]
    report = audit(
        args.inference_dir,
        args.telemetry,
        seeds,
        run_log=args.log,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    local = report["local"]
    print(
        f"tasks={report['completed_task_count']}/{report['total_tasks']} "
        f"outputs={report['completed_outputs']} "
        f"oracle={local['oracle_outputs']} "
        f"top2={local['top2_outputs']} "
        f"contribution={local['contribution_points_on_120_tasks']:.3f}"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
