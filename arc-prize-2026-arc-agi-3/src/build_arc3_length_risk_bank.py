"""Build a matched response-window bank for length and context risks."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / "artifacts/dev/arc3_memory_v3_startup_hardened_v1"
DEFAULT_OUTPUT = ROOT / "research/ARC3_LENGTH_RISK_BANK_20261029.json"
OUTPUT_LIMIT_TOKENS = 12_288
HIGH_CONTEXT_TOKENS = 98_304
NEAR_LIMIT_TOKENS = 10_240


def _rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _risk_strata(
    row: dict[str, Any],
    *,
    previous_prompt_tokens: int | None,
) -> list[str]:
    usage = row.get("usage") or {}
    completion = int(usage.get("completion_tokens") or 0)
    prompt = int(usage.get("prompt_tokens") or 0)
    strata = []
    if row.get("finish_reason") == "length":
        strata.append("output_limit")
    elif completion >= NEAR_LIMIT_TOKENS:
        strata.append("near_output_limit")
    if prompt >= HIGH_CONTEXT_TOKENS:
        strata.append("high_context")
    if previous_prompt_tokens is not None and prompt < previous_prompt_tokens:
        strata.append("post_context_trim")
    return strata or ["routine"]


def _response_records(path: Path) -> list[dict[str, Any]]:
    responses = [
        row for row in _rows(path) if row.get("event") == "response"
    ]
    records = []
    previous_prompt_tokens = None
    game = path.name.split("-", 1)[0]
    for index, response in enumerate(responses):
        usage = response.get("usage") or {}
        next_response = (
            responses[index + 1] if index + 1 < len(responses) else None
        )
        next_usage = (next_response or {}).get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        prompt_delta = (
            int(next_usage.get("prompt_tokens") or 0) - prompt_tokens
            if next_response
            else None
        )
        records.append(
            {
                "id": f"{game}:{index:04d}",
                "game": game,
                "response_index": index,
                "analysis_step": response.get("analysis_step"),
                "action": response.get("action"),
                "request_index_within_turn": response.get(
                    "request_index_within_turn"
                ),
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "reasoning_tokens": int(
                    usage.get("reasoning_tokens") or 0
                ),
                "image_tokens": int(
                    (usage.get("prompt_tokens_details") or {}).get(
                        "image_tokens"
                    )
                    or 0
                ),
                "finish_reason": response.get("finish_reason"),
                "next_finish_reason": (
                    next_response.get("finish_reason")
                    if next_response
                    else None
                ),
                "next_prompt_delta": prompt_delta,
                "context_trim_before": (
                    previous_prompt_tokens - prompt_tokens
                    if previous_prompt_tokens is not None
                    and prompt_tokens < previous_prompt_tokens
                    else 0
                ),
                "risk_strata": _risk_strata(
                    response,
                    previous_prompt_tokens=previous_prompt_tokens,
                ),
                "source": str(path),
            }
        )
        previous_prompt_tokens = prompt_tokens
    return records


def _distance(anchor: dict[str, Any], candidate: dict[str, Any]) -> tuple:
    return (
        0
        if candidate["request_index_within_turn"]
        == anchor["request_index_within_turn"]
        else 1,
        abs(
            int(candidate.get("analysis_step") or 0)
            - int(anchor.get("analysis_step") or 0)
        ),
        abs(candidate["prompt_tokens"] - anchor["prompt_tokens"]),
        abs(candidate["completion_tokens"] - anchor["completion_tokens"]),
    )


def _matched_controls(
    anchor: dict[str, Any],
    records: list[dict[str, Any]],
    *,
    limit: int = 2,
) -> list[str]:
    candidates = [
        row
        for row in records
        if row["id"] != anchor["id"]
        and row["game"] == anchor["game"]
        and row["finish_reason"] != "length"
    ]
    candidates.sort(key=lambda row: _distance(anchor, row))
    selected = []
    immediate = next(
        (
            row
            for row in candidates
            if row["game"] == anchor["game"]
            and row["response_index"] == anchor["response_index"] + 1
        ),
        None,
    )
    if immediate is not None:
        selected.append(immediate)
    for candidate in candidates:
        if len(selected) >= limit:
            break
        if candidate not in selected:
            selected.append(candidate)
    return [row["id"] for row in selected[:limit]]


def build_bank(run_dir: Path = DEFAULT_RUN) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    records = []
    for path in sorted(run_dir.glob("*_p0_requests.jsonl")):
        records.extend(_response_records(path))
    by_id = {record["id"]: record for record in records}
    length_ids = [
        record["id"]
        for record in records
        if "output_limit" in record["risk_strata"]
    ]
    matches = {
        case_id: _matched_controls(by_id[case_id], records)
        for case_id in length_ids
    }
    selected_ids = set(length_ids)
    for controls in matches.values():
        selected_ids.update(controls)
    selected = [
        {
            **record,
            "selection": (
                "positive" if record["id"] in length_ids else "matched_control"
            ),
            "matched_positive": next(
                (
                    case_id
                    for case_id, controls in matches.items()
                    if record["id"] in controls
                ),
                None,
            ),
        }
        for record in records
        if record["id"] in selected_ids
    ]
    stratum_counts = Counter(
        stratum
        for record in records
        for stratum in record["risk_strata"]
    )
    length_records = [by_id[case_id] for case_id in length_ids]
    return {
        "schema_version": 1,
        "source_run": str(run_dir),
        "response_count": len(records),
        "game_count": len({record["game"] for record in records}),
        "stratum_counts": dict(sorted(stratum_counts.items())),
        "length_events": len(length_records),
        "length_recovered_with_tool_calls": sum(
            row["next_finish_reason"] == "tool_calls"
            for row in length_records
        ),
        "length_completion_tokens": sum(
            row["completion_tokens"] for row in length_records
        ),
        "length_events_detail": length_records,
        "matched_controls": matches,
        "selected_cases": selected,
        "claim_boundary": (
            "Matched request-response windows from one startup-hardened dev "
            "run. This bank measures retry and context-risk exposure, not "
            "complete-game score uplift."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_bank(args.run_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "responses": report["response_count"],
                "length_events": report["length_events"],
                "recovered": report["length_recovered_with_tool_calls"],
                "matched_cases": len(report["selected_cases"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
