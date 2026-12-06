"""Fail-closed audit for the downloaded ARC3 solved-level-memory dev run."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_jsonl(path: Path) -> tuple[int, int, list[dict]]:
    records = []
    malformed = 0
    with path.open(errors="replace") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                malformed += 1
    return len(records), malformed, records


def audit(output_dir: Path) -> dict:
    benchmark_path = output_dir / "benchmark.json"
    status_path = output_dir / "solved_level_memory_status.json"
    log_paths = sorted(
        output_dir.glob("*candidate*.log")
    )
    required = [benchmark_path, status_path, *log_paths]
    missing = [str(path) for path in required if not path.is_file()]
    if len(log_paths) != 1:
        raise ValueError(f"expected one kernel log, found {len(log_paths)}")
    if missing:
        raise FileNotFoundError(f"missing required files: {missing}")

    benchmark = json.loads(benchmark_path.read_text())
    runs = benchmark.get("game_runs", [])
    game_ids = [run["game_id"] for run in runs]
    status = json.loads(status_path.read_text())
    log_entries = json.loads(log_paths[0].read_text())
    log_text = "\n".join(str(entry.get("data", "")) for entry in log_entries)

    game_reports = []
    event_errors = []
    request_errors = []
    for run in runs:
        game_id = run["game_id"]
        events_path = output_dir / "artifacts" / f"{game_id}_p0_events.jsonl"
        requests_path = output_dir / f"{game_id}_p0_requests.jsonl"
        prompt_path = output_dir / "prompts" / f"{game_id}_p0.log"
        missing_game = [
            str(path)
            for path in (events_path, requests_path, prompt_path)
            if not path.is_file()
        ]
        if missing_game:
            event_errors.append(
                {"game_id": game_id, "missing": missing_game}
            )
            continue
        event_count, event_bad, events = parse_jsonl(events_path)
        request_count, request_bad, _ = parse_jsonl(requests_path)
        action_count = sum(event.get("type") == "action" for event in events)
        if event_bad:
            event_errors.append(
                {"game_id": game_id, "malformed_lines": event_bad}
            )
        if request_bad:
            request_errors.append(
                {"game_id": game_id, "malformed_lines": request_bad}
            )
        if action_count == 0:
            event_errors.append({"game_id": game_id, "actions": 0})
        game_reports.append(
            {
                "game_id": game_id,
                "benchmark_state": run.get("state"),
                "levels_completed": run.get("levels_completed"),
                "number_of_levels": run.get("number_of_levels"),
                "final_score": run.get("final_score"),
                "events": event_count,
                "requests": request_count,
                "actions": action_count,
                "prompt_bytes": prompt_path.stat().st_size,
            }
        )

    marker_counts = {
        "installed_status": log_text.count("SOLVED_LEVEL_MEMORY_STATUS"),
        "recorded": log_text.count(
            "SOLVED_LEVEL_MEMORY recorded level="
        ),
        "asked": log_text.count("SOLVED_LEVEL_MEMORY asked level="),
        "rule_captured": log_text.count(
            "SOLVED_LEVEL_MEMORY rule captured level="
        ),
        "pinned": log_text.count("SOLVED_LEVEL_MEMORY pinned:"),
    }
    fatal_markers = (
        "FATAL",
        "Traceback (most recent call last)",
        "CUDA error",
        "out of memory",
        "OOM",
        "Kernel died",
        "benchmark failed",
    )
    fatal_counts = {
        marker: log_text.count(marker) for marker in fatal_markers
    }
    zero_byte_files = sorted(
        str(path.relative_to(output_dir))
        for path in output_dir.rglob("*")
        if path.is_file() and path.stat().st_size == 0
    )
    checks = {
        "ten_unique_games": len(runs) == 10 and len(set(game_ids)) == 10,
        "all_game_artifacts_present": not event_errors,
        "all_event_jsonl_valid": not event_errors,
        "all_request_jsonl_valid": not request_errors,
        "every_game_has_actions": all(
            game["actions"] > 0 for game in game_reports
        ),
        "memory_installed": status.get("installed") is True,
        "memory_enabled": status.get("enabled") is True,
        "level_recorded": marker_counts["recorded"] > 0,
        "memory_queried": marker_counts["asked"] > 0,
        "context_trim_injection": marker_counts["pinned"] > 0,
        "no_fatal_runtime_markers": not any(fatal_counts.values()),
        "normal_benchmark_summary": "started:" in log_text
        and "ended:" in log_text
        and "runs:      10" in log_text,
        "notebook_conversion_completed": "__results__.html" in log_text,
        "no_zero_byte_files": not zero_byte_files,
    }
    checks["no_failed_checks"] = all(checks.values())
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(output_dir.resolve()),
        "summary": {
            "games": len(runs),
            "won": sum(run.get("state") in {"won", "WIN"} for run in runs),
            "mean_score": sum(
                float(run.get("final_score", 0.0)) for run in runs
            )
            / max(1, len(runs)),
            "total_actions": sum(game["actions"] for game in game_reports),
            "total_requests": sum(
                game["requests"] for game in game_reports
            ),
        },
        "memory": status,
        "marker_counts": marker_counts,
        "fatal_counts": fatal_counts,
        "games": game_reports,
        "artifact_errors": {
            "events": event_errors,
            "requests": request_errors,
            "zero_byte_files": zero_byte_files,
        },
        "files": {
            path.name: {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in (benchmark_path, status_path, log_paths[0])
        },
        "checks": checks,
        "valid": checks["no_failed_checks"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(args.output_dir)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
