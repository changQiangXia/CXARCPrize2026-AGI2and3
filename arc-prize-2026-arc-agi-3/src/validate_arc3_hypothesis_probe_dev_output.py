"""Fail-closed audit for a downloaded hypothesis-probe dev run."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.validate_arc3_memory_dev_output import audit as audit_memory_dev


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit(
    output_dir: Path,
    *,
    maximum_blocked_fraction: float = 0.25,
) -> dict:
    output_dir = output_dir.resolve()
    install_path = output_dir / "hypothesis_probe_install_status.json"
    metrics_dir = output_dir / "hypothesis_probe_metrics"
    log_paths = sorted(
        output_dir.glob("*hypothesis-probe-candidate*.log")
    )
    metric_paths = sorted(metrics_dir.glob("*.json"))
    missing = [
        str(path)
        for path in (install_path, *log_paths)
        if not path.is_file()
    ]
    if len(log_paths) != 1:
        raise ValueError(
            "expected one hypothesis-probe kernel log, "
            f"found {len(log_paths)}"
        )
    if missing:
        raise FileNotFoundError(
            "missing hypothesis-probe artifacts: " + ", ".join(missing)
        )
    if not metric_paths:
        raise FileNotFoundError(
            f"missing hypothesis-probe per-game metrics under {metrics_dir}"
        )

    install = json.loads(install_path.read_text(encoding="utf-8"))
    metric_payloads = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in metric_paths
    ]
    log_entries = json.loads(log_paths[0].read_text(encoding="utf-8"))
    log_text = "\n".join(
        str(entry.get("data", "")) for entry in log_entries
    )
    memory_audit = audit_memory_dev(output_dir)
    game_count = len(memory_audit.get("games", []))

    totals = {
        "triggers": 0,
        "context_drain_triggers": 0,
        "no_progress_triggers": 0,
        "new_level_triggers": 0,
        "cycle_observations": 0,
        "cycle_triggers": 0,
        "allowed_action_calls": 0,
        "blocked_batch_calls": 0,
        "checkpoints_captured": 0,
        "checkpoint_capture_failures": 0,
        "carry_prompts_injected": 0,
        "evidence_injected": 0,
        "evidence_failures": 0,
        "evidence_chars_total": 0,
        "max_evidence_chars_seen": 0,
        "action_effect_transitions_total": 0,
        "action_effect_chars_total": 0,
        "action_effect_failures": 0,
        "probe_results_recorded": 0,
        "probe_noops": 0,
        "probe_effective_actions": 0,
        "click_continuations_exposed": 0,
        "click_continuation_actions": 0,
        "click_continuation_noops": 0,
        "click_continuation_effective": 0,
        "probe_feedback_injected": 0,
        "repeat_guard_blocks": 0,
        "repeat_guard_overrides": 0,
    }
    for payload in metric_payloads:
        metrics = payload.get("metrics", {})
        for key in totals:
            value = int(metrics.get(key, 0) or 0)
            if key == "max_evidence_chars_seen":
                totals[key] = max(totals[key], value)
            else:
                totals[key] += value
    blocked_fraction = (
        totals["blocked_batch_calls"] / totals["triggers"]
        if totals["triggers"]
        else 0.0
    )
    evidence_attempts = (
        totals["evidence_injected"] + totals["evidence_failures"]
    )
    evidence_failure_fraction = (
        totals["evidence_failures"] / evidence_attempts
        if evidence_attempts
        else 0.0
    )
    action_effect_failure_fraction = (
        totals["action_effect_failures"] / totals["evidence_injected"]
        if totals["evidence_injected"]
        else 0.0
    )
    fatal_markers = {
        marker: log_text.count(marker)
        for marker in (
            "FATAL",
            "Traceback (most recent call last)",
            "CUDA error",
            "out of memory",
            "Kernel died",
            "benchmark failed",
        )
    }
    checks = {
        "base_memory_dev_valid": memory_audit["valid"],
        "probe_status_installed": install.get("installed") is True,
        "probe_status_enabled": install.get("enabled") is True,
        "startup_status_logged": "HYPOTHESIS_PROBE_STATUS" in log_text,
        "metric_files_cover_every_game": len(metric_paths) >= game_count,
        "at_least_one_trigger": totals["triggers"] > 0,
        "context_drain_path_exercised": (
            totals["context_drain_triggers"] > 0
        ),
        "no_progress_path_exercised": totals["no_progress_triggers"] > 0,
        "checkpoint_text_captured": totals["checkpoints_captured"] > 0,
        "checkpoint_carry_injected": (
            totals["carry_prompts_injected"] > 0
        ),
        "state_evidence_injected": totals["evidence_injected"] > 0,
        "state_evidence_failure_rate_within_gate": (
            evidence_failure_fraction <= 0.10
        ),
        "state_evidence_bounded": (
            int(totals["max_evidence_chars_seen"]) <= 1_600
        ),
        "action_effect_operator_exercised": (
            totals["action_effect_transitions_total"] > 0
            and totals["action_effect_chars_total"] > 0
        ),
        "action_effect_failure_rate_within_gate": (
            action_effect_failure_fraction <= 0.10
        ),
        "probe_result_recorded": totals["probe_results_recorded"] > 0,
        "probe_result_fed_back": totals["probe_feedback_injected"] > 0,
        "action_contract_was_used": (
            totals["allowed_action_calls"] >= totals["triggers"]
        ),
        "repeat_guard_overrides_bounded": (
            totals["repeat_guard_overrides"]
            <= totals["repeat_guard_blocks"]
        ),
        "click_operator_telemetry_consistent": (
            totals["click_continuation_actions"]
            <= totals["click_continuations_exposed"]
            and (
                totals["click_continuation_noops"]
                + totals["click_continuation_effective"]
            )
            <= totals["click_continuation_actions"]
        ),
        "blocked_batch_fraction_within_gate": (
            blocked_fraction <= maximum_blocked_fraction
        ),
        "every_game_has_actions": all(
            int(game.get("actions", 0)) > 0
            for game in memory_audit.get("games", [])
        ),
        "no_terminal_runtime_markers": not any(fatal_markers.values()),
        "no_competition_submission_command": not re.search(
            r"kaggle\s+competitions\s+submit",
            log_text,
            re.IGNORECASE,
        ),
    }
    checks["no_failed_checks"] = all(checks.values())
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(output_dir),
        "files": {
            path.name: {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in (install_path, *metric_paths, log_paths[0])
        },
        "install_status": install,
        "derived": {
            "games": game_count,
            "metric_files": len(metric_paths),
            "blocked_fraction": blocked_fraction,
            "maximum_blocked_fraction": maximum_blocked_fraction,
            "evidence_failure_fraction": evidence_failure_fraction,
            "action_effect_failure_fraction": (
                action_effect_failure_fraction
            ),
            **totals,
        },
        "fatal_marker_counts": fatal_markers,
        "base_memory_audit": memory_audit,
        "checks": checks,
        "valid": checks["no_failed_checks"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument(
        "--maximum-blocked-fraction",
        type=float,
        default=0.25,
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(
        args.output_dir,
        maximum_blocked_fraction=args.maximum_blocked_fraction,
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
