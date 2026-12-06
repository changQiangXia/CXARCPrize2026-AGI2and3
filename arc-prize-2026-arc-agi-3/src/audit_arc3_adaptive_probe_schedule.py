"""Audit an adaptive early-stagnation goal-reset checkpoint schedule."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from src.arc3_hypothesis_probe import (
    HypothesisProbeController,
    ProbeConfig,
    summarize_action_pattern,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_ADAPTIVE_GOAL_RESET_SCHEDULE_AUDIT.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_ADAPTIVE_GOAL_RESET_SCHEDULE_AUDIT.md"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _action_id(history_item: dict[str, Any]) -> str:
    action = history_item.get("action") or {}
    if isinstance(action, dict):
        return str(action.get("id") or action.get("name") or "")
    return str(action or "")


def level_sequences(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Reconstruct per-level action sequences and completion labels."""

    rows = []
    for run_index, run in enumerate(
        payload.get("game_runs") or []
    ):
        actions = [_action_id(item) for item in run.get("history") or []]
        position = 0
        completed_levels = int(run.get("levels_completed") or 0)
        for level, raw_count in enumerate(
            run.get("actions_per_level") or [],
            start=1,
        ):
            count = int(raw_count)
            if count <= 0:
                continue
            sequence = actions[position : position + count]
            if len(sequence) != count:
                raise ValueError(
                    f"{run.get('game_id')} level {level}: expected "
                    f"{count} actions, found {len(sequence)}"
                )
            position += count
            rows.append(
                {
                    "game_id": str(run.get("game_id") or ""),
                    "run_index": run_index,
                    "level": level,
                    "completed": level <= completed_levels,
                    "actions": sequence,
                }
            )
    return rows


def _configs() -> dict[str, ProbeConfig]:
    return {
        "fixed_60": ProbeConfig(
            no_progress_actions=60,
            repeat_actions=180,
            max_probes_per_level=2,
            adaptive_schedule_enabled=False,
        ),
        "fixed_120": ProbeConfig(
            no_progress_actions=120,
            repeat_actions=180,
            max_probes_per_level=2,
            adaptive_schedule_enabled=False,
        ),
        "adaptive_60_else_120": ProbeConfig(
            no_progress_actions=120,
            repeat_actions=180,
            max_probes_per_level=2,
            adaptive_schedule_enabled=True,
            adaptive_early_actions=60,
            adaptive_window=32,
            adaptive_max_entropy=0.45,
            adaptive_min_bigram_repeat=0.70,
        ),
    }


def simulate_schedule(
    levels: Iterable[dict[str, Any]],
    config: ProbeConfig,
) -> dict[str, Any]:
    """Simulate the exact controller state machine over recorded levels."""

    trigger_rows = []
    level_rows = []
    for level in levels:
        controller = HypothesisProbeController(config)
        level_triggers = []
        for action_num, _ in enumerate(level["actions"], start=1):
            reason = controller.before_turn(
                {"end_action_num": action_num, "level": 1},
                action_sequence=level["actions"][:action_num],
            )
            if reason is None:
                continue
            pattern = summarize_action_pattern(
                level["actions"][:action_num],
                window=config.adaptive_window,
                max_entropy=config.adaptive_max_entropy,
                min_bigram_repeat=config.adaptive_min_bigram_repeat,
            )
            row = {
                "game_id": level["game_id"],
                "run_index": level["run_index"],
                "level": level["level"],
                "completed": bool(level["completed"]),
                "action_num": action_num,
                "reason": reason,
                "stagnant": bool(pattern["stagnant"]),
                "normalized_entropy": float(
                    pattern["normalized_entropy"]
                ),
                "bigram_repeat_fraction": float(
                    pattern["bigram_repeat_fraction"]
                ),
                "threshold_source": (
                    controller.last_no_progress_threshold_source
                ),
            }
            trigger_rows.append(row)
            level_triggers.append(row)
        level_rows.append(
            {
                "game_id": level["game_id"],
                "run_index": level["run_index"],
                "level": level["level"],
                "completed": bool(level["completed"]),
                "actions": len(level["actions"]),
                "triggers": len(level_triggers),
            }
        )

    completed = [row for row in trigger_rows if row["completed"]]
    incomplete = [row for row in trigger_rows if not row["completed"]]
    completed_levels = {
        (row["game_id"], row["level"])
        for row in level_rows
        if row["completed"] and row["triggers"]
    }
    incomplete_levels = {
        (row["game_id"], row["level"])
        for row in level_rows
        if not row["completed"] and row["triggers"]
    }
    return {
        "triggers": len(trigger_rows),
        "on_completed_levels": len(completed),
        "on_incomplete_levels": len(incomplete),
        "completed_levels_triggered": len(completed_levels),
        "incomplete_levels_triggered": len(incomplete_levels),
        "games_with_trigger": len(
            {
                (row["game_id"], row["level"])
                for row in trigger_rows
            }
        ),
        "early_triggers": sum(
            row["threshold_source"] == "adaptive_early"
            for row in trigger_rows
        ),
        "early_completed_triggers": sum(
            row["threshold_source"] == "adaptive_early"
            and row["completed"]
            for row in trigger_rows
        ),
        "early_incomplete_triggers": sum(
            row["threshold_source"] == "adaptive_early"
            and not row["completed"]
            for row in trigger_rows
        ),
        "trigger_rows": trigger_rows,
        "level_rows": level_rows,
    }


def audit_benchmark_payload(payload: dict[str, Any]) -> dict[str, Any]:
    levels = level_sequences(payload)
    policies = {
        name: simulate_schedule(levels, config)
        for name, config in _configs().items()
    }
    fixed = policies["fixed_120"]
    adaptive = policies["adaptive_60_else_120"]
    fixed_incomplete_levels = {
        (row["game_id"], row["level"])
        for row in fixed["level_rows"]
        if not row["completed"] and row["triggers"]
    }
    adaptive_incomplete_levels = {
        (row["game_id"], row["level"])
        for row in adaptive["level_rows"]
        if not row["completed"] and row["triggers"]
    }
    fixed_completed_levels = {
        (row["game_id"], row["level"])
        for row in fixed["level_rows"]
        if row["completed"] and row["triggers"]
    }
    adaptive_completed_levels = {
        (row["game_id"], row["level"])
        for row in adaptive["level_rows"]
        if row["completed"] and row["triggers"]
    }
    return {
        "coverage": {
            "runs": len(payload.get("game_runs") or []),
            "games": len(
                {
                    str(run.get("game_id") or "")
                    for run in payload.get("game_runs") or []
                }
            ),
            "levels": len(levels),
            "completed_levels": sum(row["completed"] for row in levels),
            "incomplete_levels": sum(
                not row["completed"] for row in levels
            ),
            "actions": sum(len(row["actions"]) for row in levels),
        },
        "policy": {
            "early_actions": 60,
            "fallback_actions": 120,
            "repeat_actions": 180,
            "max_probes_per_level": 2,
            "adaptive_window": 32,
            "maximum_normalized_entropy": 0.45,
            "minimum_bigram_repeat_fraction": 0.70,
        },
        "policies": policies,
        "comparison_adaptive_vs_fixed_120": {
            "additional_incomplete_levels": len(
                adaptive_incomplete_levels - fixed_incomplete_levels
            ),
            "additional_completed_levels": len(
                adaptive_completed_levels - fixed_completed_levels
            ),
            "incomplete_coverage_gain": (
                len(adaptive_incomplete_levels)
                - len(fixed_incomplete_levels)
            ),
            "completed_interrupt_increase": (
                len(adaptive_completed_levels)
                - len(fixed_completed_levels)
            ),
        },
        "claim_boundary": (
            "Recorded Qwen3.6 action histories establish checkpoint exposure "
            "and stagnation enrichment only. They do not measure whether a "
            "goal-reset prompt improves completion under the production model."
        ),
    }


def audit_p0_events(events_dir: Path) -> dict[str, Any]:
    """Validate the early gate against actual board-change telemetry."""

    checkpoints = []
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        level_actions: list[str] = []
        recent_effects: list[dict[str, Any]] = []
        level_checkpoints: dict[int, list[dict[str, Any]]] = defaultdict(list)
        current_level = 1
        action_num = 0
        completed = False

        def finish_level() -> None:
            for row in level_checkpoints.get(current_level, []):
                row["eventual_level_completion"] = completed
                checkpoints.append(row)

        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("type") != "action":
                    continue
                action_num += 1
                level_actions.append(
                    str(
                        row.get("action_display")
                        or row.get("action_name")
                        or ""
                    )
                )
                recent_effects.append(row)
                recent_effects = recent_effects[-32:]
                if action_num in {60, 120}:
                    pattern = summarize_action_pattern(
                        level_actions,
                        window=32,
                        max_entropy=0.45,
                        min_bigram_repeat=0.70,
                    )
                    unique_boards = len(
                        {
                            str(effect.get("board_ascii") or "")
                            for effect in recent_effects
                        }
                    )
                    level_checkpoints[current_level].append(
                        {
                            "game": path.name.split("-", 1)[0],
                            "level": current_level,
                            "action_num": action_num,
                            "stagnant": bool(pattern["stagnant"]),
                            "normalized_entropy": float(
                                pattern["normalized_entropy"]
                            ),
                            "bigram_repeat_fraction": float(
                                pattern["bigram_repeat_fraction"]
                            ),
                            "recent_noop_fraction": sum(
                                effect.get("board_changed") is False
                                for effect in recent_effects
                            )
                            / len(recent_effects),
                            "recent_unique_board_fraction": (
                                unique_boards / len(recent_effects)
                            ),
                        }
                    )
                if row.get("level_completed"):
                    completed = True
                    finish_level()
                    level_checkpoints.pop(current_level, None)
                    current_level += 1
                    level_actions = []
                    recent_effects = []
                    action_num = 0
                    completed = False
        finish_level()

    by_threshold = {}
    for threshold in (60, 120):
        selected = [
            row
            for row in checkpoints
            if row["action_num"] == threshold
        ]
        by_threshold[str(threshold)] = {
            "checkpoints": len(selected),
            "completed": sum(
                row["eventual_level_completion"] for row in selected
            ),
            "incomplete": sum(
                not row["eventual_level_completion"] for row in selected
            ),
            "stagnant_gate": {
                "checkpoints": sum(row["stagnant"] for row in selected),
                "mean_recent_noop_fraction": (
                    sum(
                        row["recent_noop_fraction"]
                        for row in selected
                        if row["stagnant"]
                    )
                    / max(
                        1,
                        sum(row["stagnant"] for row in selected),
                    )
                ),
                "mean_recent_unique_board_fraction": (
                    sum(
                        row["recent_unique_board_fraction"]
                        for row in selected
                        if row["stagnant"]
                    )
                    / max(
                        1,
                        sum(row["stagnant"] for row in selected),
                    )
                ),
            },
            "nonstagnant_gate": {
                "checkpoints": sum(not row["stagnant"] for row in selected),
                "mean_recent_noop_fraction": (
                    sum(
                        row["recent_noop_fraction"]
                        for row in selected
                        if not row["stagnant"]
                    )
                    / max(
                        1,
                        sum(not row["stagnant"] for row in selected),
                    )
                ),
                "mean_recent_unique_board_fraction": (
                    sum(
                        row["recent_unique_board_fraction"]
                        for row in selected
                        if not row["stagnant"]
                    )
                    / max(
                        1,
                        sum(not row["stagnant"] for row in selected),
                    )
                ),
            },
        }
    return {
        "files": len(list(events_dir.glob("*_p0_events.jsonl"))),
        "checkpoints": checkpoints,
        "by_threshold": by_threshold,
        "claim_boundary": (
            "The P0 panel has one trajectory per game; it validates that the "
            "action-pattern gate enriches for visible no-ops, not score lift."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    coverage = report["coverage"]
    lines = [
        "# ARC3 Adaptive Goal-Reset Schedule Audit",
        "",
        f"- Benchmark SHA-256: `{report['source']['benchmark_sha256']}`",
        f"- Runs / games: `{coverage['runs']}` / `{coverage['games']}`",
        f"- Levels completed / incomplete: "
        f"`{coverage['completed_levels']}` / "
        f"`{coverage['incomplete_levels']}`",
        f"- Actions: `{coverage['actions']}`",
        "",
        "## Checkpoint exposure",
        "",
        "| Policy | Triggers | On completed | On incomplete | "
        "Completed levels touched | Incomplete levels touched |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name in ("fixed_60", "fixed_120", "adaptive_60_else_120"):
        policy = report["policies"][name]
        lines.append(
            f"| `{name}` | {policy['triggers']} | "
            f"{policy['on_completed_levels']} | "
            f"{policy['on_incomplete_levels']} | "
            f"{policy['completed_levels_triggered']} | "
            f"{policy['incomplete_levels_triggered']} |"
        )
    comparison = report["comparison_adaptive_vs_fixed_120"]
    lines.extend(
        [
            "",
            "Adaptive early trigger versus fixed 120:",
            "",
            f"- Additional incomplete levels touched: "
            f"`{comparison['additional_incomplete_levels']}`",
            f"- Additional completed levels touched: "
            f"`{comparison['additional_completed_levels']}`",
            f"- Early triggers: "
            f"`{report['policies']['adaptive_60_else_120']['early_triggers']}`",
            "",
            "## P0 visible-stagnation sanity check",
            "",
            "| First checkpoint | Gate | Checkpoints | Mean recent no-op | "
            "Mean unique boards |",
            "|---:|---|---:|---:|---:|",
        ]
    )
    for threshold in ("60", "120"):
        threshold_report = report["p0_events"]["by_threshold"][threshold]
        for gate in ("stagnant_gate", "nonstagnant_gate"):
            row = threshold_report[gate]
            lines.append(
                f"| {threshold} | `{gate}` | {row['checkpoints']} | "
                f"{row['mean_recent_noop_fraction']:.3f} | "
                f"{row['mean_recent_unique_board_fraction']:.3f} |"
            )
    lines.extend(
        [
            "",
            "The adaptive rule delays the first checkpoint from 60 to 120 "
            "unless recent actions are both low-entropy and bigram-repetitive. "
            "This is evidence for a better-timed intervention, not evidence "
            "that the intervention improves score.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(args.benchmark.read_text(encoding="utf-8"))
    report = audit_benchmark_payload(payload)
    report["source"] = {
        "benchmark": str(args.benchmark),
        "benchmark_sha256": _sha256(args.benchmark),
        "events": str(args.events),
    }
    report["p0_events"] = audit_p0_events(args.events)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(rendered, encoding="utf-8")
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
