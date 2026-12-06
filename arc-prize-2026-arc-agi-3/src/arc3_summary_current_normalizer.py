"""Deterministically repair CURRENT metadata in an ARC3 rolling summary."""

from __future__ import annotations

import re
from typing import Any


CURRENT_LINE = re.compile(
    r"(?im)^(\s*[-*]?\s*CURRENT:\s*)(.*)$",
)
STATUS_ASSIGNMENT = re.compile(r"(?i)\bstatus\s*=\s*[A-Z_]+(?:\s*\([^)]*\))?")
SAME_PROGRESS = re.compile(
    r"(?i)\b(?:level[- ]progress|progress)\s*[:=]?\s*"
    r"(?:completed|successful|success|advanced)\b"
)
ADVANCED_NEGATION = re.compile(
    r"(?i)\b(?:still on the same level|level not completed|not completed)\b"
)


def summary_status(summary: dict[str, Any] | None) -> str | None:
    if not isinstance(summary, dict) or summary.get("stale"):
        return None
    if summary.get("run_complete"):
        return "GAME_WON"
    if summary.get("level_transition") or summary.get("level_completed"):
        return "LEVEL_ADVANCED"
    if summary.get("game_over"):
        return "LEVEL_RESET"
    try:
        executed = int(summary.get("executed_count") or 0)
    except (TypeError, ValueError):
        executed = 0
    if executed:
        return "SAME_LEVEL"
    return "UNKNOWN"


def current_header(summary: dict[str, Any] | None) -> str | None:
    if not isinstance(summary, dict) or summary.get("stale"):
        return None
    level = summary.get("level")
    step = summary.get("end_action_num", summary.get("action_num"))
    status = summary_status(summary)
    if level is None or step is None or status is None:
        return None
    try:
        level = int(level)
        step = int(step)
    except (TypeError, ValueError):
        return None
    actions = summary.get("executed_actions")
    last = "unknown"
    if isinstance(actions, list) and actions:
        last = str(actions[-1])
    return (
        f"CURRENT: level {level}, step {step}, "
        f"status={status}, last={last}."
    )


def normalize_current_line(
    text: str,
    summary: dict[str, Any] | None,
) -> str:
    """Repair only deterministic current-state metadata.

    The model's non-status details are retained. If CURRENT is absent, a
    deterministic header is prepended; if present, missing level/step fields
    and contradictory progress wording are repaired in place.
    """

    if not isinstance(text, str) or not text:
        return text
    header = current_header(summary)
    if header is None:
        return text
    try:
        level = int(summary["level"])
        step = int(
            summary.get("end_action_num", summary.get("action_num"))
        )
    except (KeyError, TypeError, ValueError):
        return text
    status = summary_status(summary)
    assert status is not None
    match = CURRENT_LINE.search(text)
    if match is None:
        return f"{header}\n{text}"
    line = match.group(2).strip()
    if status == "LEVEL_ADVANCED":
        line = ADVANCED_NEGATION.sub("status=LEVEL_ADVANCED", line)
    elif status == "SAME_LEVEL":
        line = SAME_PROGRESS.sub(f"status={status}", line)
    line = STATUS_ASSIGNMENT.sub(f"status={status}", line)
    prefixes = []
    if not re.search(rf"\blevel\s*[:=]?\s*{level}\b", line, re.I):
        prefixes.append(f"level {level}")
    if not re.search(rf"\bstep\s*[:=]?\s*{step}\b", line, re.I):
        prefixes.append(f"step {step}")
    if not re.search(rf"\bstatus\s*=\s*{re.escape(status)}\b", line, re.I):
        prefixes.append(f"status={status}")
    if prefixes:
        line = "; ".join(prefixes) + "; " + line
    return text[: match.start(2)] + line + text[match.end(2) :]
