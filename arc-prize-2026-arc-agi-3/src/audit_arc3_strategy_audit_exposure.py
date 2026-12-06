"""Estimate strategy-audit activation from an existing ARC3 dev replay."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = (
    ROOT / "remote_outputs" / "arc3_agi_boys_cache_safe_v11_success"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_STRATEGY_AUDIT_EXPOSURE_20261030.json"
)


def simulate_exposure(
    actions: list[dict[str, Any]],
    history: list[dict[str, Any]],
    *,
    runtime_limit_seconds: float,
    fraction: float = 0.25,
) -> dict[str, Any]:
    """Replay request boundaries using prior action completion as a proxy.

    Request logs do not carry local timestamps. Production turns are long
    enough that the previous action's completion is a useful lower-bound proxy
    for the next request start; the initial request starts after the warmup
    RESET, or at zero when a game did not emit a RESET event.
    """

    if len(actions) != len(history):
        raise ValueError("actions and history must be aligned one-to-one")
    if not actions:
        return {"injections": [], "count": 0}
    interval = max(0.0, float(runtime_limit_seconds)) * float(fraction)
    first_is_reset = actions[0].get("action_name") == "RESET"
    previous_action_time = (
        float(history[0].get("wallclock_seconds") or 0.0)
        if first_is_reset
        else 0.0
    )
    previous_level = int(actions[0].get("level") or 1)
    audit_started = 0.0
    injections: list[dict[str, Any]] = []
    level_resets = 0

    for index, action in enumerate(actions):
        action_time = float(history[index].get("wallclock_seconds") or 0.0)
        level = int(action.get("level") or 1)
        request_start = previous_action_time
        if level != previous_level:
            previous_level = level
            audit_started = request_start
            level_resets += 1
        elapsed_since_audit = request_start - audit_started
        if elapsed_since_audit >= interval:
            injections.append(
                {
                    "action_num": int(action.get("action_num") or index + 1),
                    "action": action.get("action_display")
                    or action.get("action_name"),
                    "level": level,
                    "request_start_proxy_seconds": round(request_start, 3),
                    "elapsed_since_audit_seconds": round(
                        elapsed_since_audit, 3
                    ),
                    "turn_duration_seconds": round(
                        action_time - request_start, 3
                    ),
                }
            )
            audit_started = request_start
        previous_action_time = action_time

    return {
        "injections": injections,
        "count": len(injections),
        "level_resets": level_resets,
    }


def _load_actions(path: Path) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            if item.get("type") == "action":
                actions.append(item)
    return actions


def audit_run(
    run_dir: Path,
    *,
    runtime_limit_seconds: float,
    fraction: float,
) -> dict[str, Any]:
    benchmark = json.loads(
        (run_dir / "benchmark.json").read_text(encoding="utf-8")
    )
    games = []
    for game_run in benchmark["game_runs"]:
        game_id = game_run["game_id"]
        actions = _load_actions(
            run_dir / "artifacts" / f"{game_id}_p0_events.jsonl"
        )
        result = simulate_exposure(
            actions,
            game_run["history"],
            runtime_limit_seconds=runtime_limit_seconds,
            fraction=fraction,
        )
        games.append(
            {
                "game_id": game_id,
                "levels_completed": game_run["levels_completed"],
                "final_wallclock_seconds": game_run["final_wallclock_seconds"],
                **result,
            }
        )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_run": str(run_dir),
        "runtime_limit_seconds": runtime_limit_seconds,
        "fraction": fraction,
        "interval_seconds": runtime_limit_seconds * fraction,
        "games": games,
        "summary": {
            "games": len(games),
            "games_with_injection": sum(
                game["count"] > 0 for game in games
            ),
            "injections": sum(game["count"] for game in games),
            "level_resets": sum(game["level_resets"] for game in games),
        },
        "limitations": (
            "Action-completion time is used as a proxy for the next request "
            "start; the request log has no local timestamp. This estimates "
            "prompt exposure, not model-response or score effects."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--runtime-limit-seconds", type=float, default=2700.0)
    parser.add_argument("--fraction", type=float, default=0.25)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit_run(
        args.run_dir.resolve(),
        runtime_limit_seconds=args.runtime_limit_seconds,
        fraction=args.fraction,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

