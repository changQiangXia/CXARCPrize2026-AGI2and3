"""Audit zero-tool length responses and their immediate retries."""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS = (
    ROOT / "artifacts/dev/arc3_memory_v3_startup_hardened_v1",
    ROOT / "artifacts/dev/arc3_memory_v3_adaptive_floor_v1",
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_LENGTH_RETRY_EXPOSURE.json"


def _responses(path: Path) -> list[dict[str, Any]]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [row for row in rows if row.get("event") == "response"]


def audit_run(run_dir: Path) -> dict[str, Any]:
    events = []
    for path in sorted(run_dir.glob("*_p0_requests.jsonl")):
        responses = _responses(path)
        for index, response in enumerate(responses):
            if response.get("finish_reason") != "length":
                continue
            next_response = (
                responses[index + 1] if index + 1 < len(responses) else None
            )
            usage = response.get("usage") or {}
            next_usage = (next_response or {}).get("usage") or {}
            events.append(
                {
                    "game": path.name.split("-", 1)[0],
                    "analysis_step": response.get("analysis_step"),
                    "action": response.get("action"),
                    "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                    "completion_tokens": int(
                        usage.get("completion_tokens") or 0
                    ),
                    "reasoning_tokens": int(
                        usage.get("reasoning_tokens") or 0
                    ),
                    "retry_prompt_tokens": int(
                        next_usage.get("prompt_tokens") or 0
                    ),
                    "retry_prompt_delta": (
                        int(next_usage.get("prompt_tokens") or 0)
                        - int(usage.get("prompt_tokens") or 0)
                        if next_response
                        else None
                    ),
                    "retry_completion_tokens": int(
                        next_usage.get("completion_tokens") or 0
                    ),
                    "retry_finish_reason": (
                        next_response.get("finish_reason")
                        if next_response
                        else None
                    ),
                }
            )
    completion = [event["completion_tokens"] for event in events]
    retry_completion = [
        event["retry_completion_tokens"] for event in events
    ]
    prompt_deltas = [
        event["retry_prompt_delta"]
        for event in events
        if event["retry_prompt_delta"] is not None
    ]
    return {
        "run_dir": str(run_dir),
        "events": events,
        "summary": {
            "count": len(events),
            "affected_games": sorted({event["game"] for event in events}),
            "total_length_completion_tokens": sum(completion),
            "mean_retry_completion_tokens": (
                sum(retry_completion) / len(retry_completion)
                if retry_completion
                else 0.0
            ),
            "recovered_with_tool_calls": sum(
                event["retry_finish_reason"] == "tool_calls"
                for event in events
            ),
            "retry_prompt_delta_median": (
                statistics.median(prompt_deltas)
                if prompt_deltas
                else None
            ),
            "retry_prompt_delta_min": (
                min(prompt_deltas) if prompt_deltas else None
            ),
            "retry_prompt_delta_max": (
                max(prompt_deltas) if prompt_deltas else None
            ),
        },
    }


def build_report(run_dirs: tuple[Path, ...] = DEFAULT_RUNS) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "runs": {
            run_dir.name: audit_run(run_dir) for run_dir in run_dirs
        },
        "claim_boundary": (
            "Retry exposure from recorded request logs. It measures process "
            "waste and recovery, not the effect of the H57/H58 patches on "
            "complete-game score."
        ),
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
