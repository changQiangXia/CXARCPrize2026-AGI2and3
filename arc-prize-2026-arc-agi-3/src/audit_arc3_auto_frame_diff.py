"""Measure prompt cost and degradation of ARC3 auto frame diffs."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
if str(HARNESS_ROOT) not in sys.path:
    sys.path.insert(0, str(HARNESS_ROOT))

from inference.agent.tool_agent import _render_auto_frame_diff  # noqa: E402
from inference.utils.frame_diff import compute_frame_diff  # noqa: E402
from inference.utils.grid_utils import ARC_COLOR_CHARS  # noqa: E402
from inference.utils.segmentation import segment_layer  # noqa: E402


DEFAULT_EVENTS = ROOT / "external/tufa_duck_example_run/events"
DEFAULT_REQUESTS = ROOT / "artifacts/dev/arc3_memory_v3_startup_hardened_v1"
DEFAULT_OUTPUT = ROOT / "research/ARC3_AUTO_FRAME_DIFF_AUDIT_20261029.json"
DEFAULT_BUDGET_TOKENS = 300


def _events(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _turn_frames(events: list[dict[str, Any]]) -> list[list[int]]:
    initial = next(
        (event["board"] for event in events if event.get("type") == "initial"),
        None,
    )
    grouped: dict[int, list[int]] = {}
    for event in events:
        if event.get("type") != "action":
            continue
        step = int(event.get("analysis_step") or 0)
        grouped[step] = event["board"]
    frames = [initial] if initial is not None else []
    frames.extend(grouped[step] for step in sorted(grouped))
    return frames


def audit_tool_calls(requests_dir: Path) -> dict[str, Any]:
    seen_calls = set()
    total_calls = 0
    frame_diff_calls = 0
    per_game = {}
    for path in sorted(requests_dir.resolve().glob("*_p0_requests.jsonl")):
        game = path.name.split("-", 1)[0]
        game_total = 0
        game_frame_diff = 0
        for row in _events(path):
            if row.get("event") != "request":
                continue
            for message in row.get("messages") or []:
                if message.get("role") != "assistant":
                    continue
                for call in message.get("tool_calls") or []:
                    call_id = call.get("id")
                    if not call_id or call_id in seen_calls:
                        continue
                    seen_calls.add(call_id)
                    game_total += 1
                    arguments = (
                        (call.get("function") or {}).get("arguments") or ""
                    )
                    if "frame_diff(" in arguments:
                        game_frame_diff += 1
        per_game[game] = {
            "tool_calls": game_total,
            "frame_diff_calls": game_frame_diff,
            "frame_diff_fraction": (
                game_frame_diff / max(1, game_total)
            ),
        }
        total_calls += game_total
        frame_diff_calls += game_frame_diff
    return {
        "requests_dir": str(requests_dir.resolve()),
        "tool_calls": total_calls,
        "frame_diff_calls": frame_diff_calls,
        "frame_diff_fraction": frame_diff_calls / max(1, total_calls),
        "per_game": per_game,
    }


def _lines(before: list[int], after: list[int], budget: int) -> list[str]:
    before_nodes = segment_layer(before, ARC_COLOR_CHARS).get("nodes", [])
    after_nodes = segment_layer(after, ARC_COLOR_CHARS).get("nodes", [])
    diff = compute_frame_diff(
        before,
        after,
        before_nodes,
        after_nodes,
        max_group_match=40,
    )
    total_cells = len(before) * (len(before[0]) if before else 0)
    return _render_auto_frame_diff(diff, budget, total_cells=total_cells)


def audit_game(
    path: Path,
    *,
    budget_tokens: int,
) -> dict[str, Any]:
    frames = _turn_frames(_events(path))
    rows = []
    for before, after in zip(frames, frames[1:]):
        rendered = _lines(before, after, budget_tokens)
        text = "\n".join(rendered)
        rows.append(
            {
                "chars": len(text),
                "estimated_tokens": len(text) // 3,
                "lines": len(rendered),
                "counts_only": (
                    len(rendered) == 1
                    and "details omitted" in rendered[0]
                ),
                "no_change": (
                    len(rendered) == 1
                    and "no cell changed" in rendered[0].lower()
                ),
                "text": text,
            }
        )
    return {
        "game": path.name.split("-", 1)[0],
        "diffs": len(rows),
        "mean_chars": (
            statistics.mean(row["chars"] for row in rows) if rows else 0.0
        ),
        "median_chars": (
            statistics.median(row["chars"] for row in rows) if rows else 0.0
        ),
        "max_chars": max((row["chars"] for row in rows), default=0),
        "mean_estimated_tokens": (
            statistics.mean(row["estimated_tokens"] for row in rows)
            if rows
            else 0.0
        ),
        "max_estimated_tokens": max(
            (row["estimated_tokens"] for row in rows),
            default=0,
        ),
        "counts_only": sum(row["counts_only"] for row in rows),
        "no_change": sum(row["no_change"] for row in rows),
        "rows": rows,
    }


def build_report(
    events_dir: Path = DEFAULT_EVENTS,
    requests_dir: Path = DEFAULT_REQUESTS,
    *,
    budget_tokens: int = DEFAULT_BUDGET_TOKENS,
) -> dict[str, Any]:
    per_game = [
        audit_game(path, budget_tokens=budget_tokens)
        for path in sorted(events_dir.resolve().glob("*.jsonl"))
    ]
    rows = [
        row
        for game in per_game
        for row in game["rows"]
    ]
    return {
        "schema_version": 1,
        "events_dir": str(events_dir.resolve()),
        "budget_tokens": budget_tokens,
        "games": len(per_game),
        "turns": len(rows),
        "mean_chars": (
            statistics.mean(row["chars"] for row in rows) if rows else 0.0
        ),
        "median_chars": (
            statistics.median(row["chars"] for row in rows) if rows else 0.0
        ),
        "max_chars": max((row["chars"] for row in rows), default=0),
        "mean_estimated_tokens": (
            statistics.mean(row["estimated_tokens"] for row in rows)
            if rows
            else 0.0
        ),
        "max_estimated_tokens": max(
            (row["estimated_tokens"] for row in rows),
            default=0,
        ),
        "counts_only": sum(row["counts_only"] for row in rows),
        "no_change": sum(row["no_change"] for row in rows),
        "tool_call_usage": audit_tool_calls(requests_dir),
        "per_game": per_game,
        "claim_boundary": (
            "Prompt-cost proxy from public Tufa settled frames, grouped by "
            "analysis_step. It does not prove that automatic textual diffs "
            "improve score."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--requests-dir", type=Path, default=DEFAULT_REQUESTS)
    parser.add_argument(
        "--budget-tokens",
        type=int,
        default=DEFAULT_BUDGET_TOKENS,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report(
        args.events_dir,
        requests_dir=args.requests_dir,
        budget_tokens=max(1, args.budget_tokens),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "games",
                    "turns",
                    "mean_chars",
                    "median_chars",
                    "max_chars",
                    "mean_estimated_tokens",
                    "max_estimated_tokens",
                    "counts_only",
                    "no_change",
                )
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
