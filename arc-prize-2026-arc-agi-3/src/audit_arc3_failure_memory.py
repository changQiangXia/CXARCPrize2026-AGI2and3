"""Audit phase-aware repeated-failure memory on public ARC3 trajectories."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from src.arc3_episodic_controller import effect_class
from src.arc3_runtime_postprocess import action_signature, interior_state_key


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS_DIR = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_FAILURE_MEMORY_AUDIT.json"
FAILURE_EFFECTS = {"noop", "hud_only"}
SUCCESS_EFFECTS = {"gameplay_change", "level_completed"}


def transition_key(
    record: dict[str, Any],
    *,
    context_window: int = 0,
    phase_period: int | None = None,
) -> tuple[Any, ...]:
    if phase_period:
        phase: Any = int(record["level_step"]) % int(phase_period)
    elif context_window:
        phase = tuple(record["history"][-context_window:])
    else:
        phase = ()
    return (
        record.get("scope", record["game"]),
        int(record["level"]),
        record["state"],
        record["action"],
        phase,
    )


def summarize_policy(
    records: Sequence[dict[str, Any]],
    *,
    context_window: int = 0,
    phase_period: int | None = None,
) -> dict[str, Any]:
    groups: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    group_games: dict[tuple[Any, ...], str] = {}
    for record in records:
        key = transition_key(
            record,
            context_window=context_window,
            phase_period=phase_period,
        )
        groups[key].append(str(record["effect"]))
        group_games[key] = str(record["game"])

    repeated_groups = [
        effects
        for effects in groups.values()
        if len(effects) > 1
        and any(effect in FAILURE_EFFECTS for effect in effects[:-1])
    ]
    keys = list(groups)
    repeated_keys = [
        key
        for key, effects in groups.items()
        if len(effects) > 1
        and any(effect in FAILURE_EFFECTS for effect in effects[:-1])
    ]
    conflict_keys = [
        key
        for key in repeated_keys
        if any(effect in SUCCESS_EFFECTS for effect in groups[key])
    ]
    potential_by_game: Counter[str] = Counter()
    group_by_game: Counter[str] = Counter()
    for key in repeated_keys:
        effects = groups[key]
        game = group_games[key]
        group_by_game[game] += 1
        potential_by_game[game] += max(
            0,
            sum(effect in FAILURE_EFFECTS for effect in effects) - 1,
        )
    potential = sum(potential_by_game.values())
    top_game_share = (
        max(potential_by_game.values(), default=0) / potential
        if potential
        else 0.0
    )
    support_counts = Counter(
        sum(effect in FAILURE_EFFECTS for effect in groups[key])
        for key in repeated_keys
    )
    return {
        "context_window": context_window,
        "phase_period": phase_period,
        "unique_keys": len(groups),
        "repeated_failure_groups": len(repeated_groups),
        "games_with_repeated_failures": len(group_by_game),
        "potential_redundant_actions": potential,
        "potential_action_rate": potential / max(1, len(records)),
        "groups_with_later_success": len(conflict_keys),
        "conflict_rate": (
            len(conflict_keys) / len(repeated_groups)
            if repeated_groups
            else 0.0
        ),
        "support_distribution": {
            str(key): value
            for key, value in sorted(support_counts.items())
        },
        "groups_by_game": dict(sorted(group_by_game.items())),
        "potential_by_game": dict(sorted(potential_by_game.items())),
        "largest_game_potential_share": top_game_share,
    }


def summarize_failure_witness(
    records: Sequence[dict[str, Any]],
    *,
    context_window: int = 3,
) -> dict[str, Any]:
    groups: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    contexts: dict[
        tuple[Any, ...],
        dict[str, set[str]],
    ] = defaultdict(lambda: defaultdict(set))
    for record in records:
        key = transition_key(
            record,
            context_window=context_window,
        )
        groups[key].append(str(record["effect"]))
        context_key = (
            record["game"],
            int(record["level"]),
            record["state"],
            tuple(record["history"][-context_window:]),
        )
        contexts[context_key][record["action"]].add(
            str(record["effect"])
        )

    repeated_keys = [
        key
        for key, effects in groups.items()
        if len(effects) > 1
        and any(effect in FAILURE_EFFECTS for effect in effects[:-1])
    ]
    counts: Counter[str] = Counter()
    witness_by_game: Counter[str] = Counter()
    for key in repeated_keys:
        game, level, state, failed_action, history = key
        context_key = (game, level, state, history)
        successful = {
            action
            for action, effects in contexts[context_key].items()
            if action != failed_action
            and effects & SUCCESS_EFFECTS
        }
        nonreset = successful - {"RESET"}
        alternatives = {
            action
            for action in contexts[context_key]
            if action != failed_action
        }
        if nonreset:
            counts["nonreset_success_witness"] += 1
            witness_by_game[str(game)] += 1
        elif successful:
            counts["reset_only_witness"] += 1
        elif alternatives:
            counts["only_unsuccessful_alternatives"] += 1
        else:
            counts["no_alternative_observed"] += 1
    total = len(repeated_keys)
    return {
        "context_window": context_window,
        "repeated_failure_keys": total,
        "nonreset_success_witness": counts[
            "nonreset_success_witness"
        ],
        "reset_only_witness": counts["reset_only_witness"],
        "only_unsuccessful_alternatives": counts[
            "only_unsuccessful_alternatives"
        ],
        "no_alternative_observed": counts[
            "no_alternative_observed"
        ],
        "nonreset_witness_rate": (
            counts["nonreset_success_witness"] / total if total else 0.0
        ),
        "witness_by_game": dict(sorted(witness_by_game.items())),
        "claim_boundary": (
            "Observed witnesses are sparse public-trajectory evidence and do "
            "not guarantee that a live refusal has a successful alternative."
        ),
    }


def load_transitions(
    events_dir: Path = DEFAULT_EVENTS_DIR,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        previous: dict[str, Any] | None = None
        last_level: int | None = None
        level_step = 0
        history: deque[tuple[str, str]] = deque(maxlen=8)
        for event_index, row in enumerate(rows):
            if row.get("type") == "analysis":
                continue
            if previous is None:
                previous = row
                last_level = int(row.get("level") or 1)
                continue
            if row.get("type") != "action":
                previous = row
                continue
            level = int(previous.get("level") or 1)
            if level != last_level:
                level_step = 0
                history.clear()
                last_level = level
            level_step += 1
            action = action_signature(row.get("action_display"))
            board_before = previous.get("board")
            board_after = row.get("board")
            if not action or not board_before or not board_after:
                previous = row
                continue
            effect = effect_class(
                board_before,
                board_after,
                level_before=level,
                level_after=int(row.get("level") or 1),
                result=row,
            )["effect"]
            records.append(
                {
                    "game": path.name.split("-", 1)[0],
                    "path": str(path),
                    "event_index": event_index,
                    "level": level,
                    "level_after": int(row.get("level") or 1),
                    "level_step": level_step,
                    "action_num": int(row.get("action_num") or 0),
                    "action": action,
                    "state": interior_state_key(board_before),
                    "history": tuple(history),
                    "effect": effect,
                }
            )
            history.append((action, effect))
            previous = row
    return records


def build_report(
    events_dir: Path = DEFAULT_EVENTS_DIR,
) -> dict[str, Any]:
    records = load_transitions(events_dir)
    policies = {
        "no_phase": summarize_policy(records),
        "recent_context_2": summarize_policy(records, context_window=2),
        "recent_context_3": summarize_policy(records, context_window=3),
        "recent_context_4": summarize_policy(records, context_window=4),
        "action_phase_4": summarize_policy(records, phase_period=4),
        "action_phase_8": summarize_policy(records, phase_period=8),
    }
    selected = policies["recent_context_3"]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "events_dir": str(events_dir),
        "games": len({record["game"] for record in records}),
        "transitions": len(records),
        "effects": dict(
            sorted(Counter(record["effect"] for record in records).items())
        ),
        "policies": policies,
        "selected_policy": "recent_context_3",
        "failure_witness": summarize_failure_witness(records),
        "decision": {
            "status": "local_evidence_positive_not_integrated",
            "reason": (
                "A three-transition observable context removes all observed "
                "later-success conflicts while retaining repeated-failure "
                "opportunities across most games."
            ),
            "required_runtime_policy": (
                "one-observation override, level-scoped reset, bounded store, "
                "and no permanent blacklist"
            ),
        },
        "claim_boundary": (
            "Public pass-0 trajectory audit only. Potential redundant actions "
            "are not accepted actions saved in a live policy and do not "
            "estimate hidden RHAE."
        ),
        "selected_summary": selected,
        "median_potential_per_affected_game": statistics.median(
            selected["potential_by_game"].values()
        ) if selected["potential_by_game"] else 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report(args.events_dir.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
