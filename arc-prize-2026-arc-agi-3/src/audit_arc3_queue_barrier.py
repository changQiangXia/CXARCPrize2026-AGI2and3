"""Compare prediction-queue barrier policies on public action batches."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import effect_class


DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
UNPRODUCTIVE = {"noop", "hud_only"}


def _grid(event: dict[str, Any]) -> list[list[int]]:
    value = event.get("board") or []
    if not isinstance(value, list):
        return []
    return [
        [int(cell) if isinstance(cell, (int, float)) else 0 for cell in row]
        for row in value
        if isinstance(row, list)
    ]


def _batches(path: Path) -> list[list[dict[str, Any]]]:
    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    actions = [
        event
        for event in events
        if str(event.get("type") or "").lower() == "action"
    ]
    grouped: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    previous: dict[str, Any] | None = None
    for event in actions:
        before = _grid(previous) if previous is not None else []
        after = _grid(event)
        before_level = int(
            (previous or {}).get("level")
            or event.get("level")
            or 1
        )
        after_level = int(event.get("level") or before_level)
        effect = effect_class(
            before,
            after,
            level_before=before_level,
            level_after=after_level,
            result={
                "board_changed": event.get("board_changed"),
                "gameplay_changed": event.get("gameplay_changed"),
                "level_completed": event.get("level_completed"),
            },
        )
        grouped[event.get("analysis_step")].append(
            {
                "effect": effect["effect"],
                "gameplay_changed": effect["gameplay_changed"],
                "level_completed": bool(event.get("level_completed")),
                "action": str(
                    event.get("action_display")
                    or event.get("action_name")
                    or ""
                ),
            }
        )
        previous = event
    return [
        items
        for step, items in grouped.items()
        if step is not None and len(items) > 1
    ]


def _first_index(
    items: list[dict[str, Any]],
    predicate: Any,
) -> int | None:
    return next(
        (
            index
            for index, item in enumerate(items)
            if predicate(index, item)
        ),
        None,
    )


def _trigger_index(policy: str, items: list[dict[str, Any]]) -> int | None:
    if policy == "immediate_any":
        return _first_index(
            items,
            lambda _index, item: item["effect"] in UNPRODUCTIVE,
        )
    if policy == "immediate_noop":
        return _first_index(
            items,
            lambda _index, item: item["effect"] == "noop",
        )
    if policy == "immediate_hud":
        return _first_index(
            items,
            lambda _index, item: item["effect"] == "hud_only",
        )
    if policy == "consecutive_two":
        return _first_index(
            items,
            lambda index, item: (
                index > 0
                and items[index - 1]["effect"] in UNPRODUCTIVE
                and item["effect"] in UNPRODUCTIVE
            ),
        )
    if policy == "two_total":
        seen = 0
        for index, item in enumerate(items):
            if item["effect"] in UNPRODUCTIVE:
                seen += 1
                if seen >= 2:
                    return index
        return None
    if policy == "two_total_recovery":
        seen = 0
        for index, item in enumerate(items):
            if item["effect"] in UNPRODUCTIVE:
                seen += 1
                if seen >= 2 and index + 1 < len(items):
                    return index
            elif item["gameplay_changed"]:
                seen = 0
        return None
    if policy == "hud_immediate_or_consecutive_two":
        for index, item in enumerate(items):
            if item["effect"] == "hud_only":
                return index
            if (
                index > 0
                and items[index - 1]["effect"] in UNPRODUCTIVE
                and item["effect"] in UNPRODUCTIVE
            ):
                return index
        return None
    if policy == "hud_immediate_or_two_total":
        seen = 0
        for index, item in enumerate(items):
            if item["effect"] == "hud_only":
                return index
            if item["effect"] in UNPRODUCTIVE:
                seen += 1
                if seen >= 2:
                    return index
        return None
    raise ValueError(f"unknown policy: {policy}")


POLICIES = (
    "immediate_any",
    "immediate_noop",
    "immediate_hud",
    "consecutive_two",
    "two_total",
    "two_total_recovery",
    "hud_immediate_or_consecutive_two",
    "hud_immediate_or_two_total",
)


def audit(events_dir: Path) -> dict[str, Any]:
    policy_rows = {
        policy: {
            "triggered_batches": 0,
            "actions_after_trigger": 0,
            "batches_with_saved_gameplay_change": 0,
            "batches_with_saved_level_completion": 0,
            "saved_level_completions": 0,
            "by_game": defaultdict(
                lambda: {
                    "triggered_batches": 0,
                    "actions_after_trigger": 0,
                    "batches_with_saved_level_completion": 0,
                }
            ),
        }
        for policy in POLICIES
    }
    total_batches = 0
    game_hashes = {}
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        game = path.name.split("-", 1)[0]
        game_hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        batches = _batches(path)
        total_batches += len(batches)
        for items in batches:
            for policy in POLICIES:
                trigger = _trigger_index(policy, items)
                if trigger is None or trigger >= len(items) - 1:
                    continue
                later = items[trigger + 1 :]
                row = policy_rows[policy]
                game_row = row["by_game"][game]
                row["triggered_batches"] += 1
                game_row["triggered_batches"] += 1
                row["actions_after_trigger"] += len(later)
                game_row["actions_after_trigger"] += len(later)
                if any(item["gameplay_changed"] for item in later):
                    row["batches_with_saved_gameplay_change"] += 1
                completions = sum(item["level_completed"] for item in later)
                if completions:
                    row["batches_with_saved_level_completion"] += 1
                    game_row["batches_with_saved_level_completion"] += 1
                    row["saved_level_completions"] += completions
    for row in policy_rows.values():
        row["by_game"] = dict(row["by_game"])
    immediate_saved = policy_rows["immediate_any"]["actions_after_trigger"]
    for policy, row in policy_rows.items():
        row["action_reduction_vs_immediate"] = (
            immediate_saved - row["actions_after_trigger"]
        )
        row["avoids_all_saved_completions_vs_immediate"] = (
            row["saved_level_completions"] == 0
        )
    eligible = [
        (policy, row)
        for policy, row in policy_rows.items()
        if row["saved_level_completions"] == 0
    ]
    eligible.sort(
        key=lambda item: item[1]["actions_after_trigger"],
    )
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "source": str(events_dir.resolve()),
        "source_hashes": game_hashes,
        "multi_action_batches": total_batches,
        "policies": policy_rows,
        "recommended_policy": (
            eligible[0][0] if eligible else "immediate_any"
        ),
        "claim_boundary": (
            "Observed batch replay only. A barrier changes future model "
            "planning, so saved actions and lost completion opportunities are "
            "counterfactual risk indicators, not measured RHAE."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_QUEUE_BARRIER_POLICY_AUDIT.json",
    )
    args = parser.parse_args()
    report = audit(args.events)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "multi_action_batches": report["multi_action_batches"],
                "recommended_policy": report["recommended_policy"],
                "policies": {
                    name: {
                        key: value
                        for key, value in row.items()
                        if key != "by_game"
                    }
                    for name, row in report["policies"].items()
                },
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
