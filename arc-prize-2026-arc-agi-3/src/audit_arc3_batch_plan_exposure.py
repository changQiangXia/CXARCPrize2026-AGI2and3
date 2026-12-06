"""Measure multi-action plan exposure in recorded ARC3 request logs."""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS = (
    ROOT / "artifacts/dev/arc3_memory_v3_startup_hardened_v1",
    ROOT / "artifacts/dev/arc3_memory_v3_adaptive_floor_v1",
)
DEFAULT_OUTPUT = ROOT / "research/ARC3_BATCH_PLAN_EXPOSURE_20261029.json"
EXECUTED_RE = re.compile(r"code executed\s+(\d+)\s+actions?", re.IGNORECASE)
EMPTY_RE = re.compile(r"executed NO actions", re.IGNORECASE)
STOP_RE = re.compile(
    r"(?:stopped after|stopped_early|batch stopped|guard)",
    re.IGNORECASE,
)


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        str(item.get("text") or "")
        for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    )


def _requests(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _last_user_text(messages: list[dict[str, Any]]) -> str:
    message = next(
        (
            item
            for item in reversed(messages)
            if item.get("role") == "user"
        ),
        None,
    )
    return _content_text((message or {}).get("content"))


def _counts(values: list[int]) -> dict[str, Any]:
    multi = [value for value in values if value >= 2]
    bins = Counter(
        "0"
        if value == 0
        else "1"
        if value == 1
        else "2"
        if value == 2
        else "3-5"
        if value <= 5
        else "6-10"
        if value <= 10
        else "11+"
        for value in values
    )
    total_actions = sum(values)
    batch_actions = sum(multi)
    action_bearing_turns = sum(value > 0 for value in values)
    return {
        "matched_turns": len(values),
        "action_bearing_turns": action_bearing_turns,
        "zero_action_turns": sum(value == 0 for value in values),
        "single_action_turns": sum(value == 1 for value in values),
        "multi_action_turns": len(multi),
        "total_actions": total_actions,
        "batch_actions": batch_actions,
        "multi_action_fraction_all_turns": len(multi) / max(1, len(values)),
        "multi_action_fraction_action_bearing": (
            len(multi) / max(1, action_bearing_turns)
        ),
        "batch_action_fraction": batch_actions / max(1, total_actions),
        "mean_actions_per_matched_turn": (
            total_actions / max(1, len(values))
        ),
        "median_multi_action_batch": (
            statistics.median(multi) if multi else 0
        ),
        "max_multi_action_batch": max(multi, default=0),
        "action_count_bins": dict(sorted(bins.items())),
    }


def audit_run(run_dir: Path) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    per_game = {}
    all_counts = []
    stop_markers = 0
    for path in sorted(run_dir.glob("*_p0_requests.jsonl")):
        game = path.name.split("-", 1)[0]
        responses = [
            row
            for row in _requests(path)
            if row.get("event") == "response"
        ]
        counts = []
        for current, following in zip(responses, responses[1:]):
            text = _last_user_text(following.get("messages") or [])
            match = EXECUTED_RE.search(text)
            if match:
                counts.append(int(match.group(1)))
            elif EMPTY_RE.search(text):
                counts.append(0)
            if STOP_RE.search(text):
                stop_markers += 1
        per_game[game] = _counts(counts)
        all_counts.extend(counts)
    summary = _counts(all_counts)
    summary["games"] = len(per_game)
    summary["stop_markers"] = stop_markers
    return {
        "run_dir": str(run_dir),
        "summary": summary,
        "per_game": per_game,
    }


def build_report(run_dirs: tuple[Path, ...] = DEFAULT_RUNS) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "runs": {
            run_dir.name: audit_run(run_dir) for run_dir in run_dirs
        },
        "claim_boundary": (
            "Plan exposure derived from executed-action counts in recorded "
            "user prompts. It measures how much behavior H73 can influence, "
            "not whether the prompt improves score."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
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
