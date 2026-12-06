"""Fail-closed audit for a downloaded ARC3 prediction-gate dev run."""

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


REQUIRED_CANARIES = (
    "missing_prediction_zero_actions",
    "malformed_prediction_zero_actions",
    "mismatch_stops_remaining_batch",
    "matching_batch_executes_all_steps",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit(output_dir: Path, *, minimum_coverage: float = 0.90) -> dict:
    output_dir = output_dir.resolve()
    status_path = output_dir / "prediction_gate_status.json"
    metrics_path = output_dir / "prediction_gate_metrics.json"
    self_test_path = output_dir / "prediction_gate_self_test.json"
    log_paths = sorted(output_dir.glob("*memory-predgate-candidate*.log"))
    missing = [
        str(path)
        for path in (status_path, metrics_path, self_test_path, *log_paths)
        if not path.is_file()
    ]
    if len(log_paths) != 1:
        raise ValueError(f"expected one prediction-gate kernel log, found {len(log_paths)}")
    if missing:
        raise FileNotFoundError(f"missing prediction-gate artifacts: {missing}")

    status = json.loads(status_path.read_text())
    metrics = json.loads(metrics_path.read_text())
    self_test = json.loads(self_test_path.read_text())
    log_entries = json.loads(log_paths[0].read_text())
    log_text = "\n".join(str(entry.get("data", "")) for entry in log_entries)
    memory_audit = audit_memory_dev(output_dir)
    total_environment_actions = sum(
        int(game.get("actions", 0)) for game in memory_audit["games"]
    )
    action_steps = int(metrics.get("action_steps", 0))
    matched_steps = int(metrics.get("matched_steps", 0))
    mismatched_steps = int(metrics.get("mismatched_steps", 0))
    rejected_calls = int(metrics.get("rejected_prediction_calls", 0))
    coverage = (
        matched_steps / (action_steps + rejected_calls)
        if action_steps + rejected_calls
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
        "gate_status_installed": status.get("installed") is True,
        "gate_status_enabled": status.get("enabled") is True,
        "startup_status_logged": "ARC3_PREDICTION_GATE_STATUS" in log_text,
        "startup_self_test_logged": (
            "ARC3_PREDICTION_GATE_SELF_TEST" in log_text
        ),
        "all_startup_canaries_pass": self_test.get("ok") is True
        and all(self_test.get(name) is True for name in REQUIRED_CANARIES),
        "metrics_have_executed_steps": action_steps > 0,
        "metrics_counts_are_consistent": (
            matched_steps + mismatched_steps == action_steps
        ),
        "metrics_do_not_exceed_environment_actions": (
            action_steps <= total_environment_actions
        ),
        "prediction_coverage_meets_smoke_gate": coverage >= minimum_coverage,
        "every_game_has_actions": all(
            int(game.get("actions", 0)) > 0
            for game in memory_audit["games"]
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
            for path in (status_path, metrics_path, self_test_path, log_paths[0])
        },
        "gate_status": status,
        "gate_metrics": metrics,
        "startup_self_test": self_test,
        "derived": {
            "environment_actions": total_environment_actions,
            "gate_action_steps": action_steps,
            "matched_steps": matched_steps,
            "mismatched_steps": mismatched_steps,
            "rejected_prediction_calls": rejected_calls,
            "coverage": coverage,
            "minimum_coverage": minimum_coverage,
        },
        "fatal_marker_counts": fatal_markers,
        "base_memory_audit": memory_audit,
        "checks": checks,
        "valid": checks["no_failed_checks"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--minimum-coverage", type=float, default=0.90)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(
        args.output_dir,
        minimum_coverage=args.minimum_coverage,
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
