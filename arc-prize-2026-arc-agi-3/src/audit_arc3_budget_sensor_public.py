"""Audit prospective budget reminders over recorded public ARC3 games.

The audit is retrospective and read-only.  It does not train a model, call a
model, submit, or use hidden games.  For each level attempt it detects a
shrinking edge counter from the first observed action prefix, then records when
the prefix-only estimate first falls inside a low-budget band.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc3_budget_sensor import (
    CounterTrack,
    MIN_PREFIX_FRAMES,
    _fit,
    longest_run,
    pick_counter_track,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = ROOT / "remote_outputs"
DEFAULT_JSON = ROOT / "research" / "ARC3_BUDGET_SENSOR_PUBLIC_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_BUDGET_SENSOR_PUBLIC_20261031.md"
DETECTION_PREFIX = 12
LOW_BUDGET_THRESHOLD = 10
MIN_CONFIDENCE = 0.75


def _event_frames(path: Path) -> list[dict[str, Any]]:
    events = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            event = json.loads(line)
            if event.get("type") in {"initial", "action"}:
                events.append(event)
    return events


def split_attempts(
    path: Path,
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Split an event stream into resettable same-level attempts."""
    attempts: list[dict[str, Any]] = []
    frames: list[np.ndarray] = []
    levels: list[Any] = []
    actions: list[str] = []
    level: Any = None
    end_reason = "file_end"

    def close() -> None:
        nonlocal frames, levels, actions, end_reason
        if frames:
            attempts.append(
                {
                    "path": str(path),
                    "game": path.name.split("-", 1)[0],
                    "level": level,
                    "frames": frames,
                    "levels": levels,
                    "actions": actions,
                    "end_reason": end_reason,
                }
            )
        frames = []
        levels = []
        actions = []
        end_reason = "file_end"

    for event in events:
        current_level = event.get("level")
        frame = np.asarray(event["board"], dtype=np.int16)
        terminal = bool(
            event.get("game_over")
            or event.get("level_completed")
            or event.get("run_complete")
        )
        reset = event.get("action_display") == "RESET"
        if level is None:
            level = current_level
            frames = [frame]
            levels = [current_level]
            actions = []
            continue
        if current_level != level or reset:
            close()
            level = current_level
            frames = [frame]
            levels = [current_level]
            actions = []
            continue
        if event.get("type") == "action":
            frames.append(frame)
            levels.append(current_level)
            actions.append(str(event.get("action_display") or ""))
        if terminal:
            if event.get("game_over"):
                end_reason = "game_over"
            elif event.get("level_completed"):
                end_reason = "level_completed"
            elif event.get("run_complete"):
                end_reason = "run_complete"
            close()
            level = None
    close()
    return attempts


def _line_count(frame: np.ndarray, track: CounterTrack) -> int:
    if track.orientation == "row":
        line = frame[track.index, :]
    else:
        line = frame[:, track.index]
    return longest_run(line, track.color)


def _remaining_from_track(
    frames: list[np.ndarray],
    track: CounterTrack,
    observed_actions: int,
) -> dict[str, Any] | None:
    prefix = frames[: observed_actions + 1]
    if len(prefix) < MIN_PREFIX_FRAMES:
        return None
    values = np.asarray(
        [_line_count(frame, track) for frame in prefix],
        dtype=float,
    )
    changes = np.diff(values)
    nonzero = [int(delta) for delta in changes if delta]
    if (
        len(nonzero) < 3
        or any(delta > 0 for delta in nonzero)
        or sum(changes == 0) > max(2, len(changes) // 4)
    ):
        return None
    magnitudes = [-delta for delta in nonzero]
    quantum = max(1, int(round(statistics.median(magnitudes))))
    accepted = sum(abs(magnitude - quantum) <= 1 for magnitude in magnitudes)
    consistency = accepted / len(changes)
    if consistency < 0.70:
        return None
    slope, _, r2 = _fit(values)
    if slope >= 0 or r2 < 0.95:
        return None
    remaining = max(0, int(math.ceil(values[-1] / max(1e-9, -slope))))
    confidence = min(
        1.0,
        max(
            0.0,
            (
                min(1.0, (len(prefix) - MIN_PREFIX_FRAMES + 1) / 6.0)
                * consistency
                * r2
            ),
        ),
    )
    return {
        "remaining_actions": remaining,
        "confidence": confidence,
        "count": int(values[-1]),
        "slope": float(slope),
    }


def first_low_budget_trigger(
    attempt: dict[str, Any],
) -> dict[str, Any] | None:
    frames = attempt["frames"]
    if len(frames) < MIN_PREFIX_FRAMES + 1:
        return None
    detect_frames = frames[: min(DETECTION_PREFIX, len(frames))]
    track = pick_counter_track(detect_frames)
    if track is None:
        return None
    action_count = len(frames) - 1
    for observed_actions in range(MIN_PREFIX_FRAMES - 1, action_count):
        estimate = _remaining_from_track(frames, track, observed_actions)
        if estimate is None:
            continue
        if (
            estimate["remaining_actions"] > LOW_BUDGET_THRESHOLD
            or estimate["confidence"] < MIN_CONFIDENCE
        ):
            continue
        actions_after = action_count - observed_actions
        post_actions = attempt["actions"][observed_actions:]
        post_changes = []
        for index in range(observed_actions, action_count):
            before = frames[index]
            after = frames[index + 1]
            if before.shape != after.shape:
                post_changes.append(True)
                continue
            height, width = before.shape
            if height > 8 and width > 8:
                changed = not np.array_equal(
                    before[4:-4, 4:-4],
                    after[4:-4, 4:-4],
                )
            else:
                changed = not np.array_equal(before, after)
            post_changes.append(bool(changed))
        return {
            "trigger_action": observed_actions,
            "remaining_actions": estimate["remaining_actions"],
            "confidence": estimate["confidence"],
            "count": estimate["count"],
            "slope": estimate["slope"],
            "actions_after_trigger": actions_after,
            "underpredicted_by_more_than_2": (
                actions_after > estimate["remaining_actions"] + 2
            ),
            "post_trigger": {
                "actions": len(post_actions),
                "action_sequence": list(post_actions),
                "unique_actions": len(set(post_actions)),
                "exact_repeat_rate": (
                    statistics.mean(
                        left == right
                        for left, right in zip(
                            post_actions,
                            post_actions[1:],
                        )
                    )
                    if len(post_actions) > 1
                    else 0.0
                ),
                "interior_change_rate": (
                    statistics.mean(post_changes) if post_changes else None
                ),
            },
            "track": track.as_dict(),
        }
    return None


def _summary(
    attempts: list[dict[str, Any]],
    triggers: list[dict[str, Any]],
) -> dict[str, Any]:
    trigger_attempt_ids = {
        (trigger["path"], trigger["attempt_index"])
        for trigger in triggers
    }
    with_actions = [attempt for attempt in attempts if len(attempt["frames"]) >= 5]
    after = [trigger["actions_after_trigger"] for trigger in triggers]
    repeat_rates = [
        trigger["post_trigger"]["exact_repeat_rate"]
        for trigger in triggers
    ]
    change_rates = [
        trigger["post_trigger"]["interior_change_rate"]
        for trigger in triggers
        if trigger["post_trigger"]["interior_change_rate"] is not None
    ]
    return {
        "attempts": len(attempts),
        "attempts_with_5_frames": len(with_actions),
        "trigger_attempts": len(trigger_attempt_ids),
        "trigger_rate": len(trigger_attempt_ids) / max(1, len(with_actions)),
        "triggers": len(triggers),
        "median_actions_after_trigger": (
            statistics.median(after) if after else None
        ),
        "mean_actions_after_trigger": statistics.mean(after) if after else None,
        "underpredicted_by_more_than_2": sum(
            trigger["underpredicted_by_more_than_2"]
            for trigger in triggers
        ),
        "mean_post_trigger_repeat_action_rate": (
            statistics.mean(repeat_rates) if repeat_rates else None
        ),
        "mean_post_trigger_interior_change_rate": (
            statistics.mean(change_rates) if change_rates else None
        ),
        "end_reasons": dict(
            Counter(trigger["end_reason"] for trigger in triggers)
        ),
    }


def build_report(remote_root: Path) -> dict[str, Any]:
    files = sorted(remote_root.rglob("artifacts/*_p0_events.jsonl"))
    attempts: list[dict[str, Any]] = []
    triggers: list[dict[str, Any]] = []
    for path in files:
        for attempt_index, attempt in enumerate(split_attempts(path, _event_frames(path))):
            attempts.append(attempt)
            trigger = first_low_budget_trigger(attempt)
            if trigger is None:
                continue
            trigger = {
                **trigger,
                "path": attempt["path"],
                "game": attempt["game"],
                "level": attempt["level"],
                "attempt_index": attempt_index,
                "end_reason": attempt["end_reason"],
                "attempt_actions": len(attempt["frames"]) - 1,
            }
            triggers.append(trigger)

    attempts_by_game = defaultdict(list)
    triggers_by_game = defaultdict(list)
    for attempt in attempts:
        attempts_by_game[attempt["game"]].append(attempt)
    for trigger in triggers:
        triggers_by_game[trigger["game"]].append(trigger)
    by_game = {}
    for game in sorted(attempts_by_game):
        game_triggers = triggers_by_game[game]
        by_game[game] = _summary(attempts_by_game[game], game_triggers)
        by_game[game]["track_geometries"] = [
            {
                "side": side,
                "orientation": orientation,
                "index": index,
                "color": color,
                "count": count,
            }
            for (side, orientation, index, color), count in Counter(
                (
                    trigger["track"]["side"],
                    trigger["track"]["orientation"],
                    trigger["track"]["index"],
                    trigger["track"]["color"],
                )
                for trigger in game_triggers
            ).most_common()
        ]

    trigger_details = [
        {
            key: value
            for key, value in trigger.items()
            if key != "track"
        }
        | {
            "track": {
                key: value
                for key, value in trigger["track"].items()
                if key != "values"
            }
        }
        for trigger in triggers
    ]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "remote_root": str(remote_root.resolve()),
            "event_files": len(files),
            "games": len(attempts_by_game),
            "license": "recorded public ARC3 event logs",
            "training_used": False,
            "model_calls": 0,
        },
        "configuration": {
            "detection_prefix_frames": DETECTION_PREFIX,
            "low_budget_threshold": LOW_BUDGET_THRESHOLD,
            "minimum_confidence": MIN_CONFIDENCE,
            "minimum_prefix_frames": MIN_PREFIX_FRAMES,
        },
        "summary": _summary(attempts, triggers),
        "by_game": by_game,
        "trigger_details": trigger_details,
        "claim_boundary": (
            "This is retrospective exposure in recorded public runs. It "
            "establishes prospective detector coverage and trigger frequency, "
            "not model compliance, score gain, hidden-test transfer, or dev "
            "readiness."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 budget sensor public-log audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Scope",
        "",
        f"- event files: `{report['source']['event_files']}`",
        f"- games: `{report['source']['games']}`",
        "- prospective detection uses only the first 12 frames of an attempt",
        f"- low-budget trigger: estimate `<= {LOW_BUDGET_THRESHOLD}`, "
        f"confidence `>= {MIN_CONFIDENCE:.2f}`",
        "- no model call, training, submission, or hidden-game access",
        "",
        "## Aggregate",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Attempts | {summary['attempts']} |",
        f"| Attempts with >=5 frames | {summary['attempts_with_5_frames']} |",
        f"| Attempts with a trigger | {summary['trigger_attempts']} |",
        f"| Trigger rate | {summary['trigger_rate']:.4f} |",
        f"| First-trigger rows | {summary['triggers']} |",
        f"| Median actions after trigger | "
        f"{summary['median_actions_after_trigger'] or 0.0:.2f} |",
        f"| Mean actions after trigger | "
        f"{summary['mean_actions_after_trigger'] or 0.0:.2f} |",
        f"| Underpredicted by >2 | "
        f"{summary['underpredicted_by_more_than_2']} |",
        f"| Post-trigger exact-repeat rate | "
        f"{summary['mean_post_trigger_repeat_action_rate'] or 0.0:.4f} |",
        f"| Post-trigger interior-change rate | "
        f"{summary['mean_post_trigger_interior_change_rate'] or 0.0:.4f} |",
        "",
        "## Per game",
        "",
        "| Game | Attempts | Triggers | Trigger rate | Median after | Mean after | End reasons |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for game, row in report["by_game"].items():
        lines.append(
            f"| `{game}` | {row['attempts_with_5_frames']} | "
            f"{row['trigger_attempts']} | {row['trigger_rate']:.4f} | "
            f"{row['median_actions_after_trigger'] or 0.0:.2f} | "
            f"{row['mean_actions_after_trigger'] or 0.0:.2f} | "
            f"`{row['end_reasons']}` |"
        )
    lines.extend(["", "## Claim boundary", "", report["claim_boundary"], ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote-root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args.remote_root)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
