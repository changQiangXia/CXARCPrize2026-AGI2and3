"""Validate one ARC3 evidence-loop trim-refresh dev run."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_lab.experiments import (
    clean_terminal_state,
    records_from_run_dirs,
)
from src.arc3_nonregressive_stage0_gate import (
    _find_unique,
    _load_json,
    evidence_adoption_checks,
    model_activity_checks,
    per_game_telemetry_checks,
    profile_checks,
    server_health_checks,
    startup_preflight_checks,
)
from src.audit_arc3_noop_guard_outputs import audit_run


FATAL_PATTERNS = (
    re.compile(r"\bTraceback \(most recent call last\)", re.IGNORECASE),
    re.compile(r"\bCUDA out of memory\b", re.IGNORECASE),
    re.compile(r"\bNo space left on device\b", re.IGNORECASE),
    re.compile(r"\bunhandled exception\b", re.IGNORECASE),
    re.compile(r"\[FATAL\]", re.IGNORECASE),
)
TRIM_CONFIG_ERROR = "EVIDENCE_LOOP trim refresh error ignored"
DEV_SERVER_GATE_READY = "DEV_SERVER_GATE ready after"
STARTUP_KA_INSTALLED = "[KA] startup keep-alive installed"
STARTUP_GW_INSTALLED = "[GW] start retry installed"


def _benchmark_games(run_dir: Path) -> list[str]:
    benchmark = _load_json(_find_unique(run_dir, "benchmark.json")) or {}
    return [
        str(run.get("game_id") or "")
        for run in benchmark.get("game_runs") or []
        if isinstance(run, dict) and run.get("game_id")
    ]


def _log_checks(run_dir: Path) -> dict[str, Any]:
    fatal: list[dict[str, str]] = []
    trim_errors: list[str] = []
    dev_mode_observed = False
    dev_server_gate_observed = False
    startup_keepalive_observed = False
    startup_gateway_retry_observed = False
    logs = sorted(run_dir.rglob("*.log"))
    for path in logs:
        text = path.read_text(encoding="utf-8", errors="replace")
        dev_mode_observed = dev_mode_observed or (
            "TRUE_SUBMISSION=False" in text
        )
        dev_server_gate_observed = (
            dev_server_gate_observed or DEV_SERVER_GATE_READY in text
        )
        startup_keepalive_observed = (
            startup_keepalive_observed or STARTUP_KA_INSTALLED in text
        )
        startup_gateway_retry_observed = (
            startup_gateway_retry_observed
            or STARTUP_GW_INSTALLED in text
        )
        if TRIM_CONFIG_ERROR in text:
            trim_errors.append(str(path))
        for pattern in FATAL_PATTERNS:
            match = pattern.search(text)
            if match:
                fatal.append(
                    {
                        "path": str(path),
                        "pattern": pattern.pattern,
                        "context": text[
                            max(0, match.start() - 120) :
                            min(len(text), match.end() + 240)
                        ],
                    }
                )
                break
    return {
        "logs_found": len(logs),
        "fatal": fatal,
        "trim_config_errors": trim_errors,
        "dev_mode_observed": dev_mode_observed,
        "dev_server_gate_observed": dev_server_gate_observed,
        "startup_keepalive_observed": startup_keepalive_observed,
        "startup_gateway_retry_observed": (
            startup_gateway_retry_observed
        ),
        "ok": (
            bool(logs)
            and not fatal
            and not trim_errors
            and dev_mode_observed
            and dev_server_gate_observed
            and startup_keepalive_observed
            and startup_gateway_retry_observed
        ),
    }


def _dev_server_gate(run_dir: Path) -> dict[str, Any]:
    health = _load_json(_find_unique(run_dir, "server_health.json")) or {}
    release = health.get("benchmark_release") or {}
    checks = {
        "dev_wait_enabled": release.get("dev_wait_enabled") is True,
        "server_was_ready": release.get("ready") is True,
        "server_phase_ready": health.get("phase") == "ready",
        "wait_seconds_recorded": float(
            release.get("dev_wait_seconds") or 0
        )
        >= 0,
    }
    return {
        "checks": checks,
        "dev_wait_seconds": release.get("dev_wait_seconds"),
        "ok": all(checks.values()),
    }


def validate(
    run_dir: Path,
    *,
    minimum_games: int = 10,
) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    records = records_from_run_dirs([run_dir])
    games = _benchmark_games(run_dir)
    profile = profile_checks(
        run_dir,
        expected_profile="agi_cache",
        expected_noop_repeat_guard="0",
    )
    startup = startup_preflight_checks(run_dir)
    server = server_health_checks(run_dir)
    activity = model_activity_checks(records, [])
    telemetry = per_game_telemetry_checks(
        run_dir,
        expected_profile="agi_cache",
        expected_games=games,
    )
    adoption = evidence_adoption_checks(
        run_dir,
        expected_profile="agi_cache",
        expected_games=games,
    )
    guard = audit_run(
        run_dir,
        expected_noop_repeat_guard="0",
        expected_games=games,
    )
    logs = _log_checks(run_dir)
    dev_gate = _dev_server_gate(run_dir)
    hard_checks = {
        "minimum_games": len(records) >= minimum_games,
        "all_terminal_states_clean": bool(records)
        and all(clean_terminal_state(record.state) for record in records),
        "profile_and_guard": profile["ok"],
        "startup_preflight": startup["ok"],
        "server_ready": server["ok"],
        "dev_server_gate": dev_gate["ok"],
        "model_activity": activity["ok"],
        "per_game_telemetry": telemetry["ok"],
        "guard_disabled_has_no_refusals": guard["ok"],
        "logs_have_no_fatal_or_trim_error": logs["ok"],
        "no_scoring_submission": logs["dev_mode_observed"],
    }
    activation_checks = {
        "evidence_files_parse": (
            adoption["files_found"] == len(games)
            and adoption["files_parsed"] == len(games)
            and not adoption["invalid_files"]
        ),
        "evidence_retrieval_active": adoption["active_retrieval"],
        "evidence_schema_complete": adoption["ok"],
    }
    failed_hard = [
        name for name, passed in hard_checks.items() if not passed
    ]
    failed_activation = [
        name for name, passed in activation_checks.items() if not passed
    ]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "games": games,
        "records": len(records),
        "hard_checks": hard_checks,
        "activation_checks": activation_checks,
        "failed_hard": failed_hard,
        "failed_activation": failed_activation,
        "hard_ok": not failed_hard,
        "activation_ok": not failed_activation,
        "ok": not failed_hard and not failed_activation,
        "telemetry": {
            "profile": profile,
            "startup_preflight": startup,
            "server_health": server,
            "dev_server_gate": dev_gate,
            "model_activity": activity,
            "per_game_telemetry": telemetry,
            "evidence_adoption": adoption,
            "guard": guard,
            "logs": logs,
        },
        "claim_boundary": (
            "Single-arm telemetry-repair validation only. Passing does not "
            "establish score improvement or hidden-test performance."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--minimum-games", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(
        args.run_dir,
        minimum_games=args.minimum_games,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
