"""Validate ARC3 tool calibration on additional public and dev payloads."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.benchmark_arc3_tool_calibration import TOOL_CALLS, _payload


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIR = ROOT / "external" / "tufa_duck_example_run" / "events"
MEMORY_DIRS = (
    ROOT
    / "remote_outputs"
    / "memory_attribution_off_v1_stage0"
    / "artifacts",
    ROOT
    / "remote_outputs"
    / "memory_attribution_on_v6_stage0"
    / "artifacts",
)
CALIBRATION = ROOT / "research" / "ARC3_TOOL_CALIBRATION_20261025.json"
DEFAULT_JSON = (
    ROOT
    / "research"
    / "ARC3_TOOL_CALIBRATION_EXTERNAL_VALIDATION_20261025.json"
)
DEFAULT_MARKDOWN = (
    ROOT
    / "research"
    / "ARC3_TOOL_CALIBRATION_EXTERNAL_VALIDATION_20261025.md"
)
MULTIPLIERS = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0)


def _external_paths(calibration: dict[str, Any]) -> list[Path]:
    selected = set(calibration.get("calibration_payloads") or []) | set(
        calibration.get("validation_payloads") or []
    )
    public = [
        path
        for path in sorted(PUBLIC_DIR.glob("*_p0_events.jsonl"))
        if path.name not in selected
    ]
    memory = [
        path
        for directory in MEMORY_DIRS
        for path in sorted(directory.glob("*_p0_events.jsonl"))
    ]
    return public + memory


def _evaluate_multiplier(
    *,
    threshold: float,
    observations: list[dict[str, Any]],
    multiplier: float,
    alpha: float,
) -> dict[str, Any]:
    limit = min(20.0, max(5.0, multiplier * threshold))
    exceedances = sum(
        float(row["elapsed_seconds"]) > limit
        for row in observations
    )
    errors = sum(not row["ok"] for row in observations)
    rate = exceedances / len(observations) if observations else 0.0
    return {
        "multiplier": multiplier,
        "limit_seconds": round(limit, 3),
        "validation_count": len(observations),
        "exceedances": exceedances,
        "exceedance_rate": rate,
        "errors": errors,
        "passes": rate <= alpha and errors == 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--alpha", type=float, default=0.1)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()

    calibration = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    paths = _external_paths(calibration)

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
        for path in paths:
            action_count, initial_state = _payload(path)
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
                        "game": path.name.split("-", 1)[0],
                        "source": (
                            "public"
                            if path.parent == PUBLIC_DIR
                            else path.parent.parent.name
                        ),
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
    worst_by_multiplier = {
        str(multiplier): 0.0 for multiplier in MULTIPLIERS
    }
    for name, observations in rows.items():
        threshold = float(
            calibration["tools"][name][
                "conformal_threshold_seconds"
            ]
        )
        evaluations = {
            str(multiplier): _evaluate_multiplier(
                threshold=threshold,
                observations=observations,
                multiplier=multiplier,
                alpha=args.alpha,
            )
            for multiplier in MULTIPLIERS
        }
        for multiplier, evaluation in evaluations.items():
            worst_by_multiplier[multiplier] = max(
                worst_by_multiplier[multiplier],
                float(evaluation["exceedance_rate"]),
            )
        tools[name] = {
            "conformal_threshold_seconds": threshold,
            "observations": observations,
            "evaluations": evaluations,
        }
    passing = [
        float(multiplier)
        for multiplier in MULTIPLIERS
        if worst_by_multiplier[str(multiplier)] <= args.alpha
        and all(
            detail["evaluations"][str(multiplier)]["errors"] == 0
            for detail in tools.values()
        )
    ]
    selected_multiplier = min(passing) if passing else None
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "alpha": args.alpha,
        "payload_count": len(paths),
        "payloads": [path.name for path in paths],
        "tools": tools,
        "worst_exceedance_by_multiplier": worst_by_multiplier,
        "selected_multiplier": selected_multiplier,
        "ok": selected_multiplier is not None,
        "claim_boundary": (
            "External empirical validation over remaining public and current "
            "memory-dev payloads. Multiplier selection uses this validation "
            "set and is not a fresh strict-conformal guarantee."
        ),
    }
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# ARC3 Tool Calibration External Validation",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        f"- External payloads: `{len(paths)}`",
        f"- Selected multiplier: `{selected_multiplier}`",
        "",
        "| Multiplier | Worst exceedance rate |",
        "|---:|---:|",
    ]
    for multiplier, rate in worst_by_multiplier.items():
        lines.append(f"| {multiplier} | {rate:.1%} |")
    lines.append("")
    args.markdown.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "ok": report["ok"],
        "payload_count": len(paths),
        "selected_multiplier": selected_multiplier,
        "worst_exceedance_by_multiplier": worst_by_multiplier,
    }, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
