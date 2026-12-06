"""Audit repeated states and state-action pairs in Tufa ARC3 histories."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_episodic_controller import grid_digest
from src.audit_arc3_optimal_route_rankings import (
    _game_class_name,
    _game_source,
    _load_module,
)
from src.replay_arc3_event_anchor_states import _action_input, _state_grid


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
DEFAULT_ENVIRONMENTS = ROOT / "input"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_HISTORY_CYCLE_AUDIT_20261029.json"


def _action_signature(raw: dict[str, Any]) -> str:
    action = str(raw.get("id") or "")
    data = raw.get("data") or {}
    if action == "ACTION6" and {"x", "y"} <= set(data):
        return f"MOUSE(row={int(data['y'])},col={int(data['x'])})"
    return action


def _rate(count: int, actions: int) -> float:
    return count / max(1, actions)


def audit(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    environments: Path = DEFAULT_ENVIRONMENTS,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    pass_counters: defaultdict[str, int] = defaultdict(int)
    runs = []
    started = time.monotonic()
    for run in sorted(
        benchmark["game_runs"],
        key=lambda item: (
            str(item.get("game_id") or ""),
            str(item.get("started_at") or ""),
        ),
    ):
        full_game_id = str(run.get("game_id") or "")
        game_name = full_game_id.split("-", 1)[0]
        pass_index = pass_counters[full_game_id]
        pass_counters[full_game_id] += 1
        source = _game_source(environments, game_name)
        module = _load_module(
            source,
            f"cycle_audit_{game_name}_{pass_index}",
        )
        game = getattr(module, _game_class_name(source))()
        seen_states: set[tuple[int, str]] = set()
        seen_pairs: set[tuple[int, str, str]] = set()
        repeated_states = 0
        repeated_pairs = 0
        repeated_noop_pairs = 0
        actionable_repeated_noops = 0
        level1_repeated_noops = 0
        reset_repeated_noops = 0
        noops = 0
        returned_states = 0
        error = None
        history = run.get("history") or []
        try:
            for event in history:
                raw = event.get("action") or {}
                before = _state_grid(game)
                level = int(getattr(game, "_score", 0) or 0) + 1
                before_hash = grid_digest(before.tolist())
                signature = _action_signature(raw)
                state_key = (level, before_hash)
                pair_key = (level, before_hash, signature)
                repeated_states += int(state_key in seen_states)
                was_repeated_pair = pair_key in seen_pairs
                repeated_pairs += int(was_repeated_pair)
                seen_states.add(state_key)
                seen_pairs.add(pair_key)
                game.perform_action(_action_input(raw), raw=True)
                after_hash = grid_digest(_state_grid(game).tolist())
                is_noop = before_hash == after_hash
                noops += int(is_noop)
                repeated_noop_pairs += int(
                    is_noop and was_repeated_pair
                )
                level1_repeated_noops += int(
                    is_noop
                    and was_repeated_pair
                    and level == 1
                    and signature != "RESET"
                )
                reset_repeated_noops += int(
                    is_noop
                    and was_repeated_pair
                    and signature == "RESET"
                )
                actionable_repeated_noops += int(
                    is_noop
                    and was_repeated_pair
                    and level >= 2
                    and signature != "RESET"
                )
                returned_states += int(
                    after_hash != before_hash
                    and (level, after_hash) in seen_states
                )
        except Exception as exc:
            error = repr(exc)
        actions = len(history)
        runs.append(
            {
                "run_id": f"{full_game_id}:p{pass_index:02d}",
                "game_id": game_name,
                "score": float(run.get("final_score") or 0.0),
                "levels_completed": int(run.get("levels_completed") or 0),
                "actions": actions,
                "repeated_before_state": repeated_states,
                "repeated_before_state_rate": _rate(repeated_states, actions),
                "repeated_state_action": repeated_pairs,
                "repeated_state_action_rate": _rate(repeated_pairs, actions),
                "repeated_noop_state_action": repeated_noop_pairs,
                "repeated_noop_state_action_rate": _rate(
                    repeated_noop_pairs,
                    actions,
                ),
                "actionable_repeated_noop": actionable_repeated_noops,
                "actionable_repeated_noop_rate": _rate(
                    actionable_repeated_noops,
                    actions,
                ),
                "level1_repeated_noop": level1_repeated_noops,
                "level1_repeated_noop_rate": _rate(
                    level1_repeated_noops,
                    actions,
                ),
                "reset_repeated_noop": reset_repeated_noops,
                "exact_noop": noops,
                "exact_noop_rate": _rate(noops, actions),
                "returned_to_seen_state": returned_states,
                "returned_to_seen_state_rate": _rate(returned_states, actions),
                "replay_error": error,
            }
        )

    def group_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        actions = sum(int(row["actions"]) for row in rows)
        return {
            "runs": len(rows),
            "actions": actions,
            "repeated_before_state": sum(
                int(row["repeated_before_state"]) for row in rows
            ),
            "repeated_state_action": sum(
                int(row["repeated_state_action"]) for row in rows
            ),
            "repeated_noop_state_action": sum(
                int(row["repeated_noop_state_action"]) for row in rows
            ),
            "actionable_repeated_noop": sum(
                int(row["actionable_repeated_noop"]) for row in rows
            ),
            "level1_repeated_noop": sum(
                int(row["level1_repeated_noop"]) for row in rows
            ),
            "reset_repeated_noop": sum(
                int(row["reset_repeated_noop"]) for row in rows
            ),
            "runs_with_level1_repeated_noop": sum(
                int(row["level1_repeated_noop"]) > 0 for row in rows
            ),
            "exact_noop": sum(int(row["exact_noop"]) for row in rows),
            "returned_to_seen_state": sum(
                int(row["returned_to_seen_state"]) for row in rows
            ),
            "action_weighted_repeated_state_action_rate": _rate(
                sum(int(row["repeated_state_action"]) for row in rows),
                actions,
            ),
            "action_weighted_exact_noop_rate": _rate(
                sum(int(row["exact_noop"]) for row in rows),
                actions,
            ),
            "action_weighted_repeated_noop_state_action_rate": _rate(
                sum(
                    int(row["repeated_noop_state_action"])
                    for row in rows
                ),
                actions,
            ),
            "action_weighted_actionable_repeated_noop_rate": _rate(
                sum(
                    int(row["actionable_repeated_noop"])
                    for row in rows
                ),
                actions,
            ),
            "action_weighted_level1_repeated_noop_rate": _rate(
                sum(int(row["level1_repeated_noop"]) for row in rows),
                actions,
            ),
            "median_run_repeated_state_action_rate": (
                statistics.median(
                    float(row["repeated_state_action_rate"])
                    for row in rows
                )
                if rows
                else None
            ),
        }

    positive = [row for row in runs if row["score"] > 0]
    zero = [row for row in runs if row["score"] <= 0]
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "benchmark": str(benchmark_path),
        "environments": str(environments),
        "summary": {
            "runs": len(runs),
            "replay_errors": sum(row["replay_error"] is not None for row in runs),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "all": group_summary(runs),
            "positive_score": group_summary(positive),
            "zero_score": group_summary(zero),
        },
        "runs": sorted(runs, key=lambda row: row["run_id"]),
        "claim_boundary": (
            "Observed policy traces only. Repeated state/action counts are "
            "guard exposure estimates, not evidence that blocking would improve "
            "score. Runs remain clustered by game."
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
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--environments", type=Path, default=DEFAULT_ENVIRONMENTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    payload = audit(
        args.benchmark,
        args.environments,
        output=args.output,
    )
    print(json.dumps(payload["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
