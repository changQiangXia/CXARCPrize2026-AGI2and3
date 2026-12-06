"""Benchmark the frontier graph helper on the longest public pass-0 trace."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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
    from src.arc3_episodic_controller import patch_sandbox_source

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
            event for event in events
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
        ],
        "last_action_call_result": {},
    }
    original = sandbox._SANDBOX_BOOTSTRAP
    sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(original)
    started = time.monotonic()
    try:
        response = sandbox.run_sandboxed_python(
            code="result = frontier_graph()",
            timeout_seconds=30,
            initial_state=initial_state,
            action_handler=lambda *_args, **_kwargs: {},
        )
    finally:
        sandbox._SANDBOX_BOOTSTRAP = original
    elapsed = time.monotonic() - started
    graph = response.get("result") or {}
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "source": str(path.resolve()),
        "actions": action_count,
        "payload_bytes": len(json.dumps(initial_state)),
        "elapsed_seconds": elapsed,
        "timeout_seconds": 30,
        "error": response.get("error"),
        "graph": graph,
        "ok": (
            not response.get("error")
            and graph.get("node_count", 0) > 0
            and elapsed < 30
        ),
        "claim_boundary": (
            "One local sandbox timing including process startup and payload "
            "transfer on the longest available public pass-0 trace."
        ),
    }
    output = ROOT / "research" / "ARC3_FRONTIER_GRAPH_PERFORMANCE.json"
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

