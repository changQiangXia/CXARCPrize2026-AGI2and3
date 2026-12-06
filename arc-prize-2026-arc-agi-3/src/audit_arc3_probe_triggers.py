"""Audit no-progress probe frequency on the public Tufa 25 x 20 run."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from src.arc3_hypothesis_probe import (
    ProbeConfig,
    simulate_level_trigger_count,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_EVENTS_DIR = (
    ROOT / "external" / "tufa_duck_example_run" / "events"
)
DEFAULT_MEMORY_DEV_DIR = (
    ROOT / "remote_outputs" / "memory_candidate_dev_v3_retry"
)
DEFAULT_MEMORY_VERIFICATION = (
    ROOT / "research" / "ARC3_MEMORY_DEV_V3_VERIFICATION.json"
)
TUFA_COMMIT = "7652836056c59e044f093e3c13ed7438c814169e"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def audit_benchmark(
    benchmark: Path,
    *,
    thresholds: tuple[int, ...] = (40, 50, 60, 90, 120, 150, 180, 240),
    repeat_actions: int = 180,
    max_probes_per_level: int = 2,
) -> dict[str, Any]:
    payload = json.loads(benchmark.read_text(encoding="utf-8"))
    runs = payload.get("game_runs")
    if not isinstance(runs, list):
        raise ValueError("benchmark JSON must contain a game_runs list")

    total_levels = 0
    completed_levels = 0
    total_actions = 0
    for run in runs:
        action_counts = [
            max(0, int(value))
            for value in run.get("actions_per_level", [])
            if int(value) > 0
        ]
        total_levels += len(action_counts)
        completed_levels += min(
            int(run.get("levels_completed", 0)),
            len(action_counts),
        )
        total_actions += sum(action_counts)

    threshold_rows = []
    for threshold in thresholds:
        config = ProbeConfig(
            no_progress_actions=max(1, int(threshold)),
            repeat_actions=repeat_actions,
            max_probes_per_level=max_probes_per_level,
        )
        aggregate = {
            "triggers": 0,
            "on_completed_levels": 0,
            "on_incomplete_levels": 0,
        }
        runs_with_trigger = 0
        for run in runs:
            one = simulate_level_trigger_count(
                run.get("actions_per_level", []),
                int(run.get("levels_completed", 0)),
                config=config,
            )
            for key in aggregate:
                aggregate[key] += int(one[key])
            runs_with_trigger += int(one["triggers"] > 0)
        aggregate.update(
            {
                "threshold_actions": threshold,
                "runs_with_trigger": runs_with_trigger,
                "trigger_rate_per_run": (
                    aggregate["triggers"] / len(runs) if runs else 0.0
                ),
                "incomplete_share": (
                    aggregate["on_incomplete_levels"]
                    / aggregate["triggers"]
                    if aggregate["triggers"]
                    else 0.0
                ),
            }
        )
        threshold_rows.append(aggregate)

    return {
        "source": {
            "repository": "https://github.com/Tufalabs/duck-harness",
            "commit": TUFA_COMMIT,
            "path": str(benchmark),
            "sha256": sha256_file(benchmark),
            "label": payload.get("label"),
            "n_passes": payload.get("n_passes"),
        },
        "coverage": {
            "runs": len(runs),
            "games": len(
                {
                    str(run.get("game_id"))
                    for run in runs
                    if run.get("game_id")
                }
            ),
            "observed_levels": total_levels,
            "completed_levels": completed_levels,
            "incomplete_levels": total_levels - completed_levels,
            "total_actions": total_actions,
        },
        "policy": {
            "repeat_actions": repeat_actions,
            "max_probes_per_level": max_probes_per_level,
        },
        "thresholds": threshold_rows,
    }


def audit_p0_events(events_dir: Path) -> dict[str, Any]:
    files = sorted(events_dir.glob("*_p0_events.jsonl"))
    actions = 0
    changed = 0
    no_op = 0
    level_up = 0
    for path in files:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("type") != "action":
                    continue
                actions += 1
                changed += bool(row.get("board_changed"))
                no_op += row.get("board_changed") is False
                level_up += bool(row.get("level_completed"))
    return {
        "path": str(events_dir),
        "files": len(files),
        "bytes": sum(path.stat().st_size for path in files),
        "actions": actions,
        "board_changed_actions": changed,
        "direct_noop_actions": no_op,
        "level_transitions": level_up,
    }


def audit_memory_dev(
    run_dir: Path,
    verification_path: Path,
    *,
    thresholds: tuple[int, ...] = (40, 50, 60, 90, 120, 150, 180, 240),
    repeat_actions: int = 180,
    max_probes_per_level: int = 2,
) -> dict[str, Any]:
    artifacts = run_dir / "artifacts"
    event_files = sorted(artifacts.glob("*_events.jsonl"))
    runs: list[list[int]] = []
    run_batches: list[dict[int, list[tuple[int, bool]]]] = []
    completed_counts: list[int] = []
    for path in event_files:
        level_actions: dict[int, int] = {}
        level_batch_records: dict[
            int,
            list[tuple[Any, int, bool]],
        ] = {}
        completed: set[int] = set()
        level = 1
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("type") != "action":
                    continue
                level_actions[level] = level_actions.get(level, 0) + 1
                level_batch_records.setdefault(level, []).append(
                    (
                        row.get("analysis_step"),
                        max(1, int(row.get("batch_size") or 1)),
                        bool(row.get("level_completed")),
                    )
                )
                if row.get("level_completed"):
                    completed.add(level)
                    try:
                        level = int(row.get("level"))
                    except (TypeError, ValueError):
                        level += 1
        runs.append(
            [
                level_actions.get(index, 0)
                for index in range(1, level + 1)
            ]
        )
        level_batches: dict[int, list[tuple[int, bool]]] = {}
        for batch_level, records in level_batch_records.items():
            grouped: list[tuple[int, bool]] = []
            current_step = None
            current_count = 0
            current_size = 1
            current_completed = False
            for analysis_step, batch_size, level_completed in records:
                if current_step is None:
                    current_step = analysis_step
                if analysis_step != current_step:
                    grouped.append(
                        (
                            max(current_count, current_size),
                            current_completed,
                        )
                    )
                    current_step = analysis_step
                    current_count = 0
                    current_size = batch_size
                    current_completed = False
                current_count += 1
                current_size = max(current_size, batch_size)
                current_completed = current_completed or level_completed
            if current_count:
                grouped.append(
                    (
                        max(current_count, current_size),
                        current_completed,
                    )
                )
            level_batches[batch_level] = grouped
        run_batches.append(level_batches)
        completed_counts.append(len(completed))

    threshold_rows = []
    for threshold in thresholds:
        config = ProbeConfig(
            no_progress_actions=max(1, int(threshold)),
            repeat_actions=repeat_actions,
            max_probes_per_level=max_probes_per_level,
        )
        aggregate = {
            "triggers": 0,
            "on_completed_levels": 0,
            "on_incomplete_levels": 0,
        }
        games_with_trigger = 0
        next_batch_sizes: list[int] = []
        for counts, _completed, batches_by_level in zip(
            runs,
            completed_counts,
            run_batches,
        ):
            game_triggers = 0
            for level, batches in batches_by_level.items():
                cumulative = 0
                probes = 0
                level_completed = False
                first_trigger_index = None
                for index, (batch_size, complete) in enumerate(batches):
                    cumulative += batch_size
                    level_completed = level_completed or complete
                    if complete:
                        break
                    if (
                        probes < config.max_probes_per_level
                        and cumulative
                        >= threshold + probes * config.repeat_actions
                    ):
                        if first_trigger_index is None:
                            first_trigger_index = index
                        probes += 1
                game_triggers += probes
                if level_completed:
                    aggregate["on_completed_levels"] += probes
                else:
                    aggregate["on_incomplete_levels"] += probes
                if first_trigger_index is None:
                    continue
                batches = batches_by_level.get(level, [])
                if first_trigger_index + 1 < len(batches):
                    next_batch_sizes.append(
                        batches[first_trigger_index + 1][0]
                    )
                else:
                    next_batch_sizes.append(0)
            aggregate["triggers"] += game_triggers
            games_with_trigger += int(game_triggers > 0)
        aggregate.update(
            {
                "threshold_actions": threshold,
                "games_with_trigger": games_with_trigger,
                "trigger_rate_per_game": (
                    aggregate["triggers"] / len(runs) if runs else 0.0
                ),
                "next_batch_sizes": next_batch_sizes,
                "next_batch_multi_action": sum(
                    size > 1 for size in next_batch_sizes
                ),
            }
        )
        threshold_rows.append(aggregate)

    context_drains = None
    if verification_path.is_file():
        verification = json.loads(
            verification_path.read_text(encoding="utf-8")
        )
        context_drains = verification.get("marker_counts", {}).get("pinned")
    return {
        "run_dir": str(run_dir),
        "event_files": len(event_files),
        "equipped_games": len(runs),
        "context_drains": context_drains,
        "policy": {
            "repeat_actions": repeat_actions,
            "max_probes_per_level": max_probes_per_level,
        },
        "thresholds": threshold_rows,
    }


def render_markdown(report: dict[str, Any]) -> str:
    coverage = report["coverage"]
    lines = [
        "# ARC-AGI-3 Hypothesis-Probe Trigger Audit",
        "",
        "Source: public Tufa Duck `example-run` benchmark.",
        "",
        f"- Benchmark SHA-256: `{report['source']['sha256']}`",
        f"- Runs: `{coverage['runs']}`",
        f"- Games: `{coverage['games']}`",
        f"- Observed levels: `{coverage['observed_levels']}`",
        f"- Completed / incomplete: `{coverage['completed_levels']}` / "
        f"`{coverage['incomplete_levels']}`",
        f"- Total actions: `{coverage['total_actions']}`",
        "",
        "## No-progress checkpoint frequency",
        "",
        "| First trigger | Repeat | Triggers | On completed | On incomplete | "
        "Runs triggered | Trigger/run | Incomplete share |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["thresholds"]:
        lines.append(
            f"| {row['threshold_actions']} | "
            f"{report['policy']['repeat_actions']} | "
            f"{row['triggers']} | {row['on_completed_levels']} | "
            f"{row['on_incomplete_levels']} | "
            f"{row['runs_with_trigger']} | "
            f"{row['trigger_rate_per_run']:.3f} | "
            f"{row['incomplete_share']:.3f} |"
        )
    p0 = report["p0_events"]
    lines.extend(
        [
            "",
            "## P0 event sanity",
            "",
            f"- Event files: `{p0['files']}`",
            f"- Actions: `{p0['actions']}`",
            f"- Board-changing actions: `{p0['board_changed_actions']}`",
            f"- Direct no-ops: `{p0['direct_noop_actions']}`",
            f"- Level transitions: `{p0['level_transitions']}`",
            "",
            "## Current memory-dev trigger coverage",
            "",
            f"- Games: `{report['memory_dev']['equipped_games']}`",
            f"- Context drains: `{report['memory_dev']['context_drains']}`",
            "",
            "| First trigger | Triggers | On completed | On incomplete | "
            "Games triggered | Trigger/game | Next batch >1 |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["memory_dev"]["thresholds"]:
        lines.append(
            f"| {row['threshold_actions']} | {row['triggers']} | "
            f"{row['on_completed_levels']} | "
            f"{row['on_incomplete_levels']} | "
            f"{row['games_with_trigger']} | "
            f"{row['trigger_rate_per_game']:.3f} | "
            f"{row['next_batch_multi_action']} |"
        )
    lines.extend(
        [
            "",
            "The selected 50-action threshold executes the no-progress path in "
            "the current short dev while staying near one trigger per run on "
            "the public corpus. Context-drain triggers provide additional "
            "coverage. This is supporting evidence for observability, not a "
            "score-lift claim.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=DEFAULT_BENCHMARK,
    )
    parser.add_argument(
        "--events-dir",
        type=Path,
        default=DEFAULT_EVENTS_DIR,
    )
    parser.add_argument(
        "--memory-dev-dir",
        type=Path,
        default=DEFAULT_MEMORY_DEV_DIR,
    )
    parser.add_argument(
        "--memory-verification",
        type=Path,
        default=DEFAULT_MEMORY_VERIFICATION,
    )
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-markdown", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit_benchmark(args.benchmark)
    report["p0_events"] = audit_p0_events(args.events_dir)
    report["memory_dev"] = audit_memory_dev(
        args.memory_dev_dir,
        args.memory_verification,
    )
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(rendered, encoding="utf-8")
    if args.output_markdown:
        args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
        args.output_markdown.write_text(
            render_markdown(report),
            encoding="utf-8",
        )
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
