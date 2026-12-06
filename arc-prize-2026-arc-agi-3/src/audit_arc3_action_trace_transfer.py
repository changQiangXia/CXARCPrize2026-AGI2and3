"""Measure cross-level transfer of solved-level action traces."""

from __future__ import annotations

import argparse
import difflib
import json
import random
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = (
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_startup_hardened_v1" / "artifacts"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ACTION_TRACE_TRANSFER_20261029.json"


def _event_actions(event: dict[str, Any]) -> list[str]:
    actions = []
    for item in event.get("executed_actions") or []:
        if isinstance(item, str):
            actions.append(item)
        elif isinstance(item, dict):
            value = item.get("action") or item.get("display")
            if value:
                actions.append(str(value))
    if not actions:
        value = event.get("action_display") or event.get("action_name")
        if value:
            actions.append(str(value))
    return [
        action.strip().upper()
        for action in actions
        if action and str(action).strip()
    ]


def successful_level_sequences(path: Path) -> dict[int, list[str]]:
    current: list[str] = []
    completed: dict[int, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("type") != "action":
            continue
        for action in _event_actions(event):
            if action.startswith("RESET"):
                current = []
            else:
                current.append(action)
        if event.get("level_completed"):
            completed[int(event.get("level") or 0)] = list(current)
            current = []
    return completed


def _transition_metrics(previous: list[str], current: list[str]) -> dict[str, Any]:
    memory_trace = previous[-30:]
    current_prefix = current[:30]
    length = min(len(memory_trace), len(current_prefix))
    previous_counts = Counter(previous)
    current_counts = Counter(current)
    expected_first_match = sum(
        previous_counts[action] * current_counts.get(action, 0)
        for action in previous_counts
    ) / max(1, len(previous) * len(current))
    return {
        "previous_actions": len(previous),
        "current_actions": len(current),
        "memory_trace_actions": len(memory_trace),
        "first_action_match": int(
            bool(memory_trace)
            and bool(current_prefix)
            and memory_trace[0] == current_prefix[0]
        ),
        "previous_final_matches_current_first": int(
            bool(previous)
            and bool(current_prefix)
            and previous[-1] == current_prefix[0]
        ),
        "first_three_position_match_rate": (
            sum(
                memory_trace[index] == current_prefix[index]
                for index in range(min(3, length))
            )
            / max(1, min(3, length))
        ),
        "position_match_rate": (
            sum(
                memory_trace[index] == current_prefix[index]
                for index in range(length)
            )
            / max(1, length)
        ),
        "current_prefix_set_overlap": (
            len(set(memory_trace) & set(current_prefix))
            / max(1, len(set(current_prefix)))
        ),
        "sequence_similarity": difflib.SequenceMatcher(
            None,
            memory_trace,
            current_prefix,
            autojunk=False,
        ).ratio(),
        "random_first_action_match_probability": expected_first_match,
    }


def _cluster_bootstrap(
    rows: list[dict[str, Any]],
    field: str,
    *,
    iterations: int = 50_000,
    seed: int = 20261029,
) -> list[float]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row["game_id"])].append(row)
    games = sorted(grouped)
    rng = random.Random(seed)
    values = []
    for _ in range(iterations):
        sampled = []
        for game in (rng.choice(games) for _ in games):
            sampled.extend(grouped[game])
        values.append(
            statistics.mean(float(row[field]) for row in sampled)
        )
    values.sort()
    return [
        values[int(iterations * 0.025)],
        values[min(iterations - 1, int(iterations * 0.975))],
    ]


def audit(
    events_dir: Path = DEFAULT_EVENTS,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    sequences_by_game = {}
    rows = []
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        game = path.name.split("-", 1)[0]
        sequences = successful_level_sequences(path)
        sequences_by_game[game] = sequences
        for level in sorted(sequences):
            if level - 1 not in sequences:
                continue
            metrics = _transition_metrics(
                sequences[level - 1],
                sequences[level],
            )
            rows.append(
                {
                    "game_id": game,
                    "previous_level": level - 1,
                    "current_level": level,
                    **metrics,
                }
            )

    all_ordered_pairs = []
    for sequences in sequences_by_game.values():
        levels = sorted(sequences)
        for index, previous_level in enumerate(levels):
            for current_level in levels[index + 1 :]:
                all_ordered_pairs.append(
                    int(
                        sequences[previous_level][0]
                        == sequences[current_level][0]
                    )
                )
    fields = (
        "first_action_match",
        "previous_final_matches_current_first",
        "first_three_position_match_rate",
        "position_match_rate",
        "current_prefix_set_overlap",
        "sequence_similarity",
        "random_first_action_match_probability",
    )
    summary = {
        "games": len(sequences_by_game),
        "completed_levels": sum(
            len(sequences) for sequences in sequences_by_game.values()
        ),
        "adjacent_transitions": len(rows),
        "all_ordered_same_game_pairs": len(all_ordered_pairs),
        "all_ordered_pair_first_action_match": (
            statistics.mean(all_ordered_pairs)
            if all_ordered_pairs
            else None
        ),
    }
    for field in fields:
        values = [float(row[field]) for row in rows]
        summary[field] = statistics.mean(values) if values else None
    summary["first_action_match_game_cluster_bootstrap_95"] = (
        _cluster_bootstrap(rows, "first_action_match")
    )
    summary["position_match_game_cluster_bootstrap_95"] = (
        _cluster_bootstrap(rows, "position_match_rate")
    )
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "events_dir": str(events_dir),
        "summary": summary,
        "games": {
            game: {
                "levels": sorted(sequences),
                "actions_per_level": {
                    str(level): len(actions)
                    for level, actions in sorted(sequences.items())
                },
            }
            for game, sequences in sorted(sequences_by_game.items())
        },
        "transitions": sorted(
            rows,
            key=lambda row: (
                row["game_id"],
                row["current_level"],
            ),
        ),
        "claim_boundary": (
            "Public dev successful-route traces only. Similarity supports "
            "mechanism plausibility, not a causal score effect."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    payload = audit(args.events_dir, output=args.output)
    print(json.dumps(payload["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
