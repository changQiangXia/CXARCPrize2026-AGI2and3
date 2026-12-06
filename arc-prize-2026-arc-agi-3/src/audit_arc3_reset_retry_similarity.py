"""Audit repeated plans across reset-separated attempts in archived ARC3 logs."""

from __future__ import annotations

import argparse
import difflib
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = ROOT / "remote_outputs"
DEFAULT_JSON = ROOT / "research" / "ARC3_RESET_RETRY_SIMILARITY_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_RESET_RETRY_SIMILARITY_20261031.md"


def normalize_action(value: Any) -> str:
    return " ".join(str(value or "").split()).upper()


def segment_attempts(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    initial = next((event for event in events if event.get("type") == "initial"), None)
    if initial is None:
        return []
    level = int(initial.get("level", 1) or 1)
    current = {
        "level": level,
        "actions": [],
        "start_action_num": int(initial.get("action_num", 0) or 0),
    }
    attempts = []
    pending_reset = False

    def close(reason: str, success: bool) -> None:
        nonlocal current, pending_reset
        if current["actions"]:
            attempts.append(
                {
                    **current,
                    "end_reason": reason,
                    "success": bool(success),
                }
            )
        current = {"level": level, "actions": [], "start_action_num": 0}
        pending_reset = True

    for event in events:
        if event.get("type") != "action":
            continue
        action = normalize_action(event.get("action_display"))
        event_level = int(event.get("level", level) or level)
        if action == "RESET":
            close("reset", False)
            level = event_level
            current["level"] = level
            pending_reset = False
            continue
        if pending_reset:
            level = event_level
            current = {
                "level": level,
                "actions": [],
                "start_action_num": int(event.get("action_num", 0) or 0),
            }
            pending_reset = False
        current["actions"].append(action)
        if bool(event.get("level_completed")):
            close("level_completed", True)
            level = event_level
        elif bool(event.get("game_over")):
            close("game_over", False)
            level = event_level
        else:
            level = event_level
    if current["actions"]:
        attempts.append(
            {
                **current,
                "end_reason": "log_end",
                "success": False,
            }
        )
    return attempts


def prefix_length(left: list[str], right: list[str]) -> int:
    count = 0
    for first, second in zip(left, right, strict=False):
        if first != second:
            break
        count += 1
    return count


def attempt_pair(previous: dict[str, Any], following: dict[str, Any]) -> dict[str, Any]:
    left = list(previous["actions"])
    right = list(following["actions"])
    ratio = (
        difflib.SequenceMatcher(a=left, b=right, autojunk=False).ratio()
        if left or right
        else 1.0
    )
    return {
        "previous_length": len(left),
        "following_length": len(right),
        "first_action_same": bool(
            left and right and left[0] == right[0]
        ),
        "common_prefix": prefix_length(left, right),
        "sequence_similarity": ratio,
        "previous_end_reason": previous["end_reason"],
        "following_success": following["success"],
        "following_end_reason": following["end_reason"],
    }


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {
            "pairs": 0,
            "following_success_rate": None,
            "first_action_same_rate": None,
            "prefix_at_least_3_rate": None,
            "similarity_at_least_0_7_rate": None,
        }
    return {
        "pairs": len(rows),
        "following_success_rate": statistics.mean(
            row["following_success"] for row in rows
        ),
        "first_action_same_rate": statistics.mean(
            row["first_action_same"] for row in rows
        ),
        "prefix_at_least_3_rate": statistics.mean(
            row["common_prefix"] >= 3 for row in rows
        ),
        "similarity_at_least_0_7_rate": statistics.mean(
            row["sequence_similarity"] >= 0.7 for row in rows
        ),
        "mean_common_prefix": statistics.mean(
            row["common_prefix"] for row in rows
        ),
        "median_sequence_similarity": statistics.median(
            row["sequence_similarity"] for row in rows
        ),
    }


def _event_file(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_report(events_root: Path) -> dict[str, Any]:
    paths = sorted(events_root.glob("*/artifacts/*_p0_events.jsonl"))
    pair_rows = []
    attempts_by_file = {}
    for path in paths:
        events = _event_file(path)
        attempts = segment_attempts(events)
        attempts_by_file[str(path.relative_to(ROOT))] = len(attempts)
        for previous, following in zip(attempts, attempts[1:], strict=False):
            if previous["level"] != following["level"]:
                continue
            if previous["end_reason"] not in {"reset", "game_over"}:
                continue
            row = {
                "file": str(path.relative_to(ROOT)),
                "game": path.name.split("-")[0],
                "level": int(previous["level"]),
                **attempt_pair(previous, following),
            }
            pair_rows.append(row)
    overall = _summary(pair_rows)
    by_game = defaultdict(list)
    for row in pair_rows:
        by_game[row["game"]].append(row)
    first_same = [
        row for row in pair_rows if row["first_action_same"]
    ]
    first_changed = [
        row for row in pair_rows if not row["first_action_same"]
    ]
    high_similarity = [
        row
        for row in pair_rows
        if row["common_prefix"] >= 3 or row["sequence_similarity"] >= 0.7
    ]
    low_similarity = [
        row
        for row in pair_rows
        if row["common_prefix"] < 3 and row["sequence_similarity"] < 0.7
    ]
    failed_to_success = [
        row for row in pair_rows if row["following_success"]
    ]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "events_root": str(events_root.resolve()),
            "event_files": len(paths),
            "attempts": sum(attempts_by_file.values()),
        },
        "summary": overall,
        "cohorts": {
            "first_action_same": _summary(first_same),
            "first_action_changed": _summary(first_changed),
            "high_similarity": _summary(high_similarity),
            "low_similarity": _summary(low_similarity),
            "following_success": _summary(failed_to_success),
        },
        "by_game": {
            game: _summary(rows)
            for game, rows in sorted(by_game.items())
        },
        "examples": {
            "high_similarity_success": [
                row
                for row in pair_rows
                if row["following_success"]
                and (
                    row["common_prefix"] >= 3
                    or row["sequence_similarity"] >= 0.7
                )
            ][:30],
            "high_similarity_failure": [
                row
                for row in pair_rows
                if not row["following_success"]
                and (
                    row["common_prefix"] >= 3
                    or row["sequence_similarity"] >= 0.7
                )
            ][:30],
        },
        "claim_boundary": (
            "Archive-level observational audit across heterogeneous public runs. "
            "Attempts are not independent and similarity does not establish "
            "causality or authorize a reset policy."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    cohorts = report["cohorts"]
    lines = [
        "# ARC3 Reset-Retry Similarity Audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Scope",
        "",
        f"- Event files: `{report['source']['event_files']}`",
        f"- Attempts: `{report['source']['attempts']}`",
        f"- Same-level reset-separated pairs: `{summary['pairs']}`",
        "",
        "## Overall",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Following-attempt success | {summary['following_success_rate']:.4f} |",
        f"| Same first action | {summary['first_action_same_rate']:.4f} |",
        f"| Common prefix >= 3 | {summary['prefix_at_least_3_rate']:.4f} |",
        f"| Sequence similarity >= 0.7 | "
        f"{summary['similarity_at_least_0_7_rate']:.4f} |",
        f"| Mean common prefix | {summary['mean_common_prefix']:.3f} |",
        "",
        "## Cohorts",
        "",
        "| Cohort | Pairs | Following success |",
        "|---|---:|---:|",
    ]
    for name in (
        "first_action_same",
        "first_action_changed",
        "high_similarity",
        "low_similarity",
    ):
        row = cohorts[name]
        lines.append(
            f"| `{name}` | {row['pairs']} | "
            f"{row['following_success_rate']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation boundary",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-root", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args.events_root)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "source": report["source"],
                "summary": report["summary"],
                "cohorts": report["cohorts"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
