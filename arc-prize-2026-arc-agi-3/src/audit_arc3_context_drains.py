"""Audit context drains and model-authored note headings in ARC3 traces."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TRANSCRIPTS = (
    ROOT / "remote_outputs" / "memory_candidate_dev_v3_retry" / "transcripts"
)
DEFAULT_VERIFICATION = (
    ROOT / "research" / "ARC3_MEMORY_DEV_V3_VERIFICATION.json"
)
NOTE_HEADINGS = (
    "World model:",
    "Goal model:",
    "Action model:",
    "Recent findings:",
    "Open questions:",
    "Plan:",
    "Cross-level notes:",
)


def transcript_blocks(text: str) -> list[str]:
    parts = re.split(r"(?=\n--- analysis_step=)", text)
    return [part for part in parts if part.startswith("\n--- analysis_step=")]


def model_output_text(block: str) -> str:
    sections = []
    for label in ("THINKING", "ASSISTANT", "ROLLING SUMMARY"):
        marker = f"[{label}]"
        if marker not in block:
            continue
        tail = block.split(marker, 1)[1]
        stop_positions = [
            position
            for stop in (
                "\n\n[TOOL CALL:",
                "\n\n[TOOL RESULT:",
                "\n\n[ANALYZER STATUS]",
                "\n\n--- analysis_step=",
            )
            if (position := tail.find(stop)) >= 0
        ]
        if stop_positions:
            tail = tail[: min(stop_positions)]
        sections.append(tail)
    return "\n".join(sections)


def audit_transcripts(
    transcripts_dir: Path,
    verification_path: Path | None = None,
) -> dict[str, Any]:
    games = []
    totals = Counter()
    heading_totals = Counter({heading: 0 for heading in NOTE_HEADINGS})
    for path in sorted(transcripts_dir.glob("*.txt")):
        text = path.read_text(encoding="utf-8", errors="replace")
        blocks = transcript_blocks(text)
        history: list[int | None] = []
        metadata: list[dict[str, Any]] = []
        headings = Counter()
        for block in blocks:
            match = re.search(
                r"analysis_step=(\d+) \| action=(\d+)",
                block,
            )
            history_match = re.search(
                r"history_messages: (\d+)",
                block,
            )
            level_match = re.search(
                r"Current state: step \d+, level (\d+)",
                block,
            )
            history_value = (
                int(history_match.group(1)) if history_match else None
            )
            history.append(history_value)
            metadata.append(
                {
                    "analysis_step": int(match.group(1)) if match else None,
                    "action": int(match.group(2)) if match else None,
                    "level": int(level_match.group(1))
                    if level_match
                    else None,
                    "history_messages": history_value,
                }
            )
            output = model_output_text(block)
            for heading in NOTE_HEADINGS:
                headings[heading] += output.count(heading)
        drains = []
        for index in range(1, len(history)):
            before = history[index - 1]
            after = history[index]
            if before is None or after is None or after >= before:
                continue
            drains.append(
                {
                    **metadata[index],
                    "history_before": before,
                    "history_after": after,
                }
            )
        game_id = path.name.split("-", 1)[0]
        games.append(
            {
                "game_id": game_id,
                "turns": len(blocks),
                "drains": drains,
                "model_note_headings": dict(headings),
            }
        )
        totals["games"] += 1
        totals["turns"] += len(blocks)
        totals["drains"] += len(drains)
        totals["games_with_drain"] += int(bool(drains))
        heading_totals.update(headings)
    verification = {}
    if verification_path is not None and verification_path.is_file():
        payload = json.loads(
            verification_path.read_text(encoding="utf-8")
        )
        markers = payload.get("marker_counts", {})
        verification = {
            "rule_requests": int(markers.get("asked", 0) or 0),
            "rules_captured": int(markers.get("rule_captured", 0) or 0),
        }
        verification["capture_rate"] = (
            verification["rules_captured"]
            / verification["rule_requests"]
            if verification["rule_requests"]
            else 0.0
        )
    return {
        "transcripts_dir": str(transcripts_dir),
        "summary": dict(totals),
        "model_note_headings": dict(heading_totals),
        "explicit_label_compliance": verification,
        "games": games,
        "conclusion": (
            "Context drains are frequent enough to exercise the probe path. "
            "The model does not consistently emit named goal/world-model "
            "headings, so the candidate must enforce the one-action contract "
            "and must not depend on a required text schema."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Context-Drain and Note Audit",
        "",
        f"- Games: `{report['summary']['games']}`",
        f"- Turns: `{report['summary']['turns']}`",
        f"- Drains: `{report['summary']['drains']}`",
        f"- Games with a drain: "
        f"`{report['summary']['games_with_drain']}`",
        "",
        "## Model-authored headings",
        "",
        "| Heading | Occurrences |",
        "|---|---:|",
    ]
    compliance = report.get("explicit_label_compliance") or {}
    if compliance:
        lines.extend(
            [
                "",
                "## Explicit label compliance precedent",
                "",
                f"- Solver rule requests: `{compliance['rule_requests']}`",
                f"- Solver rules captured: `{compliance['rules_captured']}`",
                f"- Capture rate: `{compliance['capture_rate']:.3f}`",
            ]
        )
    for heading, count in report["model_note_headings"].items():
        lines.append(f"| `{heading}` | {count} |")
    lines.extend(
        [
            "",
            "## Drains by game",
            "",
            "| Game | Turns | Drains | Steps | History transitions |",
            "|---|---:|---:|---|---|",
        ]
    )
    for game in report["games"]:
        steps = ", ".join(
            str(item["analysis_step"]) for item in game["drains"]
        )
        transitions = ", ".join(
            f"{item['history_before']}->{item['history_after']}"
            for item in game["drains"]
        )
        lines.append(
            f"| {game['game_id']} | {game['turns']} | "
            f"{len(game['drains'])} | {steps or '-'} | "
            f"{transitions or '-'} |"
        )
    lines.extend(["", report["conclusion"], ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--transcripts",
        type=Path,
        default=DEFAULT_TRANSCRIPTS,
    )
    parser.add_argument(
        "--verification",
        type=Path,
        default=DEFAULT_VERIFICATION,
    )
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-markdown", type=Path)
    args = parser.parse_args()
    report = audit_transcripts(args.transcripts, args.verification)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(rendered, encoding="utf-8")
    if args.output_markdown:
        args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
        args.output_markdown.write_text(
            render_markdown(report),
            encoding="utf-8",
        )
    print(rendered, end="")


if __name__ == "__main__":
    main()
