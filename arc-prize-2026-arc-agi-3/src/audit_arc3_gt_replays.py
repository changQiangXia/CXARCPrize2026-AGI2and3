"""Audit human RESET and recovery behavior in ARC3 GT Replays."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from src.arc3_runtime_postprocess import (
    action_signature,
    interior_state_key,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "external" / "arc3_gt_replays_v1"
DEFAULT_JSON = ROOT / "research" / "ARC3_GT_REPLAY_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_GT_REPLAY_AUDIT_20261025.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_action_id(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = str(value or "").strip().upper()
    if text == "RESET":
        return 0
    match = re.fullmatch(r"ACTION([1-7])", text)
    if match:
        return int(match.group(1))
    try:
        return int(text)
    except ValueError:
        return None


def transition_effect(previous: Any, current: Any) -> str:
    before = np.asarray(previous, dtype=np.int16)
    after = np.asarray(current, dtype=np.int16)
    if before.shape != after.shape:
        return "shape_change"
    changed = before != after
    changed_count = int(changed.sum())
    if not changed_count:
        return "noop"
    border = np.zeros_like(changed, dtype=bool)
    border[0, :] = True
    border[-1, :] = True
    border[:, 0] = True
    border[:, -1] = True
    if not (changed & ~border).any():
        return "border_only"
    if changed_count > changed.size // 4:
        return "global_change"
    return "local_change"


def _action_coordinates(action: dict[str, Any]) -> tuple[int, int]:
    data = action.get("data") or {}
    return int(data.get("x", 0)), int(data.get("y", 0))


def _human_action_signature(action: dict[str, Any]) -> str:
    action_id = normalize_action_id(action.get("id"))
    if action_id is None or action_id == 0:
        return ""
    if action_id == 6:
        data = action.get("data") or {}
        return action_signature(
            {
                "action": "MOUSE",
                "row": data.get("y"),
                "col": data.get("x"),
            }
        )
    return action_signature(f"ACTION{action_id}")


def human_transition_records(
    rows: Iterable[dict[str, Any]],
    *,
    game: str,
    context_window: int = 3,
) -> list[dict[str, Any]]:
    """Convert human replay JSONL rows to runtime-compatible transitions."""

    records = []
    history: deque[tuple[str, str]] = deque(maxlen=context_window)
    previous_frame = None
    previous_levels = 0
    attempt = 0
    level_step = 0
    for event_index, row in enumerate(rows):
        data = row.get("data") or {}
        if "cards" in data:
            break
        action = data.get("action_input") or {}
        action_id = normalize_action_id(action.get("id"))
        levels = int(data.get("levels_completed") or 0)
        frame = data.get("frame")
        current_frame = (
            np.asarray(frame[-1], dtype=np.int16)
            if frame
            else None
        )
        if action_id == 0:
            history.clear()
            level_step = 0
            attempt += 1
            previous_frame = current_frame
            previous_levels = levels
            continue
        signature = _human_action_signature(action)
        if (
            not signature
            or previous_frame is None
            or current_frame is None
        ):
            previous_frame = (
                current_frame
                if current_frame is not None
                else previous_frame
            )
            previous_levels = levels
            continue
        level = previous_levels + 1
        raw_effect = transition_effect(previous_frame, current_frame)
        if levels > previous_levels:
            effect = "level_completed"
        elif raw_effect == "border_only":
            effect = "hud_only"
        elif raw_effect in {"local_change", "global_change"}:
            effect = "gameplay_change"
        else:
            effect = raw_effect
        level_step += 1
        records.append(
            {
                "game": game,
                "scope": f"{game}#{attempt}",
                "path": game,
                "event_index": event_index,
                "level": level,
                "level_after": levels + 1,
                "level_step": level_step,
                "action_num": level_step,
                "action": signature,
                "state": interior_state_key(previous_frame),
                "history": tuple(history),
                "effect": effect,
            }
        )
        if levels > previous_levels:
            history.clear()
            level_step = 0
        else:
            history.append((signature, effect))
        previous_frame = current_frame
        previous_levels = levels
    return records


def noop_response_summary(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    previous_frame = None
    previous_action = None
    previous_effect = None
    counts = Counter()
    for row in rows:
        data = row.get("data") or {}
        if "cards" in data:
            break
        action = data.get("action_input") or {}
        action_id = normalize_action_id(action.get("id"))
        if action_id == 0:
            frame = data.get("frame")
            previous_frame = (
                np.asarray(frame[-1], dtype=np.int16)
                if frame
                else None
            )
            previous_action = None
            previous_effect = "reset"
            continue
        frame = data.get("frame")
        if not frame or previous_frame is None:
            continue
        current_frame = np.asarray(frame[-1], dtype=np.int16)
        effect = transition_effect(previous_frame, current_frame)
        if (
            previous_effect in {"noop", "border_only"}
            and previous_action is not None
        ):
            same_id = action_id == previous_action["id"]
            same_exact = (
                same_id
                and _action_coordinates(action)
                == previous_action["coordinates"]
            )
            effective = effect in {"local_change", "global_change"}
            counts["opportunities"] += 1
            counts["same_id"] += same_id
            counts["same_exact"] += same_exact
            counts["changed_id"] += not same_id
            counts["exact_repeat_next_effective"] += same_exact and effective
            counts["changed_exact_next_effective"] += (
                not same_exact and effective
            )
            counts["next_effective"] += effective
        previous_frame = current_frame
        previous_action = {
            "id": action_id,
            "coordinates": _action_coordinates(action),
        }
        previous_effect = effect
    opportunities = counts["opportunities"]
    repeat = counts["same_exact"]
    changed = opportunities - repeat
    return {
        **dict(counts),
        "exact_repeat_rate": repeat / opportunities if opportunities else 0.0,
        "exact_repeat_next_effective_rate": (
            counts["exact_repeat_next_effective"] / repeat
            if repeat
            else 0.0
        ),
        "changed_exact_next_effective_rate": (
            counts["changed_exact_next_effective"] / changed
            if changed
            else 0.0
        ),
    }


def _distribution(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "p75": None,
            "p90": None,
            "max": None,
        }
    return {
        "count": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "p75": float(np.quantile(values, 0.75)),
        "p90": float(np.quantile(values, 0.90)),
        "max": max(values),
    }


def segment_attempts(
    rows: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    attempts = []
    current = None
    previous_state = None
    for row in rows:
        data = row.get("data") or {}
        if "cards" in data:
            break
        action = data.get("action_input") or {}
        action_id = normalize_action_id(action.get("id"))
        if action_id == 0:
            if current is not None and (
                current["actions"] > 0
                or current["max_levels"] > 0
                or previous_state in {"GAME_OVER", "WIN"}
            ):
                current["reset_trigger"] = (
                    "game_over"
                    if previous_state == "GAME_OVER"
                    else "manual"
                )
                attempts.append(current)
            current = {
                "actions": 0,
                "max_levels": int(data.get("levels_completed") or 0),
                "first_level_actions": None,
                "final_state": "NOT_FINISHED",
                "won": False,
            }
        elif current is None:
            continue
        else:
            current["actions"] += 1
            levels = int(data.get("levels_completed") or 0)
            current["max_levels"] = max(
                current["max_levels"],
                levels,
            )
            if (
                current["first_level_actions"] is None
                and levels >= 1
            ):
                current["first_level_actions"] = current["actions"]
        if current is not None:
            current["final_state"] = str(
                data.get("state") or current["final_state"]
            )
            current["won"] = current["final_state"] == "WIN"
            previous_state = current["final_state"]
    if current is not None and (
        current["actions"] > 0 or current["max_levels"] > 0
    ):
        current["reset_trigger"] = "session_end"
        attempts.append(current)
    return attempts


def _attempt_summary(attempts: list[dict[str, Any]]) -> dict[str, Any]:
    reset_attempts = attempts[:-1] if attempts else []
    manual = sum(
        attempt["reset_trigger"] == "manual"
        for attempt in reset_attempts
    )
    game_over = sum(
        attempt["reset_trigger"] == "game_over"
        for attempt in reset_attempts
    )
    zero_level_resets = [
        attempt
        for attempt in reset_attempts
        if attempt["max_levels"] == 0
    ]
    next_gain = {"improved": 0, "same": 0, "worse": 0}
    for previous, following in zip(attempts, attempts[1:], strict=False):
        if previous["max_levels"] < following["max_levels"]:
            next_gain["improved"] += 1
        elif previous["max_levels"] == following["max_levels"]:
            next_gain["same"] += 1
        else:
            next_gain["worse"] += 1
    return {
        "attempt_count": len(attempts),
        "actions": sum(attempt["actions"] for attempt in attempts),
        "resets": len(reset_attempts),
        "manual_resets": manual,
        "game_over_resets": game_over,
        "session_won": any(attempt["won"] for attempt in attempts),
        "max_levels": max(
            (attempt["max_levels"] for attempt in attempts),
            default=0,
        ),
        "zero_level_reset_actions": [
            attempt["actions"] for attempt in zero_level_resets
        ],
        "next_attempt_max_level_comparison": next_gain,
        "attempt_details": attempts,
    }


def build_report(data_dir: Path = DEFAULT_DATA) -> dict[str, Any]:
    replay_files = sorted(
        (data_dir / "environment_files").glob("*/replays/*.json")
    )
    if not replay_files:
        raise FileNotFoundError(f"no replay JSON files under {data_dir}")
    games = {}
    all_zero_level_actions = []
    next_gain = Counter()
    reset_actions = []
    manual_reset_actions = []
    game_over_reset_actions = []
    reset_max_levels = Counter()
    noop_aggregate = Counter()
    for path in replay_files:
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        game = path.parts[-3]
        summary = _attempt_summary(segment_attempts(rows))
        noop_summary = noop_response_summary(rows)
        summary["noop_response"] = noop_summary
        summary["replay_file"] = str(path)
        summary["replay_sha256"] = sha256(path)
        summary["lines"] = len(rows)
        games[game] = summary
        all_zero_level_actions.extend(
            summary["zero_level_reset_actions"]
        )
        for attempt in summary["attempt_details"][:-1]:
            reset_actions.append(attempt["actions"])
            reset_max_levels[attempt["max_levels"]] += 1
            if attempt["reset_trigger"] == "manual":
                manual_reset_actions.append(attempt["actions"])
            elif attempt["reset_trigger"] == "game_over":
                game_over_reset_actions.append(attempt["actions"])
        next_gain.update(
            summary["next_attempt_max_level_comparison"]
        )
        for key in (
            "opportunities",
            "same_id",
            "same_exact",
            "changed_id",
            "next_effective",
            "exact_repeat_next_effective",
            "changed_exact_next_effective",
        ):
            noop_aggregate[key] += noop_summary.get(key, 0)
    attempts = sum(game["attempt_count"] for game in games.values())
    resets = sum(game["resets"] for game in games.values())
    manual = sum(game["manual_resets"] for game in games.values())
    game_over = sum(game["game_over_resets"] for game in games.values())
    first_level_successes = sum(
        attempt["max_levels"] >= 1
        for game in games.values()
        for attempt in game["attempt_details"]
    )
    repeat = noop_aggregate["same_exact"]
    changed = noop_aggregate["opportunities"] - repeat
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "path": str(data_dir),
            "source_url": (
                "https://www.kaggle.com/datasets/"
                "jihangli1121/arc-agi-3-replays-v1"
            ),
            "license": "CC BY 4.0",
            "replay_files": len(replay_files),
            "replay_lines": sum(game["lines"] for game in games.values()),
            "per_game_priors": {
                "path": str(data_dir / "per_game_priors.json"),
                "sha256": sha256(data_dir / "per_game_priors.json"),
            },
            "action_effect_dict": {
                "path": str(data_dir / "action_effect_dict.npz"),
                "sha256": sha256(data_dir / "action_effect_dict.npz"),
                "size_bytes": (data_dir / "action_effect_dict.npz").stat().st_size,
            },
            "checkpoint": {
                "path": str(data_dir / "best.pth"),
                "sha256": sha256(data_dir / "best.pth"),
                "size_bytes": (data_dir / "best.pth").stat().st_size,
                "used_for_policy": False,
            },
        },
        "claim_boundary": (
            "The Kaggle fallback contains one continuous human session per "
            "public game, with in-session RESET and GAME_OVER events. It is "
            "not the official 342 independent replays, not a model run, and "
            "does not provide counterfactual model outcomes."
        ),
        "aggregate": {
            "games": len(games),
            "attempts": attempts,
            "resets": resets,
            "manual_resets": manual,
            "game_over_resets": game_over,
            "games_won": sum(
                game["session_won"] for game in games.values()
            ),
            "attempts_reaching_level1": first_level_successes,
            "level1_attempt_rate": (
                first_level_successes / attempts if attempts else 0.0
            ),
            "zero_level_resets": len(all_zero_level_actions),
            "zero_level_resets_at_or_after_140": sum(
                value >= 140 for value in all_zero_level_actions
            ),
            "zero_level_resets_before_140": sum(
                value < 140 for value in all_zero_level_actions
            ),
            "zero_level_reset_actions": _distribution(
                all_zero_level_actions
            ),
            "reset_actions_all": _distribution(reset_actions),
            "reset_actions_manual": _distribution(
                manual_reset_actions
            ),
            "reset_actions_game_over": _distribution(
                game_over_reset_actions
            ),
            "reset_max_levels_distribution": dict(
                sorted(reset_max_levels.items())
            ),
            "next_attempt_comparison": dict(next_gain),
            "noop_hud_response": {
                **dict(noop_aggregate),
                "exact_repeat_rate": (
                    repeat / noop_aggregate["opportunities"]
                    if noop_aggregate["opportunities"]
                    else 0.0
                ),
                "exact_repeat_next_effective_rate": (
                    noop_aggregate["exact_repeat_next_effective"] / repeat
                    if repeat
                    else 0.0
                ),
                "changed_exact_next_effective_rate": (
                    noop_aggregate["changed_exact_next_effective"] / changed
                    if changed
                    else 0.0
                ),
            },
        },
        "games": games,
        "decision": {
            "use_for_policy_training": False,
            "use_for_reset_timing_evidence": True,
            "supports_universal_140_action_reset_threshold": False,
            "supports_immediate_repeat_behavioral_signal": True,
            "validates_context3_phase_guard": False,
            "context3_phase_guard_audit": (
                "research/ARC3_GT_PHASE_GUARD_AUDIT.json"
            ),
            "reason": (
                "One human session per game is insufficient for independent "
                "training or hidden-score claims. It is useful to compare the "
                "submitted model's RESET behavior with observed human "
                "recovery patterns. Humans reset level-1 attempts early: 31 of "
                "32 zero-level resets occurred before 140 actions, with median "
                "20 and p90 67. The one later reset does not justify a universal "
                "140 threshold. Keep action-count retry as a model-specific "
                "tested hypothesis, not a human-derived rule. Humans rarely "
                "repeat a no-op/HUD action exactly, and exact repeats almost "
                "never become effective on the next action. This is an "
                "immediate-repeat signal, not validation of the context-3 "
                "phase key: the dedicated cross-source audit finds only 6 "
                "potential actions in 4 games under that key."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    aggregate = report["aggregate"]
    lines = [
        "# ARC-AGI-3 GT Replay Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Dataset",
        "",
        f"- License: `{report['dataset']['license']}`",
        f"- Source: {report['dataset']['source_url']}",
        f"- Replay files: `{report['dataset']['replay_files']}`",
        f"- JSONL lines: `{report['dataset']['replay_lines']}`",
        "",
        "## Aggregate behavior",
        "",
        f"- Games: `{aggregate['games']}`",
        f"- Attempts: `{aggregate['attempts']}`",
        f"- Resets: `{aggregate['resets']}` "
        f"(manual `{aggregate['manual_resets']}`, game-over "
        f"`{aggregate['game_over_resets']}`)",
        f"- Games won by session end: `{aggregate['games_won']}`",
        f"- Attempts reaching level 1: `{aggregate['attempts_reaching_level1']}` "
        f"({aggregate['level1_attempt_rate']:.1%})",
        f"- Zero-level resets before 140 actions: "
        f"`{aggregate['zero_level_resets_before_140']}`",
        f"- Zero-level resets at/after 140 actions: "
        f"`{aggregate['zero_level_resets_at_or_after_140']}`",
        f"- Zero-level reset action distribution: "
        f"`{aggregate['zero_level_reset_actions']}`",
        f"- All reset action distribution: "
        f"`{aggregate['reset_actions_all']}`",
        f"- Reset max-level distribution: "
        f"`{aggregate['reset_max_levels_distribution']}`",
        f"- No-op/HUD response: "
        f"`{aggregate['noop_hud_response']}`",
        f"- Immediate next-attempt max-level comparison: "
        f"`{aggregate['next_attempt_comparison']}`",
        "",
        "| Game | Attempts | Resets | Manual | Game-over | Won | Max levels |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for game, row in report["games"].items():
        lines.append(
            f"| `{game}` | {row['attempt_count']} | {row['resets']} | "
            f"{row['manual_resets']} | {row['game_over_resets']} | "
            f"{row['session_won']} | {row['max_levels']} |"
        )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
            "This dataset does not authorize policy training.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    report = build_report(args.data)
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["aggregate"], indent=2))


if __name__ == "__main__":
    main()
