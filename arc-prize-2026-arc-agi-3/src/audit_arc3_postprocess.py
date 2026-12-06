"""Offline evidence audit for ARC-AGI-3 stagnation post-processing."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Iterable

try:
    from adaptive_postprocess import TransitionSummary, recommend
except ModuleNotFoundError:
    from .adaptive_postprocess import TransitionSummary, recommend

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PUBLIC = ROOT / "research" / "public_audit_100.json"
DEFAULT_EVENTS = (
    ROOT
    / "remote_outputs"
    / "candidate_duck_dprime_v3"
    / "artifacts"
    / "ft09-0d8bbf25_p0_events.jsonl"
)
DEFAULT_BENCHMARK = (
    ROOT
    / "remote_outputs"
    / "candidate_duck_dprime_v3"
    / "benchmark.json"
)


def interior_hash(board: list[list[int]], border: int = 4) -> str:
    if border:
        board = [row[border:-border] for row in board[border:-border]]
    payload = json.dumps(board, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def _auc(positive: Iterable[float], negative: Iterable[float]) -> float:
    positive = list(positive)
    negative = list(negative)
    if not positive or not negative:
        return float("nan")
    wins = sum(
        (value > baseline) + 0.5 * (value == baseline)
        for value in positive
        for baseline in negative
    )
    return wins / (len(positive) * len(negative))


def public_threshold_audit(records: list[dict]) -> dict:
    by_game: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        by_game[record["game_id"]].append(record)

    segments = []
    for record in records:
        for level, (actions, human) in enumerate(
            zip(record["agent_actions"], record["human_actions"]),
            start=1,
        ):
            if actions <= 0:
                continue
            if level <= record["levels_completed"]:
                status = "completed"
            elif (
                level == record["levels_completed"] + 1
                and not record["won"]
            ):
                status = "incomplete_tail"
            else:
                continue
            recoverable = any(
                other["levels_completed"] >= level
                for other in by_game[record["game_id"]]
            )
            segments.append(
                {
                    "game_id": record["game_id"],
                    "pass_id": record["pass_id"],
                    "level": level,
                    "actions": actions,
                    "human_actions": human,
                    "action_ratio": actions / max(human, 1),
                    "status": status,
                    "recoverable": recoverable,
                }
            )

    completed = [s for s in segments if s["status"] == "completed"]
    tails = [s for s in segments if s["status"] == "incomplete_tail"]
    thresholds = {}
    for threshold in (60, 80, 100, 120, 140, 160, 180, 200, 240):
        selected = [s for s in tails if s["actions"] >= threshold]
        thresholds[str(threshold)] = {
            "triggered_tails": len(selected),
            "recoverable_tails": sum(s["recoverable"] for s in selected),
            "completed_level_alarms": sum(
                s["actions"] >= threshold for s in completed
            ),
            "completed_alarm_rate": (
                sum(s["actions"] >= threshold for s in completed)
                / max(len(completed), 1)
            ),
        }

    ratios = {}
    for multiplier in (1.0, 1.5, 2.0, 2.5, 3.0):
        selected = [
            s for s in tails if s["actions"] >= multiplier * s["human_actions"]
        ]
        ratios[str(multiplier)] = {
            "triggered_tails": len(selected),
            "recoverable_tails": sum(s["recoverable"] for s in selected),
            "completed_level_alarms": sum(
                s["actions"] >= multiplier * s["human_actions"]
                for s in completed
            ),
        }

    return {
        "records": len(records),
        "games": len(by_game),
        "mean_score": statistics.mean(r["score"] for r in records),
        "segments": {
            "completed": len(completed),
            "incomplete_tail": len(tails),
            "recoverable_incomplete_tail": sum(
                s["recoverable"] for s in tails
            ),
        },
        "action_auc_tail_vs_completed": _auc(
            (s["actions"] for s in tails),
            (s["actions"] for s in completed),
        ),
        "ratio_auc_tail_vs_completed": _auc(
            (s["action_ratio"] for s in tails),
            (s["action_ratio"] for s in completed),
        ),
        "absolute_action_thresholds": thresholds,
        "human_ratio_thresholds": ratios,
        "selected_soft_threshold": 120,
        "selected_hard_threshold": 180,
    }


def load_v3_trace(events_path: Path, benchmark_path: Path) -> dict:
    events = [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
    ]
    actions = [event for event in events if event.get("type") == "action"]
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    history = benchmark["game_runs"][0]["history"]
    if len(actions) != len(history):
        raise RuntimeError(
            f"action/history mismatch: {len(actions)} != {len(history)}"
        )

    initial_board = events[0]["board"]
    previous_board = initial_board
    states: list[str] = []
    transitions: list[TransitionSummary] = []
    policy_triggers: list[dict] = []
    action_rows = []
    level_actions: dict[int, int] = defaultdict(int)
    level_tokens: dict[int, int] = defaultdict(int)
    unchanged_real_actions = 0
    cycles = 0

    for index, (event, trace) in enumerate(zip(actions, history), start=1):
        before = previous_board
        after = event["board"]
        before_hash = interior_hash(before)
        after_hash = interior_hash(after)
        changed = before_hash != after_hash
        is_reset = event["action_name"] == "RESET"
        if not is_reset and not changed:
            unchanged_real_actions += 1

        transition = TransitionSummary(
            state_before=before_hash,
            action=event["action_display"],
            state_after=after_hash,
            level=event["level"],
            levels_completed=int(event["score"]),
            changed=changed,
            actions=1,
            tokens=int(trace["generated_tokens"]),
        )
        transitions.append(transition)
        decision = recommend(
            transitions[:-1],
            current_state=before_hash,
            available_actions=[event["action_name"]],
            proposed_action=event["action_display"],
            proposed_batch_size=max(1, int(event["batch_size"])),
        )
        if decision.reasons != ("allow",) and decision.reasons != ("no_history",):
            policy_triggers.append(
                {
                    "action_num": event["action_num"],
                    "reasons": list(decision.reasons),
                    "force_single_step": decision.force_single_step,
                    "priority_multiplier": decision.priority_multiplier,
                }
            )

        level = event["level"]
        level_actions[level] += 1
        level_tokens[level] += int(trace["generated_tokens"])
        states.append(after_hash)
        cycle = 0
        for period in range(1, 5):
            if (
                len(states) >= 2 * period
                and states[-period:] == states[-2 * period : -period]
            ):
                cycle = period
                break
        if cycle:
            cycles += 1
        action_rows.append(
            {
                "action_num": event["action_num"],
                "level": level,
                "action": event["action_display"],
                "changed": changed,
                "tokens": int(trace["generated_tokens"]),
                "batch_index": event["batch_index"],
                "batch_size": event["batch_size"],
                "level_completed": event["level_completed"],
                "interior_cycle_period": cycle,
            }
        )
        previous_board = after

    return {
        "action_events": len(actions),
        "action_events_excluding_reset": len(actions) - 1,
        "unchanged_real_actions": unchanged_real_actions,
        "interior_cycles_period_1_to_4": cycles,
        "level_actions": {
            str(level): actions
            for level, actions in sorted(level_actions.items())
        },
        "level_tokens": {
            str(level): tokens
            for level, tokens in sorted(level_tokens.items())
        },
        "current_policy_triggers": policy_triggers,
        "actions": action_rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", type=Path, default=DEFAULT_PUBLIC)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "POSTPROCESS_AUDIT.json",
    )
    args = parser.parse_args()

    public = json.loads(args.public.read_text(encoding="utf-8"))
    report = {
        "public_100": public_threshold_audit(public["records"]),
        "private_v3": load_v3_trace(args.events, args.benchmark),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    summary = report["public_100"]
    trace = report["private_v3"]
    print(
        "public:",
        f"completed={summary['segments']['completed']}",
        f"tails={summary['segments']['incomplete_tail']}",
        f"action_auc={summary['action_auc_tail_vs_completed']:.3f}",
        f"ratio_auc={summary['ratio_auc_tail_vs_completed']:.3f}",
    )
    for threshold in (120, 180, 240):
        row = summary["absolute_action_thresholds"][str(threshold)]
        print(
            f"  threshold={threshold}",
            f"tails={row['triggered_tails']}",
            f"recoverable={row['recoverable_tails']}",
            f"completed_alarms={row['completed_level_alarms']}",
        )
    print(
        "v3:",
        f"actions={trace['action_events']}",
        f"unchanged_real={trace['unchanged_real_actions']}",
        f"cycles={trace['interior_cycles_period_1_to_4']}",
        f"policy_triggers={len(trace['current_policy_triggers'])}",
        f"level_actions={trace['level_actions']}",
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
