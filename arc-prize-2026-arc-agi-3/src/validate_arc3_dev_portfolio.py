"""Validate the approved local ARC3 dev-experiment portfolio."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


DEFAULT_PORTFOLIO = ROOT / "research" / "DEV_PORTFOLIO_20261025.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_DEV_PORTFOLIO_READINESS.json"
EXPECTED_IDS = (
    "memory-attribution",
    "p0-top3-prior",
    "phase-mod4",
)


def validate(
    portfolio_path: Path = DEFAULT_PORTFOLIO,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    portfolio = json.loads(portfolio_path.read_text(encoding="utf-8"))
    experiments = portfolio.get("experiments") or []
    experiment_reports = {}
    kernel_refs = []
    for experiment in experiments:
        experiment_id = str(experiment.get("id"))
        paths = {
            name: ROOT / str(experiment.get(name) or "")
            for name in (
                "plan",
                "readiness",
                "stage0_gate",
                "result_gate",
            )
        }
        plan = (
            json.loads(paths["plan"].read_text(encoding="utf-8"))
            if paths["plan"].is_file()
            else {}
        )
        readiness = (
            json.loads(paths["readiness"].read_text(encoding="utf-8"))
            if paths["readiness"].is_file()
            else {}
        )
        shared = plan.get("shared") or {}
        protocol = plan.get("execution_protocol") or {}
        checks = {
            "plan_exists": paths["plan"].is_file(),
            "readiness_exists": paths["readiness"].is_file(),
            "stage0_gate_exists": paths["stage0_gate"].is_file(),
            "result_gate_exists": paths["result_gate"].is_file(),
            "plan_status_local_ready": plan.get("status")
            == "local_ready_remote_not_started",
            "readiness_ok": readiness.get("ok") is True,
            "readiness_remote_not_ready": readiness.get(
                "ready_for_remote_dev"
            )
            is False,
            "plan_stage0_gate_matches": shared.get("stage0_gate")
            == experiment.get("stage0_gate"),
            "plan_result_gate_matches": shared.get("result_gate")
            == experiment.get("result_gate"),
            "stage0_one_pass": (
                protocol.get("stage0_passes_per_arm") == 1
                and protocol.get("stage0_score_gate") is False
            ),
            "stage1_total_four": (
                protocol.get(
                    "stage1_total_passes_per_arm_if_stage0_passes"
                )
                == 4
                and protocol.get("reuse_stage0_pass") is True
            ),
            "control_and_treatment_differ": (
                experiment.get("control_kernel")
                != experiment.get("treatment_kernel")
            ),
        }
        failed = [name for name, ok in checks.items() if not ok]
        experiment_reports[experiment_id] = {
            "priority": experiment.get("priority"),
            "checks": checks,
            "failed": failed,
            "ok": not failed,
        }
        kernel_refs.extend(
            [
                str(experiment.get("control_kernel") or ""),
                str(experiment.get("treatment_kernel") or ""),
            ]
        )
    portfolio_checks = {
        "expected_experiment_ids": set(experiment_reports)
        == set(EXPECTED_IDS),
        "priorities_are_one_two_three": sorted(
            int(experiment.get("priority") or 0)
            for experiment in experiments
        )
        == [1, 2, 3],
        "approval_required": portfolio.get(
            "approval_required_for_each_remote_run"
        )
        is True,
        "polling_disabled": portfolio.get("polling") is False,
        "submission_disabled": portfolio.get(
            "submission_authorized"
        )
        is False,
        "unique_kernel_refs": len(set(kernel_refs)) == len(kernel_refs),
        "all_experiments_ready": all(
            report["ok"] for report in experiment_reports.values()
        ),
    }
    failed = [
        f"{experiment_id}:{name}"
        for experiment_id, report in experiment_reports.items()
        for name in report["failed"]
    ]
    failed.extend(
        name for name, ok in portfolio_checks.items() if not ok
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "portfolio": str(portfolio_path.resolve()),
        "experiment_reports": experiment_reports,
        "portfolio_checks": portfolio_checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_user_selection": not failed,
        "remote_execution_authorized": False,
        "submission_authorized": False,
        "blocker": (
            "Every remote Stage-0 or Stage-1 run requires explicit user approval."
        ),
    }
    target = output or DEFAULT_OUTPUT
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--portfolio", type=Path, default=DEFAULT_PORTFOLIO)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.portfolio, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
