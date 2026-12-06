"""Audit terminal failure modes in the completed safe-arbiter v3 dev run."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from src.arc3_hypothesis_probe import summarize_action_pattern


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = (
    ROOT / "remote_outputs" / "arc3_safe_arbiter_dev_v3_complete"
)
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_DEV_V3_FAILURES_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_DEV_V3_FAILURES_20261031.md"
)


def classify_terminal(transcript: str) -> str:
    text = str(transcript or "").lower()
    if "request_timeout" in text or "request timed out" in text:
        return "request_timeout"
    if "stop_requested" in text:
        return "stop_requested"
    if "step_executed: true" in text:
        return "normal_turn_at_budget_end"
    if "step_executed: false" in text:
        return "no_action_at_budget_end"
    return "unknown"


def _load_events(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return (
        [row for row in rows if row.get("type") == "action"],
        [row for row in rows if row.get("type") == "analysis"],
    )


def _level_rows(
    actions: list[dict[str, Any]],
    counts: list[int],
) -> list[dict[str, Any]]:
    output = []
    position = 0
    for level, raw_count in enumerate(counts, start=1):
        count = int(raw_count)
        if count <= 0:
            continue
        chunk = actions[position : position + count]
        if len(chunk) != count:
            raise ValueError(
                f"level {level}: expected {count} actions, found {len(chunk)}"
            )
        position += count
        patterns = [
            str(row.get("action_display") or "")
            for row in chunk
        ]
        boards = [
            str(row.get("board_ascii") or "")
            for row in chunk
        ]
        pattern = summarize_action_pattern(
            patterns,
            window=32,
            max_entropy=0.45,
            min_bigram_repeat=0.70,
        )
        output.append(
            {
                "level": level,
                "actions": count,
                "noop_fraction": (
                    sum(row.get("board_changed") is False for row in chunk)
                    / count
                ),
                "recent_unique_board_fraction": (
                    len(set(boards[-32:])) / min(32, count)
                ),
                "normalized_entropy": pattern["normalized_entropy"],
                "bigram_repeat_fraction": pattern[
                    "bigram_repeat_fraction"
                ],
                "stagnant": pattern["stagnant"],
                "action_counts": dict(Counter(patterns)),
                "last_actions": patterns[-8:],
            }
        )
    return output


def audit(run_dir: Path = DEFAULT_RUN) -> dict[str, Any]:
    benchmark = json.loads(
        (run_dir / "benchmark.json").read_text(encoding="utf-8")
    )
    games = []
    for run in benchmark["game_runs"]:
        game = str(run["game_id"])
        short = game[:4]
        event_path = run_dir / "artifacts" / f"{game}_p0_events.jsonl"
        actions, analyses = _load_events(event_path)
        last_transcript = (
            str(analyses[-1].get("transcript") or "")
            if analyses
            else ""
        )
        wallclock = float(
            (run.get("history") or [{}])[-1].get("wallclock_seconds")
            or 0.0
        )
        level_rows = _level_rows(
            actions,
            list(run.get("actions_per_level") or []),
        )
        last_level = level_rows[-1] if level_rows else None
        games.append(
            {
                "game": short,
                "state": run.get("state"),
                "levels_completed": int(run.get("levels_completed") or 0),
                "total_levels": int(run.get("number_of_levels") or 0),
                "score": float(run.get("final_score") or 0.0),
                "actions": len(actions),
                "analyses": len(analyses),
                "wallclock_seconds": wallclock,
                "time_cap_fraction": wallclock / 2700.0,
                "terminal_class": classify_terminal(last_transcript),
                "last_analysis_step_executed": (
                    "step_executed: True" in last_transcript
                ),
                "last_level": last_level,
                "levels": level_rows,
                "near_time_cap": wallclock >= 2400.0,
            }
        )
    games.sort(key=lambda item: item["game"])
    terminal_counts = Counter(
        row["terminal_class"] for row in games
    )
    incomplete = [
        row for row in games
        if row["state"] != "won"
    ]
    return {
        "schema_version": 1,
        "run_dir": str(run_dir),
        "games": games,
        "summary": {
            "games": len(games),
            "wins": sum(row["state"] == "won" for row in games),
            "near_time_cap": sum(row["near_time_cap"] for row in games),
            "terminal_classes": dict(terminal_counts),
            "incomplete_games": [row["game"] for row in incomplete],
            "incomplete_actions": sum(
                row["actions"] for row in incomplete
            ),
            "incomplete_last_level_stagnant": sum(
                bool(row["last_level"] and row["last_level"]["stagnant"])
                for row in incomplete
            ),
        },
        "claim_boundary": (
            "Terminal labels come from the last recorded analyzer transcript. "
            "They distinguish serving timeouts from normal actions at the "
            "45-minute budget boundary, but do not prove that a retry would "
            "complete the level."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Safe-Arbiter Dev v3 Failure Audit",
        "",
        f"- Games: `{summary['games']}`",
        f"- Wins: `{summary['wins']}`",
        f"- Games near 45-minute cap: `{summary['near_time_cap']}`",
        f"- Incomplete games: `{', '.join(summary['incomplete_games'])}`",
        f"- Incomplete last levels with adaptive stagnant gate: "
        f"`{summary['incomplete_last_level_stagnant']}`",
        "",
        "## Terminal classes",
        "",
        "| Class | Games |",
        "|---|---:|",
    ]
    for name, count in sorted(summary["terminal_classes"].items()):
        lines.append(f"| `{name}` | {count} |")
    lines.extend(
        [
            "",
            "## Per-game",
            "",
            "| Game | State | Levels | Actions | Wallclock | Cap fraction | "
            "Terminal class | Last-level actions | Stagnant |",
            "|---|---|---:|---:|---:|---:|---|---:|---|",
        ]
    )
    for row in report["games"]:
        last_level = row["last_level"] or {}
        lines.append(
            f"| `{row['game']}` | `{row['state']}` | "
            f"{row['levels_completed']}/{row['total_levels']} | "
            f"{row['actions']} | {row['wallclock_seconds']:.1f}s | "
            f"{row['time_cap_fraction']:.3f} | `{row['terminal_class']}` | "
            f"{last_level.get('actions', 0)} | "
            f"{str(bool(last_level.get('stagnant'))).lower()} |"
        )
    lines.extend(
        [
            "",
            "The terminal transcript identifies request timeouts on `r11l`, "
            "`re86`, and `vc33`; several other incomplete games ended at the "
            "normal 45-minute boundary. This shifts the next intervention "
            "priority toward serving latency and context/tool-output pressure, "
            "not another long-stall prompt that adds tokens.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit(args.run_dir)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
