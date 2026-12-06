"""Build a split-conformal calibration set for ARC3 optional tool latency."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
for path in (ROOT, VENDOR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


TOOL_CALLS = {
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


def _frame_payload(event: dict[str, Any]) -> dict[str, Any]:
    grid = event.get("board") or []
    return {
        "ascii": str(event.get("board_ascii") or ""),
        "step": int(event.get("action_num") or 0),
        "level": int(event.get("level") or 1),
        "shape": [len(grid), len(grid[0]) if grid else 0],
        "grid": grid,
    }


def _payload(path: Path) -> tuple[int, dict[str, Any]]:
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
    return len(actions), {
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


def _selected_sources(count: int = 20) -> list[tuple[int, Path, dict[str, Any]]]:
    sources = []
    event_dir = ROOT / "external" / "tufa_duck_example_run" / "events"
    for path in sorted(event_dir.glob("*_p0_events.jsonl")):
        action_count, initial_state = _payload(path)
        sources.append((action_count, path, initial_state))
    sources.sort(key=lambda item: (item[0], item[1].name))
    if count > len(sources):
        raise ValueError("requested calibration count exceeds available payloads")
    if count == len(sources):
        return sources
    indices = {
        round(index * (len(sources) - 1) / (count - 1))
        for index in range(count)
    }
    return [sources[index] for index in sorted(indices)]


def _conformal_quantile(values: list[float], alpha: float) -> float:
    if not values:
        return math.inf
    ordered = sorted(float(value) for value in values)
    rank = math.ceil((len(ordered) + 1) * (1.0 - alpha))
    if rank > len(ordered):
        return math.inf
    return ordered[rank - 1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--alpha", type=float, default=0.1)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_TOOL_CALIBRATION_20261025.json",
    )
    args = parser.parse_args()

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

    selected = _selected_sources(args.count)
    calibration = selected[::2]
    validation = selected[1::2]
    original = sandbox._SANDBOX_BOOTSTRAP
    sandbox._SANDBOX_BOOTSTRAP = patch_goal_verifier(
        patch_epistemic_sandbox(
            patch_episodic_sandbox(original)
        )
    )
    rows: dict[str, list[dict[str, Any]]] = {
        name: [] for name in TOOL_CALLS
    }
    try:
        for split, sources in (
            ("calibration", calibration),
            ("validation", validation),
        ):
            for action_count, path, initial_state in sources:
                for name, code in TOOL_CALLS.items():
                    started = time.monotonic()
                    response = sandbox.run_sandboxed_python(
                        code=code,
                        timeout_seconds=args.timeout,
                        initial_state=initial_state,
                        action_handler=lambda *_args, **_kwargs: {},
                    )
                    elapsed = time.monotonic() - started
                    rows[name].append(
                        {
                            "split": split,
                            "game": path.name.split("-", 1)[0],
                            "actions": action_count,
                            "elapsed_seconds": elapsed,
                            "error": response.get("error"),
                            "returned": response.get("result") is not None,
                            "ok": (
                                not response.get("error")
                                and elapsed < args.timeout
                            ),
                        }
                    )
    finally:
        sandbox._SANDBOX_BOOTSTRAP = original

    tools = {}
    for name, observations in rows.items():
        calibration_values = [
            row["elapsed_seconds"]
            for row in observations
            if row["split"] == "calibration"
        ]
        validation_values = [
            row["elapsed_seconds"]
            for row in observations
            if row["split"] == "validation"
        ]
        threshold = _conformal_quantile(calibration_values, args.alpha)
        violations = sum(
            value > threshold for value in validation_values
        )
        error_count = sum(
            not row["ok"] for row in observations
        )
        tools[name] = {
            "conformal_threshold_seconds": threshold,
            "calibration_count": len(calibration_values),
            "validation_count": len(validation_values),
            "validation_exceedances": violations,
            "validation_exceedance_rate": (
                violations / len(validation_values)
                if validation_values
                else 0.0
            ),
            "errors": error_count,
            "calibration_max_seconds": max(
                calibration_values,
                default=0.0,
            ),
            "validation_max_seconds": max(
                validation_values,
                default=0.0,
            ),
            "observations": observations,
        }
    ok = all(
        detail["validation_exceedance_rate"] <= args.alpha
        and detail["errors"] == 0
        for detail in tools.values()
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "alpha": args.alpha,
        "payload_count": len(selected),
        "calibration_payloads": [
            path.name for _, path, _ in calibration
        ],
        "validation_payloads": [
            path.name for _, path, _ in validation
        ],
        "timeout_seconds": args.timeout,
        "tools": tools,
        "ok": ok,
        "claim_boundary": (
            "Latency-only split-conformal audit over selected public payloads. "
            "Games are not an i.i.d. exchangeable benchmark, so this is a "
            "practical latency-risk guard rather than a hidden-score guarantee."
        ),
    }
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "ok": ok,
        "payload_count": len(selected),
        "tools": {
            name: {
                key: detail[key]
                for key in (
                    "conformal_threshold_seconds",
                    "validation_exceedance_rate",
                    "errors",
                )
            }
            for name, detail in tools.items()
        },
    }, indent=2, sort_keys=True))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
