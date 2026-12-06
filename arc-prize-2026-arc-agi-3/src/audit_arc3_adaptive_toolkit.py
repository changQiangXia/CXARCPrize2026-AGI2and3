"""Verify H81 helper functions and runtime installation locally."""

from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from src.arc3_prompt_addenda import COMPETITION_SCORING_AND_PACING_PROMPT
from src.build_arc3_adaptive_toolkit_candidate import (
    RUNTIME_SOURCE_SHA256,
    TOOLS_SOURCE_SHA256,
    _public_sources,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ADAPTIVE_TOOLKIT_SMOKE.json"


def _tool_namespace() -> dict[str, Any]:
    tools_source, _ = _public_sources()
    namespace: dict[str, Any] = {"__name__": "arc3_adaptive_tools_smoke"}
    exec(compile(tools_source, "<adaptive-tools>", "exec"), namespace)
    return namespace


def _frame(ascii_text: str, level: int = 1) -> SimpleNamespace:
    return SimpleNamespace(
        ascii=ascii_text,
        level=level,
        step=1,
        shape=(len(ascii_text.splitlines()), 2),
        segmentation=lambda: {},
    )


def helper_checks() -> dict[str, Any]:
    tools = _tool_namespace()
    route = tools["route"](
        [
            [True, True, True, True],
            [False, False, True, False],
            [True, True, True, False],
            [True, False, True, True],
        ],
        (0, 0),
        [(3, 3)],
    )
    search = tools["bounded_search"](
        0,
        lambda value: [("R", value + 1)],
        lambda value: value == 7,
        max_nodes=100,
        max_depth=20,
        seconds=1.0,
    )
    toggle_cases = []
    for mask_count in range(1, 7):
        for target in range(16):
            masks = sorted(
                {
                    (target + 1 + 3 * index + index * index) % 16
                    for index in range(mask_count)
                }
            )
            if not masks:
                continue
            brute = []
            for size in range(len(masks) + 1):
                for indices in itertools.combinations(range(len(masks)), size):
                    value = 0
                    for index in indices:
                        value ^= masks[index]
                    if value == target:
                        brute = list(indices)
                        break
                if brute or target == 0:
                    break
            result = tools["solve_toggle"](masks, target)
            expected_solvable = bool(brute) or target == 0
            toggle_cases.append(
                {
                    "masks": masks,
                    "target": target,
                    "expected_solvable": expected_solvable,
                    "expected_clicks": len(brute) if expected_solvable else None,
                    "result": result,
                    "ok": (
                        result["solvable"] is expected_solvable
                        and (
                            not expected_solvable
                            or result["clicks"] == len(brute)
                        )
                    ),
                }
            )
    current_text = "WWRR\nWBRR\nBBBB"
    current = _frame(current_text)
    board, scene = tools["make_observation_tools"](lambda: current)
    board_value = board()
    scene_value = scene(colors={"R"})
    transitions = []
    for before_text, after_text in (
        ("WW\nWW", "RW\nWW"),
        ("RW\nWW", "RR\nWW"),
    ):
        transitions.append(
            SimpleNamespace(
                before_frame=_frame(before_text),
                after_frame=_frame(after_text),
                action="RIGHT",
                result={},
            )
        )

    def predict(state: str, action: str) -> str:
        del action
        return state.replace("W", "R", 1) if "W" in state else state

    def encode(frame: Any) -> str:
        return str(frame.ascii)

    model_check = tools["check_model"](
        predict,
        encode,
        transitions,
        limit=24,
    )
    state = {"text": "A", "steps": 0}

    def get_frame() -> SimpleNamespace:
        return _frame(state["text"])

    def act(actions: list[str]) -> dict[str, Any]:
        state["steps"] += len(actions)
        state["text"] = "A" if state["steps"] == 1 else "C"
        return {
            "executed": True,
            "executed_count": len(actions),
            "done": False,
            "level_completed": False,
            "game_over": False,
            "run_complete": False,
        }

    verify_execute = tools["make_verified_executor"](get_frame, act)
    executor_result = verify_execute(
        ["RIGHT", "RIGHT"],
        lambda value, action: value,
        encode,
        max_actions=6,
    )
    return {
        "route": route,
        "search": search,
        "scene": scene_value,
        "board": board_value,
        "model_check": model_check,
        "executor": executor_result,
        "toggle_cases": toggle_cases,
        "checks": {
            "route_solved": route["status"] == "solved",
            "route_minimum_cost": route["cost"] == 6,
            "search_solved": (
                search["status"] == "solved"
                and search["actions"] == ["R"] * 7
            ),
            "scene_rectangular": scene_value["shape"] == (3, 4),
            "scene_red_objects": len(scene_value["objects"]) >= 1,
            "board_preserved": board_value
            == tuple(tuple(line) for line in current_text.splitlines()),
            "model_check_exact": (
                model_check["checked"] == 2
                and model_check["matches_observations"]
            ),
            "executor_stops_on_mismatch": (
                executor_result["executed"] == 2
                and executor_result["stop"] == "prediction_mismatch"
            ),
            "toggle_cases_all_exact": all(
                case["ok"] for case in toggle_cases
            ),
        },
    }


def runtime_check() -> dict[str, Any]:
    _, runtime_source = _public_sources()
    environment = dict(os.environ)
    environment.update(
        {
            "ARC3_SYSTEM_PROMPT_PREFIX": (
                COMPETITION_SCORING_AND_PACING_PROMPT
            ),
            "LOCAL_ANALYZER_TOOL_OUTPUT_TOKENS": "3072",
            "PYTHONPATH": os.pathsep.join(
                filter(
                    None,
                    [
                        str(HARNESS_ROOT),
                        str(ROOT),
                        environment.get("PYTHONPATH", ""),
                    ],
                )
            ),
        }
    )
    tool_source, _ = _public_sources()
    code = r"""
import json
import types

tools_source = __TOOLS_SOURCE__
runtime_source = __RUNTIME_SOURCE__
expected_prefix = __EXPECTED_PREFIX__
runtime = types.ModuleType("arc3_adaptive_runtime_smoke")
exec(compile(runtime_source, "<adaptive-runtime>", "exec"), runtime.__dict__)
status = runtime.install(tools_source)
import inference.agent.python_tool_sandbox as sandbox
import inference.agent.tool_agent as agent
bootstrap = sandbox._SANDBOX_BOOTSTRAP
required = [
    "def board(",
    "def scene(",
    "def route(",
    "def bounded_search(",
    "def solve_toggle(",
    "def check_model(",
    "def make_verified_executor(",
    "_adaptive_export",
]
rendered = agent._build_system_prompt(tool_output_tokens=3072)
payload = {
    "status": status,
    "bootstrap_helpers_present": all(value in bootstrap for value in required),
    "sandbox_marked_installed": bool(
        getattr(sandbox, "_adaptive_installed", False)
    ),
    "rendered_chars": len(rendered),
    "scoring_prompt_present": expected_prefix in rendered,
    "scoring_prompt_occurrences": rendered.count(expected_prefix),
    "adaptive_guidance_present": "Reusable Python tools" in rendered,
    "board_permission_replaced": (
        "A character grid is available through board()" in rendered
        and "The raw numeric grid is intentionally not exposed." not in rendered
    ),
    "full_board_computation_allowed": (
        "use board() for full-board computation" in rendered
        and "never use it to scan or summarize the whole board." not in rendered
    ),
}
print(json.dumps(payload, sort_keys=True))
"""
    code = code.replace("__TOOLS_SOURCE__", repr(tool_source))
    code = code.replace("__RUNTIME_SOURCE__", repr(runtime_source))
    code = code.replace(
        "__EXPECTED_PREFIX__",
        repr(COMPETITION_SCORING_AND_PACING_PROMPT),
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            "adaptive toolkit runtime smoke failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    payload["ok"] = (
        payload["status"].get("installed") is True
        and payload["status"].get("tools") == 8
        and payload["bootstrap_helpers_present"] is True
        and payload["sandbox_marked_installed"] is True
        and payload["scoring_prompt_present"] is True
        and payload["scoring_prompt_occurrences"] == 1
        and payload["adaptive_guidance_present"] is True
        and payload["board_permission_replaced"] is True
        and payload["full_board_computation_allowed"] is True
    )
    return payload


def audit(*, output: Path | None = DEFAULT_OUTPUT) -> dict[str, Any]:
    helpers = helper_checks()
    runtime = runtime_check()
    report = {
        "schema_version": 1,
        "tools_source_sha256": TOOLS_SOURCE_SHA256,
        "runtime_source_sha256": RUNTIME_SOURCE_SHA256,
        "helper_checks": helpers["checks"],
        "helper_metrics": {
            "route_cost": helpers["route"]["cost"],
            "search_actions": len(helpers["search"]["actions"]),
            "toggle_cases": len(helpers["toggle_cases"]),
            "model_check_transitions": helpers["model_check"]["checked"],
            "executor_stop": helpers["executor"]["stop"],
        },
        "runtime": runtime,
        "ok": all(helpers["checks"].values()) and runtime["ok"],
        "claim_boundary": (
            "Deterministic helper tests and actual ToolAgent installation "
            "smoke only. This does not measure full-game score."
        ),
    }
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
