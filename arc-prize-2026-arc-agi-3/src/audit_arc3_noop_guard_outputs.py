"""Audit exact-state no-op guard activation from per-game request logs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STOP_REASON_RE = re.compile(
    r"[\"']stop_reason[\"']\s*:\s*[\"']([^\"']+)[\"']"
)
BLOCKED_ACTION_RE = re.compile(
    r"[\"']blocked_action[\"']\s*:\s*[\"']([^\"']+)[\"']"
)
ACTION_DISPLAY_RE = re.compile(
    r"[\"']action_display[\"']\s*:\s*[\"']([^\"']+)[\"']"
)
EXECUTED_TRUE_RE = re.compile(
    r"[\"']executed[\"']\s*:\s*True"
)


def _canonical_action(value: str) -> str:
    return re.sub(r"\s+", "", value or "").upper()


def _tool_text(message: dict[str, Any]) -> str:
    return json.dumps(message, ensure_ascii=False)


def _message_event_key(
    message: dict[str, Any],
    *,
    kind: str,
    occurrence: int,
    action: str = "",
) -> str:
    tool_call_id = str(message.get("tool_call_id") or "").strip()
    if tool_call_id:
        return f"{kind}:{tool_call_id}:{occurrence}"
    digest = hashlib.sha256(
        json.dumps(
            message,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return f"{kind}:{digest}:{occurrence}:{_canonical_action(action)}"


def _parse_request_file(path: Path) -> dict[str, Any]:
    parse_errors = 0
    request_lines = 0
    max_messages = 0
    refusals_by_key: dict[str, dict[str, Any]] = {}
    actions_by_key: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            request_lines += 1
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                parse_errors += 1
                continue
            if not isinstance(payload, dict):
                continue
            messages = payload.get("messages") or []
            if not isinstance(messages, list):
                continue
            max_messages = max(max_messages, len(messages))
            local_actions: list[dict[str, Any]] = []
            local_refusals: list[dict[str, Any]] = []
            for message_index, message in enumerate(messages):
                if not isinstance(message, dict):
                    continue
                if message.get("role") not in {"tool", "user"}:
                    continue
                text = _tool_text(message)
                executed = bool(EXECUTED_TRUE_RE.findall(text))
                actions = (
                    ACTION_DISPLAY_RE.findall(text) if executed else []
                )
                for occurrence, action in enumerate(actions):
                    key = _message_event_key(
                        message,
                        kind="action",
                        occurrence=occurrence,
                        action=action,
                    )
                    action_event = {
                        "key": key,
                        "message_index": message_index,
                        "first_seen_line": line_number,
                        "action": action,
                        "canonical_action": _canonical_action(action),
                    }
                    actions_by_key.setdefault(key, action_event)
                    local_actions.append(action_event)

                reasons = [
                    reason
                    for reason in STOP_REASON_RE.findall(text)
                    if reason == "known_noop"
                ]
                blocked_actions = BLOCKED_ACTION_RE.findall(text)
                for occurrence, _reason in enumerate(reasons):
                    blocked = (
                        blocked_actions[occurrence]
                        if occurrence < len(blocked_actions)
                        else None
                    )
                    key = _message_event_key(
                        message,
                        kind="refusal",
                        occurrence=occurrence,
                        action=blocked or "",
                    )
                    refusal = {
                        "key": key,
                        "message_index": message_index,
                        "first_seen_line": line_number,
                        "blocked_action": blocked,
                        "canonical_blocked_action": (
                            _canonical_action(blocked) if blocked else None
                        ),
                    }
                    local_refusals.append(refusal)

            for refusal in local_refusals:
                later = [
                    action
                    for action in local_actions
                    if action["message_index"] > refusal["message_index"]
                ]
                first = later[0] if later else None
                refusal["next_executed_action"] = (
                    first["action"] if first else None
                )
                refusal["immediate_override"] = bool(
                    first
                    and refusal["canonical_blocked_action"]
                    and first["canonical_action"]
                    == refusal["canonical_blocked_action"]
                )
                refusal["redirected"] = bool(
                    first and not refusal["immediate_override"]
                )
                refusal["unresolved"] = first is None
                existing = refusals_by_key.get(refusal["key"])
                if (
                    existing is None
                    or (
                        existing.get("unresolved")
                        and not refusal.get("unresolved")
                    )
                ):
                    refusals_by_key[refusal["key"]] = refusal

    refusals = sorted(
        refusals_by_key.values(),
        key=lambda item: (
            item["first_seen_line"],
            item["message_index"],
        ),
    )
    executed_actions = sorted(
        actions_by_key.values(),
        key=lambda item: (
            item["first_seen_line"],
            item["message_index"],
        ),
    )
    for refusal in refusals:
        refusal.pop("key", None)
    for action in executed_actions:
        action.pop("key", None)

    return {
        "file": str(path),
        "request_lines": request_lines,
        "parse_errors": parse_errors,
        "messages": max_messages,
        "refusals": refusals,
        "executed_actions": len(executed_actions),
    }


def audit_run(
    run_dir: Path,
    *,
    expected_noop_repeat_guard: str = "1",
    expected_games: list[str] | None = None,
) -> dict[str, Any]:
    files = sorted(run_dir.glob("*_requests.jsonl"))
    details = [_parse_request_file(path) for path in files]
    refusal_count = sum(len(item["refusals"]) for item in details)
    override_count = sum(
        int(refusal["immediate_override"])
        for item in details
        for refusal in item["refusals"]
    )
    redirected_count = sum(
        int(refusal["redirected"])
        for item in details
        for refusal in item["refusals"]
    )
    unresolved_count = sum(
        int(refusal["unresolved"])
        for item in details
        for refusal in item["refusals"]
    )
    parsed_blocked_actions = sum(
        int(bool(refusal["blocked_action"]))
        for item in details
        for refusal in item["refusals"]
    )
    observed_games = {
        path.name.split("-", 1)[0] for path in files
    }
    expected_short = {
        game.split("-", 1)[0] for game in (expected_games or [])
    }
    missing_games = sorted(expected_short - observed_games)

    guard_enabled = expected_noop_repeat_guard == "1"
    checks = {
        "request_logs_found": bool(files),
        "request_logs_parsed": all(
            item["messages"] > 0 and item["parse_errors"] == 0
            for item in details
        ),
        "expected_games_covered": (
            not expected_short or not missing_games
        ),
        "refusals_absent_when_guard_disabled": (
            guard_enabled or refusal_count == 0
        ),
        "blocked_actions_parsed": (
            parsed_blocked_actions == refusal_count
        ),
        "override_count_bounded": override_count <= refusal_count,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "expected_noop_repeat_guard": expected_noop_repeat_guard,
        "request_files": len(files),
        "expected_games": sorted(expected_short),
        "missing_games": missing_games,
        "refusal_events": refusal_count,
        "immediate_overrides": override_count,
        "redirected_after_refusal": redirected_count,
        "unresolved_refusals": unresolved_count,
        "activated": refusal_count > 0,
        "inert_on_observed_run": guard_enabled and refusal_count == 0,
        "checks": checks,
        "ok": all(checks.values()),
        "games": details,
        "claim_boundary": (
            "Transcript-derived activation audit only. Zero refusals does not "
            "prove the guard is beneficial or that no no-op opportunities existed."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument(
        "--expected-noop-repeat-guard",
        choices=("0", "1"),
        default="1",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit_run(
        args.run_dir.resolve(),
        expected_noop_repeat_guard=args.expected_noop_repeat_guard,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
