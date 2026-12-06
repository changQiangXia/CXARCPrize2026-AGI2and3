"""Estimate rolling-summary trigger exposure from recorded ARC3 requests."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.arc3_local_eval import evaluate_run


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS = (
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_startup_hardened_v1",
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_adaptive_floor_v1",
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_SUMMARY_INTERVAL_AUDIT.json"
INTERVALS = (8_192, 12_288, 16_384, 24_576, 32_768, 49_152)


def _triggers(trace: list[int], interval: int) -> int:
    since = 0
    count = 0
    for before, after in zip(trace, trace[1:]):
        if after > before:
            since += after - before
        if since >= interval:
            count += 1
            since = 0
    return count


def audit_run(run_dir: Path) -> dict[str, Any]:
    evaluated = evaluate_run(run_dir)
    per_game = {}
    for game in evaluated["games"]:
        trace = game["request"]["prompt_tokens_trace"]
        per_game[game["game_id"]] = {
            str(interval): _triggers(trace, interval)
            for interval in INTERVALS
        }
    summary = {}
    for interval in INTERVALS:
        values = [row[str(interval)] for row in per_game.values()]
        summary[str(interval)] = {
            "total": sum(values),
            "mean_per_game": sum(values) / len(values),
            "min_per_game": min(values),
            "max_per_game": max(values),
        }
    baseline_8k = summary["8192"]["total"]
    for interval in INTERVALS:
        summary[str(interval)]["ratio_to_8192"] = (
            summary[str(interval)]["total"] / baseline_8k
            if baseline_8k
            else None
        )
    return {
        "run_dir": str(run_dir),
        "games": len(per_game),
        "summary": summary,
        "per_game": per_game,
    }


def build_report(run_dirs: tuple[Path, ...] = DEFAULT_RUNS) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "intervals": list(INTERVALS),
        "claim_boundary": (
            "Trigger exposure is estimated from positive recorded prompt-token "
            "growth, resetting a counter after each threshold. It is a "
            "sample-frequency proxy, not an exact replay of the harness "
            "message counter or a score estimate."
        ),
        "runs": {
            run_dir.name: audit_run(run_dir) for run_dir in run_dirs
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                name: run["summary"]
                for name, run in report["runs"].items()
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
