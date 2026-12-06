"""Risk-controlled abstention for optional ARC3 sandbox tools."""

from __future__ import annotations

import json
import math
import re
import statistics
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


TOOL_PATTERN = re.compile(
    r"\b("
    r"candidate_actions|"
    r"counterfactual_click_scores|"
    r"counterfactual_effect_scores|"
    r"forecast_effect|"
    r"goal_hypotheses|"
    r"hierarchical_lookup|"
    r"history_search|"
    r"inspect_frame|"
    r"object_roles|"
    r"read_pixels|"
    r"retrieve_similar_objects|"
    r"route_table|"
    r"scene_profile|"
    r"state_action_lookup|"
    r"supervisor_status|"
    r"validate_goal_predicate|"
    r"validate_world_model"
    r")\s*\("
)


def detected_tools(code: str) -> list[str]:
    return sorted(set(TOOL_PATTERN.findall(str(code or ""))))


def wilson_lower_bound(
    failures: int,
    calls: int,
    *,
    z: float = 1.96,
) -> float:
    if calls <= 0:
        return 0.0
    failures = min(calls, max(0, int(failures)))
    p = failures / calls
    denominator = 1.0 + z * z / calls
    center = p + z * z / (2.0 * calls)
    margin = z * math.sqrt(
        p * (1.0 - p) / calls + z * z / (4.0 * calls * calls)
    )
    return max(0.0, (center - margin) / denominator)


class ToolRiskController:
    def __init__(
        self,
        *,
        latency_limits: dict[str, float],
        failure_budget: float = 0.1,
        minimum_calls: int = 3,
        z: float = 1.96,
        drift_window: int = 8,
        drift_fraction: float = 0.8,
        drift_min_calls: int = 5,
        drift_cooldown_seconds: float = 120.0,
        drift_max_cooldown_seconds: float = 600.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.latency_limits = {
            str(name): max(0.1, float(limit))
            for name, limit in latency_limits.items()
        }
        self.failure_budget = min(1.0, max(0.0, float(failure_budget)))
        self.minimum_calls = max(1, int(minimum_calls))
        self.z = max(1.0, float(z))
        self.drift_window = max(2, int(drift_window))
        self.drift_fraction = min(
            1.0,
            max(0.1, float(drift_fraction)),
        )
        self.drift_min_calls = max(2, int(drift_min_calls))
        self.drift_cooldown_seconds = max(
            1.0,
            float(drift_cooldown_seconds),
        )
        self.drift_max_cooldown_seconds = max(
            self.drift_cooldown_seconds,
            float(drift_max_cooldown_seconds),
        )
        self.clock = clock
        self.stats: dict[str, dict[str, Any]] = {}
        self.blocked: set[str] = set()

    def _entry(self, name: str) -> dict[str, Any]:
        return self.stats.setdefault(
            name,
            {
                "calls": 0,
                "failures": 0,
                "total_seconds": 0.0,
                "max_seconds": 0.0,
                "wilson_lower": 0.0,
                "recent_elapsed_seconds": [],
                "recent_median_seconds": 0.0,
                "drift_detected": False,
                "block_reason": None,
                "blocked_at": None,
                "cooldown_seconds": self.drift_cooldown_seconds,
                "latency_limit_seconds": self.latency_limits.get(
                    name,
                    20.0,
                ),
            },
        )

    def blocked_tools(self, code: str) -> list[str]:
        now = self.clock()
        for name in list(self.blocked):
            entry = self._entry(name)
            if entry.get("block_reason") != "drift":
                continue
            blocked_at = entry.get("blocked_at")
            if (
                isinstance(blocked_at, (int, float))
                and now - float(blocked_at)
                >= float(entry["cooldown_seconds"])
            ):
                self.blocked.discard(name)
                entry["block_reason"] = None
                entry["blocked_at"] = None
                entry["drift_detected"] = False
                entry["recent_elapsed_seconds"] = []
                entry["recent_median_seconds"] = 0.0
                entry["cooldown_seconds"] = min(
                    self.drift_max_cooldown_seconds,
                    2.0 * float(entry["cooldown_seconds"]),
                )
        return sorted(set(detected_tools(code)) & self.blocked)

    def record(
        self,
        names: list[str],
        *,
        elapsed_seconds: float,
        failed: bool,
    ) -> None:
        elapsed = max(0.0, float(elapsed_seconds))
        for name in names:
            entry = self._entry(name)
            entry["calls"] = int(entry["calls"]) + 1
            latency_limit = float(entry["latency_limit_seconds"])
            latency_failure = elapsed > latency_limit
            entry["failures"] = int(entry["failures"]) + int(
                bool(failed or latency_failure)
            )
            entry["total_seconds"] = (
                float(entry["total_seconds"]) + elapsed
            )
            entry["max_seconds"] = max(
                float(entry["max_seconds"]),
                elapsed,
            )
            recent = list(entry.get("recent_elapsed_seconds") or [])
            recent.append(elapsed)
            recent = recent[-self.drift_window :]
            entry["recent_elapsed_seconds"] = recent
            recent_median = statistics.median(recent)
            entry["recent_median_seconds"] = recent_median
            entry["drift_detected"] = (
                len(recent) >= self.drift_min_calls
                and recent_median
                >= self.drift_fraction * latency_limit
            )
            entry["wilson_lower"] = wilson_lower_bound(
                int(entry["failures"]),
                int(entry["calls"]),
                z=self.z,
            )
            if (
                int(entry["calls"]) >= self.minimum_calls
                and float(entry["wilson_lower"]) > self.failure_budget
            ):
                self.blocked.add(name)
                entry["block_reason"] = "failure_budget"
                entry["blocked_at"] = self.clock()
            elif entry["drift_detected"]:
                self.blocked.add(name)
                entry["block_reason"] = "drift"
                entry["blocked_at"] = self.clock()

    def snapshot(self) -> dict[str, Any]:
        return {
            "failure_budget": self.failure_budget,
            "minimum_calls": self.minimum_calls,
            "drift_window": self.drift_window,
            "drift_fraction": self.drift_fraction,
            "drift_min_calls": self.drift_min_calls,
            "drift_cooldown_seconds": self.drift_cooldown_seconds,
            "drift_max_cooldown_seconds": (
                self.drift_max_cooldown_seconds
            ),
            "wilson_z": self.z,
            "blocked_tools": sorted(self.blocked),
            "tools": self.stats,
        }


def install(
    sandbox: Any,
    *,
    latency_limits: dict[str, float],
    failure_budget: float = 0.1,
    minimum_calls: int = 3,
    drift_window: int = 8,
    drift_fraction: float = 0.8,
    drift_min_calls: int = 5,
    drift_cooldown_seconds: float = 120.0,
    drift_max_cooldown_seconds: float = 600.0,
    status_path: Path | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    if getattr(sandbox, "_arc3_tool_risk_control_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
        }
    original = sandbox.run_sandboxed_python
    controller = ToolRiskController(
        latency_limits=latency_limits,
        failure_budget=failure_budget,
        minimum_calls=minimum_calls,
        drift_window=drift_window,
        drift_fraction=drift_fraction,
        drift_min_calls=drift_min_calls,
        drift_cooldown_seconds=drift_cooldown_seconds,
        drift_max_cooldown_seconds=drift_max_cooldown_seconds,
        clock=clock,
    )
    lock = threading.Lock()

    def persist() -> None:
        if status_path is None:
            return
        try:
            destination = Path(status_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "installed": True,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                **controller.snapshot(),
            }
            temporary = destination.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            temporary.replace(destination)
        except Exception:
            pass

    def guarded_run(code: str, *args: Any, **kwargs: Any):
        names = detected_tools(code)
        blocked = controller.blocked_tools(code)
        if blocked:
            persist()
            return {
                "stdout": "",
                "stderr": "",
                "error": (
                    "Optional tool risk budget exceeded for: "
                    + ", ".join(blocked)
                    + ". Re-run without optional helper tools."
                ),
                "result": None,
                "action_results": [],
                "tool_risk_abstained": blocked,
            }
        started = clock()
        result = original(code, *args, **kwargs)
        elapsed = max(0.0, clock() - started)
        if names:
            with lock:
                controller.record(
                    names,
                    elapsed_seconds=elapsed,
                    failed=bool(
                        isinstance(result, dict) and result.get("error")
                    ),
                )
                persist()
        return result

    sandbox.run_sandboxed_python = guarded_run
    sandbox._arc3_tool_risk_control_installed = True
    sandbox._arc3_tool_risk_controller = controller
    persist()
    return {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "failure_budget": controller.failure_budget,
        "minimum_calls": controller.minimum_calls,
        "drift_window": controller.drift_window,
        "drift_fraction": controller.drift_fraction,
        "drift_min_calls": controller.drift_min_calls,
        "drift_cooldown_seconds": controller.drift_cooldown_seconds,
        "drift_max_cooldown_seconds": (
            controller.drift_max_cooldown_seconds
        ),
        "latency_limits": controller.latency_limits,
        "status_path": str(status_path) if status_path else None,
    }
