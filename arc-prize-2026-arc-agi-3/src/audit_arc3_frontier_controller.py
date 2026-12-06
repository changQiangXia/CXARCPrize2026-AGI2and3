"""Audit frontier-controller guards on public pass-0 trajectories."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import effect_class, grid_digest


DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"


def _grid(event: dict[str, Any]) -> list[list[int]]:
    value = event.get("board") or event.get("grid") or []
    if not isinstance(value, list):
        return []
    return [
        [int(cell) if isinstance(cell, (int, float)) else 0 for cell in row]
        for row in value
        if isinstance(row, list)
    ]


def _action(event: dict[str, Any]) -> str:
    return str(
        event.get("action_display")
        or event.get("action_name")
        or ""
    ).strip().upper()


def _interior_hash(grid: list[list[int]], border: int = 2) -> str:
    if not grid:
        return "empty"
    cropped = [
        row[border:-border] if len(row) > border * 2 else []
        for row in grid[border:-border]
    ]
    return grid_digest(cropped)


def _phase_hash(grid: list[list[int]], border: int = 2) -> str:
    if not grid:
        return "empty"
    height, width = len(grid), len(grid[0])
    cells: list[int] = []
    for row in range(min(border, height)):
        cells.extend(grid[row])
    for row in range(max(0, height - border), height):
        cells.extend(grid[row])
    for row in grid:
        cells.extend(row[: min(border, width)])
        cells.extend(row[max(0, width - border) :])
    return hashlib.sha256(bytes(cell & 0xFF for cell in cells)).hexdigest()


def _key_consistency(
    transitions: list[dict[str, Any]],
    key_fields: tuple[str, ...],
) -> dict[str, Any]:
    grouped: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    for item in transitions:
        key = tuple(item.get(field) for field in key_fields)
        if any(value in {None, "", "empty"} for value in key):
            continue
        grouped[key].append(str(item["effect"]))
    repeated = [effects for effects in grouped.values() if len(effects) > 1]
    consistent = sum(len(set(effects)) == 1 for effects in repeated)
    observations = sum(len(effects) for effects in repeated)
    consistent_observations = sum(
        max(effects.count(name) for name in set(effects))
        for effects in repeated
    )
    return {
        "repeated_keys": len(repeated),
        "consistent_keys": consistent,
        "key_consistency": consistent / max(1, len(repeated)),
        "observations": observations,
        "consistent_observations": consistent_observations,
        "observation_consistency": (
            consistent_observations / max(1, observations)
        ),
    }


def _slope(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    return float(values[-1] - values[0]) / max(1, len(values) - 1)


def audit_file(path: Path) -> dict[str, Any]:
    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    actions = [
        event
        for event in events
        if str(event.get("type") or "").lower() == "action"
        and _action(event)
    ]
    transitions: list[dict[str, Any]] = []
    action_events: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for event in actions:
        after = _grid(event)
        before = _grid(previous) if previous is not None else []
        before_level = int(
            (previous or {}).get("level")
            or event.get("level")
            or 1
        )
        after_level = int(event.get("level") or before_level)
        observed = effect_class(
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
        transitions.append(
            {
                "action_num": int(event.get("action_num") or 0),
                "action": _action(event),
                "level": after_level,
                "before_state_hash": _interior_hash(before),
                "after_state_hash": _interior_hash(after),
                "before_full_hash": grid_digest(before),
                "before_phase_hash": _phase_hash(before),
                "action_mod_4": int(event.get("action_num") or 0) % 4,
                "action_mod_8": int(event.get("action_num") or 0) % 8,
                "action_mod_16": int(event.get("action_num") or 0) % 16,
                "action_mod_32": int(event.get("action_num") or 0) % 32,
                **observed,
            }
        )
        action_events.append(
            {
                "analysis_step": event.get("analysis_step"),
                "batch_index": event.get("batch_index"),
                "batch_size": int(event.get("batch_size") or 1),
                "effect": observed["effect"],
                "gameplay_changed": observed["gameplay_changed"],
                "level_completed": bool(event.get("level_completed")),
            }
        )
        previous = event

    unproductive = {"noop", "hud_only"}
    repeat_after_unproductive = 0
    repeat_effective = 0
    repeat_unproductive = 0
    different_after_unproductive = 0
    different_effective = 0
    different_unproductive = 0
    for index, item in enumerate(transitions[:-1]):
        if item["effect"] not in unproductive:
            continue
        following = transitions[index + 1]
        if following["action"] == item["action"]:
            repeat_after_unproductive += 1
            if following["gameplay_changed"]:
                repeat_effective += 1
            elif following["effect"] in unproductive:
                repeat_unproductive += 1
        else:
            different_after_unproductive += 1
            if following["gameplay_changed"]:
                different_effective += 1
            elif following["effect"] in unproductive:
                different_unproductive += 1

    exact: dict[tuple[str, str], list[str]] = defaultdict(list)
    for item in transitions:
        if item["before_state_hash"] != "empty":
            exact[
                (item["before_state_hash"], item["action"])
            ].append(item["effect"])
    repeated_keys = [effects for effects in exact.values() if len(effects) > 1]
    consistent_keys = sum(len(set(effects)) == 1 for effects in repeated_keys)
    exact_observations = sum(len(effects) for effects in repeated_keys)
    exact_consistent_observations = sum(
        max(effects.count(name) for name in set(effects))
        for effects in repeated_keys
    )
    key_families = {
        "interior_action": _key_consistency(
            transitions,
            ("before_state_hash", "action"),
        ),
        "full_grid_action": _key_consistency(
            transitions,
            ("before_full_hash", "action"),
        ),
        "phase_action": _key_consistency(
            transitions,
            ("before_phase_hash", "action"),
        ),
        "interior_phase_action": _key_consistency(
            transitions,
            ("before_state_hash", "before_phase_hash", "action"),
        ),
        "interior_action_mod4": _key_consistency(
            transitions,
            ("before_state_hash", "action_mod_4", "action"),
        ),
        "interior_action_mod8": _key_consistency(
            transitions,
            ("before_state_hash", "action_mod_8", "action"),
        ),
        "interior_action_mod16": _key_consistency(
            transitions,
            ("before_state_hash", "action_mod_16", "action"),
        ),
        "interior_action_mod32": _key_consistency(
            transitions,
            ("before_state_hash", "action_mod_32", "action"),
        ),
        "full_action_mod8": _key_consistency(
            transitions,
            ("before_full_hash", "action_mod_8", "action"),
        ),
        "phase_action_mod8": _key_consistency(
            transitions,
            ("before_phase_hash", "action_mod_8", "action"),
        ),
    }
    grouped_batches: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for item in action_events:
        if item["analysis_step"] is not None:
            grouped_batches[item["analysis_step"]].append(item)
    multi_batches = [
        items for items in grouped_batches.values() if len(items) > 1
    ]
    barrier_candidates = []
    for items in multi_batches:
        first_unproductive = next(
            (
                index
                for index, item in enumerate(items)
                if item["effect"] in {"noop", "hud_only"}
            ),
            None,
        )
        if first_unproductive is None or first_unproductive == len(items) - 1:
            continue
        later = items[first_unproductive + 1 :]
        barrier_candidates.append(
            {
                "actions_after": len(later),
                "later_gameplay_change": any(
                    item["gameplay_changed"] for item in later
                ),
                "later_level_completion": any(
                    item["level_completed"] for item in later
                ),
            }
        )
    return {
        "file": path.name,
        "games": 1,
        "actions": len(transitions),
        "effects": {
            name: sum(item["effect"] == name for item in transitions)
            for name in (
                "noop",
                "hud_only",
                "gameplay_change",
                "shape_change",
                "level_completed",
                "unknown",
            )
        },
        "repeat_after_unproductive": repeat_after_unproductive,
        "repeat_effective": repeat_effective,
        "repeat_unproductive": repeat_unproductive,
        "different_after_unproductive": different_after_unproductive,
        "different_effective": different_effective,
        "different_unproductive": different_unproductive,
        "exact_repeat_keys": len(repeated_keys),
        "exact_consistent_keys": consistent_keys,
        "exact_observations": exact_observations,
        "exact_consistent_observations": exact_consistent_observations,
        "key_families": key_families,
        "multi_action_batches": len(multi_batches),
        "barrier_candidate_batches": len(barrier_candidates),
        "barrier_actions_after_unproductive": sum(
            item["actions_after"] for item in barrier_candidates
        ),
        "barrier_batches_with_later_gameplay_change": sum(
            item["later_gameplay_change"] for item in barrier_candidates
        ),
        "barrier_batches_with_later_level_completion": sum(
            item["later_level_completion"] for item in barrier_candidates
        ),
        "transitions": transitions,
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def total(name: str) -> int:
        return sum(int(row.get(name) or 0) for row in rows)

    effect_totals = {
        name: sum(int(row["effects"].get(name) or 0) for row in rows)
        for name in rows[0]["effects"]
    }
    repeat = total("repeat_after_unproductive")
    different = total("different_after_unproductive")
    exact_keys = total("exact_repeat_keys")
    exact_consistent_keys = total("exact_consistent_keys")
    exact_observations = total("exact_observations")
    exact_consistent_observations = total(
        "exact_consistent_observations"
    )
    key_families = {}
    for family in rows[0]["key_families"]:
        repeated_keys = sum(
            int(row["key_families"][family]["repeated_keys"])
            for row in rows
        )
        consistent_keys = sum(
            int(row["key_families"][family]["consistent_keys"])
            for row in rows
        )
        observations = sum(
            int(row["key_families"][family]["observations"])
            for row in rows
        )
        consistent_observations = sum(
            int(row["key_families"][family]["consistent_observations"])
            for row in rows
        )
        key_families[family] = {
            "repeated_keys": repeated_keys,
            "consistent_keys": consistent_keys,
            "key_consistency": consistent_keys / max(1, repeated_keys),
            "observations": observations,
            "consistent_observations": consistent_observations,
            "observation_consistency": (
                consistent_observations / max(1, observations)
            ),
        }
    game_rates = [
        (
            int(row["repeat_unproductive"]) / int(row["repeat_after_unproductive"])
            if int(row["repeat_after_unproductive"])
            else 0.0
        )
        for row in rows
        if int(row["repeat_after_unproductive"])
    ]
    return {
        "games": len(rows),
        "actions": total("actions"),
        "effects": effect_totals,
        "unproductive_fraction": (
            (effect_totals["noop"] + effect_totals["hud_only"])
            / max(1, total("actions"))
        ),
        "repeat_after_unproductive": repeat,
        "repeat_effective": total("repeat_effective"),
        "repeat_unproductive": total("repeat_unproductive"),
        "different_after_unproductive": different,
        "different_effective": total("different_effective"),
        "different_unproductive": total("different_unproductive"),
        "repeat_effective_rate": total("repeat_effective") / max(1, repeat),
        "different_effective_rate": (
            total("different_effective") / max(1, different)
        ),
        "repeat_nonprogress_rate": (
            total("repeat_unproductive") / max(1, repeat)
        ),
        "different_nonprogress_rate": (
            total("different_unproductive") / max(1, different)
        ),
        "game_repeat_nonprogress_rate_mean": statistics.mean(game_rates)
        if game_rates
        else 0.0,
        "game_repeat_nonprogress_rate_slope": _slope(game_rates),
        "multi_action_batches": total("multi_action_batches"),
        "barrier_candidate_batches": total("barrier_candidate_batches"),
        "barrier_actions_after_unproductive": total(
            "barrier_actions_after_unproductive"
        ),
        "barrier_batches_with_later_gameplay_change": total(
            "barrier_batches_with_later_gameplay_change"
        ),
        "barrier_batches_with_later_level_completion": total(
            "barrier_batches_with_later_level_completion"
        ),
        "barrier_actions_at_risk_per_batch": (
            total("barrier_actions_after_unproductive")
            / max(1, total("barrier_candidate_batches"))
        ),
        "exact_repeat_keys": exact_keys,
        "exact_consistent_keys": exact_consistent_keys,
        "exact_key_consistency": (
            exact_consistent_keys / max(1, exact_keys)
        ),
        "exact_observation_consistency": (
            exact_consistent_observations / max(1, exact_observations)
        ),
        "key_families": key_families,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_FRONTIER_CONTROLLER_AUDIT.json",
    )
    parser.add_argument("--include-transitions", action="store_true")
    args = parser.parse_args()
    rows = [
        audit_file(path)
        for path in sorted(args.events.glob("*_p0_events.jsonl"))
    ]
    if not rows:
        raise SystemExit(f"no pass-0 event streams under {args.events}")
    summary = summarize(rows)
    if not args.include_transitions:
        for row in rows:
            row.pop("transitions", None)
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "source": str(args.events.resolve()),
        "source_hashes": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(args.events.glob("*_p0_events.jsonl"))
        },
        "summary": summary,
        "games": rows,
        "claim_boundary": (
            "Read-only public pass-0 replay. Counterfactual alternatives and "
            "hidden-test score effects are not observed."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
