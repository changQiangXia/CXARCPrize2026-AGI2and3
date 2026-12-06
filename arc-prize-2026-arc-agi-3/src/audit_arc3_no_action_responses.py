"""Audit no-tool model responses and their immediate recovery context."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


TOOL_FINISH_REASONS = {"tool_calls", "function_call"}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(
                    f"{path}:{line_number}: expected a JSON object"
                )
            records.append(value)
    return records


def _response_usage(response: dict[str, Any]) -> dict[str, Any]:
    usage = response.get("usage")
    return usage if isinstance(usage, dict) else {}


def audit_file(
    path: Path,
    *,
    summary_interval_tokens: int = 32_768,
) -> dict[str, Any]:
    if summary_interval_tokens <= 0:
        raise ValueError("summary_interval_tokens must be positive")
    rows = _read_jsonl(path)
    responses = [
        (row_index, row)
        for row_index, row in enumerate(rows)
        if row.get("event") == "response"
    ]
    reasons = Counter(
        str(response.get("finish_reason") or "unknown")
        for _, response in responses
    )
    events: list[dict[str, Any]] = []
    prompt_tokens_in_order = [
        int(_response_usage(response).get("prompt_tokens") or 0)
        for _, response in responses
    ]
    positive_prompt_growth = sum(
        max(0, current - previous)
        for previous, current in zip(
            prompt_tokens_in_order,
            prompt_tokens_in_order[1:],
        )
    )
    prompt_growth: list[int] = []
    recovered = 0
    consecutive = 0
    previous_was_no_action = False
    for position, (row_index, response) in enumerate(responses):
        finish_reason = str(response.get("finish_reason") or "unknown")
        is_no_action = finish_reason not in TOOL_FINISH_REASONS
        if is_no_action:
            if previous_was_no_action:
                consecutive += 1
            usage = _response_usage(response)
            next_response = (
                responses[position + 1][1]
                if position + 1 < len(responses)
                else None
            )
            next_usage = (
                _response_usage(next_response)
                if next_response is not None
                else {}
            )
            next_finish = (
                str(next_response.get("finish_reason") or "unknown")
                if next_response is not None
                else None
            )
            completion_tokens = int(usage.get("completion_tokens") or 0)
            prompt_tokens = int(usage.get("prompt_tokens") or 0)
            next_prompt_tokens = int(next_usage.get("prompt_tokens") or 0)
            growth = (
                next_prompt_tokens - prompt_tokens
                if next_response is not None
                else None
            )
            if growth is not None:
                prompt_growth.append(growth)
            if next_finish in TOOL_FINISH_REASONS:
                recovered += 1
            events.append(
                {
                    "row_index": row_index,
                    "analysis_step": response.get("analysis_step"),
                    "request_index_within_turn": response.get(
                        "request_index_within_turn"
                    ),
                    "action": response.get("action"),
                    "finish_reason": finish_reason,
                    "completion_tokens": completion_tokens,
                    "prompt_tokens": prompt_tokens,
                    "next_finish_reason": next_finish,
                    "next_prompt_tokens": (
                        next_prompt_tokens
                        if next_response is not None
                        else None
                    ),
                    "prompt_token_growth": growth,
                }
            )
        previous_was_no_action = is_no_action
    return {
        "path": str(path),
        "responses": len(responses),
        "finish_reasons": dict(sorted(reasons.items())),
        "no_action_responses": len(events),
        "length_no_action_responses": sum(
            event["finish_reason"] == "length" for event in events
        ),
        "stop_no_action_responses": sum(
            event["finish_reason"] == "stop" for event in events
        ),
        "other_no_action_responses": sum(
            event["finish_reason"] not in {"length", "stop"}
            for event in events
        ),
        "no_action_completion_tokens": sum(
            event["completion_tokens"] for event in events
        ),
        "length_completion_tokens": sum(
            event["completion_tokens"]
            for event in events
            if event["finish_reason"] == "length"
        ),
        "recovered_to_tool_call": recovered,
        "consecutive_no_action_pairs": consecutive,
        "prompt_token_growth": prompt_growth,
        "positive_prompt_growth_tokens": positive_prompt_growth,
        "estimated_summary_intervals": (
            positive_prompt_growth // summary_interval_tokens
        ),
        "summary_interval_tokens": summary_interval_tokens,
        "events": events,
    }


def _discover_files(run_dirs: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for run_dir in run_dirs:
        if filename_glob := list(run_dir.glob("*_requests.jsonl")):
            files.extend(filename_glob)
    return sorted(set(files))


def audit_runs(
    run_dirs: Iterable[Path],
    *,
    summary_interval_tokens: int = 32_768,
) -> dict[str, Any]:
    if summary_interval_tokens <= 0:
        raise ValueError("summary_interval_tokens must be positive")
    paths = _discover_files(run_dirs)
    if not paths:
        raise ValueError("no *_requests.jsonl files found")
    files = [
        audit_file(
            path,
            summary_interval_tokens=summary_interval_tokens,
        )
        for path in paths
    ]
    growth = [
        value
        for result in files
        for value in result["prompt_token_growth"]
    ]
    return {
        "schema_version": 1,
        "run_dirs": [str(path.resolve()) for path in run_dirs],
        "files": len(files),
        "responses": sum(result["responses"] for result in files),
        "no_action_responses": sum(
            result["no_action_responses"] for result in files
        ),
        "length_no_action_responses": sum(
            result["length_no_action_responses"] for result in files
        ),
        "stop_no_action_responses": sum(
            result["stop_no_action_responses"] for result in files
        ),
        "other_no_action_responses": sum(
            result["other_no_action_responses"] for result in files
        ),
        "no_action_completion_tokens": sum(
            result["no_action_completion_tokens"] for result in files
        ),
        "length_completion_tokens": sum(
            result["length_completion_tokens"] for result in files
        ),
        "recovered_to_tool_call": sum(
            result["recovered_to_tool_call"] for result in files
        ),
        "consecutive_no_action_pairs": sum(
            result["consecutive_no_action_pairs"] for result in files
        ),
        "prompt_token_growth_count": len(growth),
        "prompt_token_growth_sum": sum(growth),
        "prompt_token_growth_median": (
            statistics.median(growth) if growth else None
        ),
        "prompt_token_growth_max": max(growth) if growth else None,
        "positive_prompt_growth_tokens": sum(
            result["positive_prompt_growth_tokens"] for result in files
        ),
        "estimated_summary_intervals": sum(
            result["estimated_summary_intervals"] for result in files
        ),
        "summary_interval_tokens": summary_interval_tokens,
        "per_game": files,
        "claim_boundary": (
            "Read-only request-log diagnostics. Prompt-token growth includes "
            "normal request changes as well as retained response content and is "
            "not itself a causal score estimate. Positive prompt growth is a "
            "coarse summary-trigger exposure proxy, not an exact count."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", action="append", type=Path, required=True)
    parser.add_argument(
        "--summary-interval-tokens",
        type=int,
        default=32_768,
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit_runs(
        args.run_dir,
        summary_interval_tokens=args.summary_interval_tokens,
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
