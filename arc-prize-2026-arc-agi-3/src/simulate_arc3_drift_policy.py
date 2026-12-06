"""Simulate bounded ARC3 optional-tool drift recovery policies."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_tool_risk_control import ToolRiskController


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_DRIFT_POLICY_SIMULATION.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_DRIFT_POLICY_SIMULATION.md"
TOOL_CODE = "candidate_actions()"


def _controller(
    clock,
    *,
    cooldown: float = 120.0,
    max_cooldown: float = 600.0,
) -> ToolRiskController:
    return ToolRiskController(
        latency_limits={"candidate_actions": 5.0},
        failure_budget=1.0,
        minimum_calls=10,
        drift_window=8,
        drift_fraction=0.8,
        drift_min_calls=5,
        drift_cooldown_seconds=cooldown,
        drift_max_cooldown_seconds=max_cooldown,
        clock=clock,
    )


def single_spike_scenario() -> dict[str, Any]:
    now = [0.0]
    controller = _controller(lambda: now[0])
    calls = [1.0, 1.0, 1.0, 1.0, 9.0]
    for elapsed in calls:
        controller.record(
            ["candidate_actions"],
            elapsed_seconds=elapsed,
            failed=elapsed > 5.0,
        )
    return {
        "calls": calls,
        "blocked": controller.blocked_tools(TOOL_CODE),
        "drift_detected": controller.stats["candidate_actions"][
            "drift_detected"
        ],
        "passed": (
            not controller.blocked_tools(TOOL_CODE)
            and not controller.stats["candidate_actions"]["drift_detected"]
        ),
    }


def transient_drift_scenario() -> dict[str, Any]:
    now = [0.0]
    controller = _controller(lambda: now[0])
    for _ in range(5):
        controller.record(
            ["candidate_actions"],
            elapsed_seconds=4.2,
            failed=False,
        )
    initially_blocked = bool(controller.blocked_tools(TOOL_CODE))
    now[0] = 119.0
    blocked_before_cooldown = bool(controller.blocked_tools(TOOL_CODE))
    now[0] = 120.0
    unblocked_after_cooldown = not controller.blocked_tools(TOOL_CODE)
    for _ in range(5):
        controller.record(
            ["candidate_actions"],
            elapsed_seconds=1.0,
            failed=False,
        )
    stable_after_recovery = not controller.blocked_tools(TOOL_CODE)
    entry = controller.stats["candidate_actions"]
    return {
        "initially_blocked": initially_blocked,
        "blocked_before_cooldown": blocked_before_cooldown,
        "unblocked_after_cooldown": unblocked_after_cooldown,
        "stable_after_recovery": stable_after_recovery,
        "next_cooldown_seconds": entry["cooldown_seconds"],
        "passed": (
            initially_blocked
            and blocked_before_cooldown
            and unblocked_after_cooldown
            and stable_after_recovery
            and float(entry["cooldown_seconds"]) == 240.0
        ),
    }


def persistent_drift_scenario() -> dict[str, Any]:
    now = [0.0]
    controller = _controller(lambda: now[0])
    cooldowns = []
    for expected in (120.0, 240.0, 480.0, 600.0):
        for _ in range(5):
            controller.record(
                ["candidate_actions"],
                elapsed_seconds=4.2,
                failed=False,
            )
        entry = controller.stats["candidate_actions"]
        cooldowns.append(float(entry["cooldown_seconds"]))
        if not controller.blocked_tools(TOOL_CODE):
            break
        now[0] += expected
        if controller.blocked_tools(TOOL_CODE):
            break
    return {
        "cooldowns": cooldowns,
        "expected": [120.0, 240.0, 480.0, 600.0],
        "forced_unblock_after_caps": not controller.blocked_tools(TOOL_CODE),
        "passed": (
            cooldowns == [120.0, 240.0, 480.0, 600.0]
            and not controller.blocked_tools(TOOL_CODE)
        ),
    }


def failure_budget_not_expired_scenario() -> dict[str, Any]:
    now = [0.0]
    controller = ToolRiskController(
        latency_limits={"candidate_actions": 5.0},
        failure_budget=0.0,
        minimum_calls=1,
        drift_cooldown_seconds=1.0,
        clock=lambda: now[0],
    )
    controller.record(
        ["candidate_actions"],
        elapsed_seconds=8.0,
        failed=True,
    )
    now[0] = 10_000.0
    blocked = bool(controller.blocked_tools(TOOL_CODE))
    return {
        "block_reason": controller.stats["candidate_actions"][
            "block_reason"
        ],
        "blocked_after_long_wait": blocked,
        "passed": (
            blocked
            and controller.stats["candidate_actions"]["block_reason"]
            == "failure_budget"
        ),
    }


def run_scenarios() -> dict[str, Any]:
    scenarios = {
        "single_spike": single_spike_scenario(),
        "transient_drift": transient_drift_scenario(),
        "persistent_drift": persistent_drift_scenario(),
        "failure_budget_not_expired": (
            failure_budget_not_expired_scenario()
        ),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "policy": {
            "drift_window": 8,
            "drift_fraction": 0.8,
            "drift_min_calls": 5,
            "initial_cooldown_seconds": 120.0,
            "maximum_cooldown_seconds": 600.0,
        },
        "scenarios": scenarios,
        "ok": all(detail["passed"] for detail in scenarios.values()),
        "claim_boundary": (
            "Synthetic timer-sequence validation only. It does not estimate "
            "real service-time distributions or hidden score."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Drift Policy Simulation",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "| Scenario | Passed |",
        "|---|---:|",
    ]
    for name, detail in report["scenarios"].items():
        lines.append(f"| {name} | {detail['passed']} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = run_scenarios()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({
        "ok": report["ok"],
        "scenarios": {
            name: detail["passed"]
            for name, detail in report["scenarios"].items()
        },
    }, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
