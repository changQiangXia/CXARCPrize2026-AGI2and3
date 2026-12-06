"""Benchmark goal-first epistemic tools on the longest public pass-0 trace."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
for path in (ROOT, VENDOR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def _frame_payload(event: dict) -> dict:
    grid = event.get("board") or []
    return {
        "ascii": str(event.get("board_ascii") or ""),
        "step": int(event.get("action_num") or 0),
        "level": int(event.get("level") or 1),
        "shape": [len(grid), len(grid[0]) if grid else 0],
        "grid": grid,
    }


def main() -> None:
    from inference.agent import python_tool_sandbox as sandbox
    from src.arc3_episodic_controller import (
        patch_sandbox_source as patch_episodic_sandbox,
    )
    from src.arc3_epistemic_controller import (
        patch_sandbox_source as patch_epistemic_sandbox,
    )
    from src.arc3_goal_predicate_verifier import (
        patch_sandbox_source as patch_goal_verifier,
    )

    sources = []
    for path in sorted(
        (ROOT / "external" / "tufa_duck_example_run" / "events").glob(
            "*_p0_events.jsonl"
        )
    ):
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
        sources.append((len(actions), path, actions))
    action_count, path, actions = max(sources, key=lambda item: item[0])
    history = [
        {
            "action": str(
                event.get("action_display")
                or event.get("action_name")
                or ""
            ),
            "frame": _frame_payload(event),
            "result": {
                "board_changed": event.get("board_changed"),
                "gameplay_changed": event.get("gameplay_changed"),
                "level_completed": event.get("level_completed"),
            },
        }
        for event in actions
    ]
    current = history[-1]["frame"] if history else {
        "ascii": "",
        "step": 0,
        "level": 1,
        "shape": [0, 0],
        "grid": [],
    }
    initial_state = {
        "current_frame": current,
        "history": history,
        "valid_actions": [
            "ACTION1",
            "ACTION2",
            "ACTION3",
            "ACTION4",
            "ACTION5",
            "ACTION6",
        ],
        "last_action_result": {},
    }
    original = sandbox._SANDBOX_BOOTSTRAP
    sandbox._SANDBOX_BOOTSTRAP = patch_goal_verifier(
        patch_epistemic_sandbox(
            patch_episodic_sandbox(original)
        )
    )
    calls = {
        "object_roles": "result = object_roles(window=32)",
        "goal_hypotheses": "result = goal_hypotheses(window=32)",
        "hierarchical_lookup": "result = hierarchical_lookup('RIGHT')",
        "route_table": "result = route_table(window=16)",
        "retrieve_similar_objects": (
            "result = retrieve_similar_objects(area_min=1, area_max=256)"
        ),
        "forecast_effect": "result = forecast_effect('RIGHT')",
        "counterfactual_effect_scores": (
            "result = counterfactual_effect_scores(limit=5)"
        ),
        "counterfactual_click_scores": (
            "result = counterfactual_click_scores(limit=10)"
        ),
        "candidate_actions": "result = candidate_actions(limit=5)",
        "supervisor_status": "result = supervisor_status(window=16)",
        "validate_world_model": (
            "result = validate_world_model("
            "lambda grid, action, level: None)"
        ),
        "validate_goal_predicate": (
            "def goal(grid, history):\n"
            "    return sum(sum(row) for row in grid) % 2 == 0\n"
            "result = validate_goal_predicate(goal, mismatch_limit=3)"
        ),
    }
    results = {}
    try:
        for name, code in calls.items():
            started = time.monotonic()
            response = sandbox.run_sandboxed_python(
                code=code,
                timeout_seconds=30,
                initial_state=initial_state,
                action_handler=lambda *_args, **_kwargs: {},
            )
            elapsed = time.monotonic() - started
            results[name] = {
                "elapsed_seconds": elapsed,
                "error": response.get("error"),
                "returned": response.get("result") is not None,
                "ok": not response.get("error") and elapsed < 30,
            }
    finally:
        sandbox._SANDBOX_BOOTSTRAP = original
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "source": str(path.resolve()),
        "actions": action_count,
        "payload_bytes": len(json.dumps(initial_state)),
        "timeout_seconds": 30,
        "calls": results,
        "ok": all(item["ok"] for item in results.values()),
        "claim_boundary": (
            "One local sandbox timing per helper including process startup and "
            "payload transfer on the longest available public pass-0 trace."
        ),
    }
    output = ROOT / "research" / "ARC3_EPISTEMIC_PERFORMANCE.json"
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
