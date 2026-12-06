"""Measure exact repeated-fatal action exposure in Tufa ARC3 histories."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_episodic_controller import grid_digest
from src.audit_arc3_optimal_route_rankings import (
    _game_class_name,
    _game_source,
    _load_module,
)
from src.audit_arc3_history_cycles import _action_signature
from src.replay_arc3_event_anchor_states import _action_input, _state_grid


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
DEFAULT_ENVIRONMENTS = ROOT / "input"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_DEATH_REPEAT_EXPOSURE_20261030.json"


def _rate(count: int, total: int) -> float:
    return count / max(1, total)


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
            f"death_repeat_audit_{game_name}_{pass_index}",
        )
        game = getattr(module, _game_class_name(source))()
        history = run.get("history") or []
        fatal_pairs: set[tuple[int, str, str]] = set()
        repeated_fatal = []
        deaths = 0
        error = None
        try:
            for action_index, event in enumerate(history):
                raw = event.get("action") or {}
                level = int(getattr(game, "_score", 0) or 0) + 1
                before = _state_grid(game)
                before_hash = grid_digest(before.tolist())
                signature = _action_signature(raw)
                pair = (level, before_hash, signature)
                if signature != "RESET" and pair in fatal_pairs:
                    repeated_fatal.append(
                        {
                            "action_index": action_index,
                            "level": level,
                            "state_hash": before_hash,
                            "action": signature,
                        }
                    )
                result = game.perform_action(
                    _action_input(raw),
                    raw=True,
                )
                state_name = str(
                    getattr(getattr(result, "state", None), "name", "")
                )
                if signature != "RESET" and state_name == "GAME_OVER":
                    deaths += 1
                    fatal_pairs.add(pair)
        except Exception as exc:
            error = repr(exc)
        runs.append(
            {
                "run_id": f"{full_game_id}:p{pass_index:02d}",
                "game_id": game_name,
                "score": float(run.get("final_score") or 0.0),
                "levels_completed": int(run.get("levels_completed") or 0),
                "actions": len(history),
                "deaths": deaths,
                "unique_fatal_pairs": len(fatal_pairs),
                "repeated_fatal_actions": len(repeated_fatal),
                "repeated_fatal_examples": repeated_fatal[:12],
                "replay_error": error,
            }
        )

    def group(rows: list[dict[str, Any]]) -> dict[str, Any]:
        actions = sum(int(row["actions"]) for row in rows)
        repeated = sum(int(row["repeated_fatal_actions"]) for row in rows)
        deaths = sum(int(row["deaths"]) for row in rows)
        return {
            "runs": len(rows),
            "actions": actions,
            "deaths": deaths,
            "unique_fatal_pairs": sum(
                int(row["unique_fatal_pairs"]) for row in rows
            ),
            "repeated_fatal_actions": repeated,
            "action_rate": _rate(repeated, actions),
            "death_rate": _rate(repeated, deaths),
            "runs_with_repeated_fatal": sum(
                int(row["repeated_fatal_actions"]) > 0 for row in rows
            ),
            "median_repeated_per_affected_run": (
                statistics.median(
                    int(row["repeated_fatal_actions"])
                    for row in rows
                    if int(row["repeated_fatal_actions"]) > 0
                )
                if any(int(row["repeated_fatal_actions"]) > 0 for row in rows)
                else 0
            ),
            "max_repeated_in_run": max(
                (int(row["repeated_fatal_actions"]) for row in rows),
                default=0,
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
            "all": group(runs),
            "positive_score": group(positive),
            "zero_score": group(zero),
        },
        "runs": sorted(runs, key=lambda row: row["run_id"]),
        "claim_boundary": (
            "Observed exact repeated-fatal pairs only. The death guard is "
            "overridable, and exposure is not evidence that blocking changes "
            "the eventual score."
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
