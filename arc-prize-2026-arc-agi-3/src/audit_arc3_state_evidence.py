"""Replay checkpoint evidence operators over recorded ARC3 dev traces."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_state_evidence import (
    EvidenceConfig,
    _transition_evidence,
    arbitrate_probe_modalities,
    detect_interior_cycle_period,
    render_action_effect_evidence,
    render_board_evidence,
    summarize_action_effects,
    summarize_board_evidence,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DRAIN_AUDIT = ROOT / "research" / "ARC3_CONTEXT_DRAIN_AUDIT_20261024.json"
DEFAULT_EVENTS = (
    ROOT / "remote_outputs" / "memory_candidate_dev_v3_retry" / "artifacts"
)
DEFAULT_PUBLIC_EVENTS = (
    ROOT / "external" / "tufa_duck_example_run" / "events"
)


def replay_evidence(
    drain_audit: Path,
    events_dir: Path,
    *,
    config: EvidenceConfig | None = None,
) -> dict[str, Any]:
    config = config or EvidenceConfig()
    audit = json.loads(drain_audit.read_text(encoding="utf-8"))
    rows = []
    effect_counts = Counter()
    cycle_counts = Counter()
    object_counts = []
    lengths = []
    effect_lengths = []
    combined_lengths = []
    effect_transitions = 0
    mixed_control_checkpoints = 0
    ranked_probe_checkpoints = 0
    control_probe_matches_next = 0
    control_probe_differs_from_next = 0
    inferred_control_checkpoints = 0
    inferred_control_count = 0
    inferred_future_observations = 0
    inferred_exact_delta_supported = 0
    inferred_hypotheses_with_exact_future_support = 0
    for game in audit.get("games", []):
        game_id = game["game_id"]
        path_candidates = sorted(events_dir.glob(f"{game_id}-*_events.jsonl"))
        if len(path_candidates) != 1:
            raise FileNotFoundError(
                f"expected one event stream for {game_id}, "
                f"found {len(path_candidates)}"
            )
        actions = []
        with path_candidates[0].open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("type") == "action":
                    actions.append(row)
        for drain in game.get("drains", []):
            step = int(drain["analysis_step"])
            eligible = [
                index
                for index, action in enumerate(actions)
                if action.get("analysis_step") is not None
                and int(action["analysis_step"]) <= step
            ]
            if not eligible:
                continue
            current_index = eligible[-1]
            current = actions[current_index]["board"]
            previous = (
                actions[current_index - 1]["board"]
                if current_index > 0
                else None
            )
            recent = [
                action["board"]
                for action in actions[max(0, current_index - 7) : current_index + 1]
            ]
            summary = summarize_board_evidence(
                current,
                previous,
                recent,
                config=config,
                valid_actions=[
                    "UP",
                    "DOWN",
                    "LEFT",
                    "RIGHT",
                    "SPACE",
                    "MOUSE",
                ],
                last_action=str(
                    actions[current_index].get("action_display") or ""
                ),
                recent_actions=[
                    str(action.get("action_display") or "")
                    for action in actions[
                        max(0, current_index - 7) : current_index + 1
                    ]
                    if str(action.get("action_display") or "").strip()
                ],
            )
            effect_window = actions[
                max(0, current_index - 31) : current_index + 1
            ]
            observed_control = any(
                not str(action.get("action_display") or "")
                .upper()
                .startswith("MOUSE")
                for action in effect_window
            )
            action_effects = summarize_action_effects(
                [action["board"] for action in effect_window],
                [
                    str(action.get("action_display") or "")
                    for action in effect_window
                ],
                valid_actions=(
                    [
                        "UP",
                        "DOWN",
                        "LEFT",
                        "RIGHT",
                        "SPACE",
                        "MOUSE",
                    ]
                    if observed_control
                    else ["MOUSE"]
                ),
            )
            summary["action_effects"] = action_effects
            arbitrate_probe_modalities(summary, action_effects)
            rendered = render_board_evidence(summary, config=config)
            effect_rendered = render_action_effect_evidence(
                action_effects,
                max_chars=420,
                include_probe_rank=False,
            )
            combined_rendered = (rendered + "\n" + effect_rendered)[:1600]
            effect_counts[summary["effect"]] += 1
            cycle_counts[int(summary["cycle_period"])] += 1
            object_counts.append(len(summary.get("objects") or []))
            lengths.append(len(rendered))
            effect_lengths.append(len(effect_rendered))
            combined_lengths.append(len(combined_rendered))
            mixed_control_checkpoints += int(
                any(
                    item.get("mixed")
                    for item in action_effects.get("controls") or []
                )
            )
            ranked_probe_checkpoints += int(
                bool(action_effects.get("probe_controls"))
            )
            inferred_control_checkpoints += int(
                bool(action_effects.get("inferred_controls"))
            )
            inferred_control_count += len(
                action_effects.get("inferred_controls") or []
            )
            inferred_support = []
            for inferred in action_effects.get("inferred_controls") or []:
                action_name = str(inferred["action"]).upper()
                expected_delta = inferred["expected_delta_rc"]
                observations = 0
                exact = 0
                for future_index in range(
                    current_index + 1,
                    len(actions),
                ):
                    future_action = str(
                        actions[future_index].get("action_display") or ""
                    ).upper()
                    if future_action != action_name:
                        continue
                    transition = _transition_evidence(
                        np.asarray(
                            actions[future_index - 1]["board"],
                            dtype=np.int16,
                        ),
                        np.asarray(
                            actions[future_index]["board"],
                            dtype=np.int16,
                        ),
                    )
                    observations += 1
                    exact += (
                        transition.get("dominant_delta_rc")
                        == expected_delta
                    )
                inferred_future_observations += observations
                inferred_exact_delta_supported += int(exact > 0)
                inferred_hypotheses_with_exact_future_support += int(
                    exact > 0
                )
                inferred_support.append(
                    {
                        "action": action_name,
                        "expected_delta_rc": expected_delta,
                        "future_observations": observations,
                        "exact_delta_observations": exact,
                    }
                )
            if (
                action_effects.get("controls")
                and current_index + 1 < len(actions)
            ):
                top_probe = str(
                    action_effects["probe_controls"][0]["action"]
                )
                next_action = str(
                    actions[current_index + 1].get("action_display") or ""
                ).upper()
                if next_action.startswith("MOUSE"):
                    next_action = "MOUSE"
                if top_probe == next_action:
                    control_probe_matches_next += 1
                else:
                    control_probe_differs_from_next += 1
            effect_transitions += int(
                action_effects.get("observed_transitions") or 0
            )
            rows.append(
                {
                    "game_id": game_id,
                    "analysis_step": step,
                    "action_num": actions[current_index].get("action_num"),
                    "summary": summary,
                    "rendered": rendered,
                    "action_effect_rendered": effect_rendered,
                    "combined_rendered": combined_rendered,
                    "inferred_control_support": inferred_support,
                }
            )
    return {
        "games": len(audit.get("games", [])),
        "checkpoints": len(rows),
        "effect_counts": dict(effect_counts),
        "cycle_counts": {str(key): value for key, value in cycle_counts.items()},
        "mean_rendered_chars": (
            sum(lengths) / len(lengths) if lengths else 0.0
        ),
        "max_rendered_chars": max(lengths, default=0),
        "mean_foreground_colors": (
            sum(object_counts) / len(object_counts) if object_counts else 0.0
        ),
        "component_move_count": sum(
            len(row["summary"].get("component_moves") or [])
            for row in rows
        ),
        "action_effect_transitions": effect_transitions,
        "mean_action_effect_chars": (
            sum(effect_lengths) / len(effect_lengths)
            if effect_lengths
            else 0.0
        ),
        "max_action_effect_chars": max(effect_lengths, default=0),
        "mean_combined_evidence_chars": (
            sum(combined_lengths) / len(combined_lengths)
            if combined_lengths
            else 0.0
        ),
        "max_combined_evidence_chars": max(combined_lengths, default=0),
        "control_checkpoints": sum(
            bool(row["summary"]["action_effects"]["controls"])
            for row in rows
        ),
        "mouse_checkpoints": sum(
            bool(row["summary"]["action_effects"]["mouse"])
            for row in rows
        ),
        "mixed_control_checkpoints": mixed_control_checkpoints,
        "ranked_probe_checkpoints": ranked_probe_checkpoints,
        "control_probe_matches_next": control_probe_matches_next,
        "control_probe_differs_from_next": control_probe_differs_from_next,
        "inferred_control_checkpoints": inferred_control_checkpoints,
        "inferred_control_count": inferred_control_count,
        "inferred_future_observations": inferred_future_observations,
        "inferred_exact_delta_supported": inferred_exact_delta_supported,
        "inferred_hypotheses_with_exact_future_support": (
            inferred_hypotheses_with_exact_future_support
        ),
        "rows": rows,
        "claim_boundary": (
            "This replay verifies board, control-effect, probe-trigger, and "
            "prompt-size operators on real observations. It does not estimate "
            "a score gain."
        ),
    }


def transition_outcome_audit(events_dir: Path) -> dict[str, Any]:
    """Compare lightweight transition-operator signals by level outcome."""

    stats = {"completed": Counter(), "incomplete": Counter()}
    levels = {"completed": 0, "incomplete": 0}
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        by_level: dict[int, list[dict[str, Any]]] = defaultdict(list)
        level = 1
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("type") != "action":
                    continue
                by_level[level].append(row)
                if row.get("level_completed"):
                    level = int(row.get("level") or level + 1)
        for rows in by_level.values():
            outcome = (
                "completed"
                if any(row.get("level_completed") for row in rows)
                else "incomplete"
            )
            levels[outcome] += 1
            stats[outcome]["actions"] += len(rows)
            previous = None
            hashes = []
            for row in rows:
                current = np.asarray(row["board"], dtype=np.int16)
                if previous is not None and previous.shape == current.shape:
                    changed = previous != current
                    count = int(changed.sum())
                    border = np.zeros_like(changed, dtype=bool)
                    border[0, :] = True
                    border[-1, :] = True
                    border[:, 0] = True
                    border[:, -1] = True
                    if count == 0:
                        effect = "noop"
                    elif not (changed & ~border).any():
                        effect = "border_only"
                    elif count > changed.size // 4:
                        effect = "global"
                    else:
                        effect = "local"
                    stats[outcome][effect] += 1
                interior = np.ascontiguousarray(current[1:-1, 1:-1])
                hashes.append(
                    hashlib.blake2b(
                        interior.tobytes(),
                        digest_size=8,
                    ).hexdigest()
                )
                previous = current
            if any(
                hashes[-1] == hashes[-1 - period]
                for period in (1, 2, 3, 4)
                if len(hashes) > period
            ):
                stats[outcome]["levels_with_cycle_tail"] += 1
    rendered = {}
    for outcome, counts in stats.items():
        actions = counts["actions"]
        rendered[outcome] = {
            "levels": levels[outcome],
            **dict(counts),
            "nonlocal_rate": (
                (
                    counts["noop"]
                    + counts["border_only"]
                    + counts["global"]
                )
                / actions
                if actions
                else 0.0
            ),
            "noop_rate": counts["noop"] / actions if actions else 0.0,
            "border_only_rate": (
                counts["border_only"] / actions if actions else 0.0
            ),
        }
    return {
        "completed": rendered["completed"],
        "incomplete": rendered["incomplete"],
    }


def cycle_trigger_audit(
    events_dir: Path,
    *,
    min_actions: int = 8,
    confirmations: int = 4,
    max_probes_per_level: int = 2,
) -> dict[str, Any]:
    """Count persistent-cycle checkpoints by final level outcome."""

    stats = {
        "completed": {
            "levels": 0,
            "levels_with_trigger": 0,
            "triggers": 0,
            "action_positions": [],
        },
        "incomplete": {
            "levels": 0,
            "levels_with_trigger": 0,
            "triggers": 0,
            "action_positions": [],
        },
    }
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        by_level: dict[int, list[dict[str, Any]]] = defaultdict(list)
        level = 1
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("type") != "action":
                    continue
                by_level[level].append(row)
                if row.get("level_completed"):
                    level = int(row.get("level") or level + 1)
        for rows in by_level.values():
            outcome = (
                "completed"
                if any(row.get("level_completed") for row in rows)
                else "incomplete"
            )
            stats[outcome]["levels"] += 1
            boards = [row["board"] for row in rows]
            streak = 0
            previous_period = 0
            positions = []
            for index, board in enumerate(boards, start=1):
                period = detect_interior_cycle_period(
                    board,
                    boards[max(0, index - 8) : index],
                )
                if period and period == previous_period:
                    streak += 1
                elif period:
                    streak = 1
                    previous_period = period
                else:
                    streak = 0
                    previous_period = 0
                if (
                    period
                    and index >= min_actions
                    and streak >= confirmations
                    and len(positions) < max_probes_per_level
                ):
                    positions.append({"action": index, "period": period})
                    streak = 0
                    previous_period = 0
            if positions:
                stats[outcome]["levels_with_trigger"] += 1
                stats[outcome]["triggers"] += len(positions)
                stats[outcome]["action_positions"].extend(
                    item["action"] for item in positions
                )
    for values in stats.values():
        values["action_positions"].sort()
    return {
        "policy": {
            "min_actions": int(min_actions),
            "confirmations": int(confirmations),
            "max_probes_per_level": int(max_probes_per_level),
        },
        **stats,
    }


def render_markdown(report: dict[str, Any]) -> str:
    cycle = report["cycle_trigger_audit"]
    memory_cycle = report["memory_dev_cycle_trigger_audit"]
    lines = [
        "# ARC-AGI-3 State-Evidence Operator Replay",
        "",
        f"- Games: `{report['games']}`",
        f"- Checkpoints: `{report['checkpoints']}`",
        f"- Effect counts: `{report['effect_counts']}`",
        f"- Interior cycle periods: `{report['cycle_counts']}`",
        f"- Mean rendered chars: `{report['mean_rendered_chars']:.1f}`",
        f"- Max rendered chars: `{report['max_rendered_chars']}`",
        f"- Mean foreground colors: `{report['mean_foreground_colors']:.2f}`",
        f"- Matched component moves: `{report['component_move_count']}`",
        f"- Action-effect transitions observed: `{report['action_effect_transitions']}`",
        f"- Action-effect mean/max chars: `{report['mean_action_effect_chars']:.1f}` / `{report['max_action_effect_chars']}`",
        f"- Combined evidence mean/max chars: `{report['mean_combined_evidence_chars']:.1f}` / `{report['max_combined_evidence_chars']}`",
        f"- Checkpoints with control effects: `{report['control_checkpoints']}`",
        f"- Checkpoints with click outcomes: `{report['mouse_checkpoints']}`",
        f"- Checkpoints with state-dependent controls: `{report['mixed_control_checkpoints']}`",
        f"- Checkpoints with ranked controls: `{report['ranked_probe_checkpoints']}`",
        f"- Top control probe matches/differs from next recorded action: `{report['control_probe_matches_next']}` / `{report['control_probe_differs_from_next']}`",
        f"- Checkpoints with inferred inverse controls: `{report['inferred_control_checkpoints']}`",
        f"- Inferred inverse controls: `{report['inferred_control_count']}`",
        f"- Inferred controls with exact future-delta support: `{report['inferred_hypotheses_with_exact_future_support']}/{report['inferred_control_count']}`",
        f"- Future observations of inferred controls: `{report['inferred_future_observations']}`",
        f"- Memory-dev completed signal mix: `{report['memory_dev_transition_outcomes']['completed']}`",
        f"- Memory-dev incomplete signal mix: `{report['memory_dev_transition_outcomes']['incomplete']}`",
        f"- Public-25 completed signal mix: `{report['public_transition_outcomes']['completed']}`",
        f"- Public-25 incomplete signal mix: `{report['public_transition_outcomes']['incomplete']}`",
        f"- Persistent-cycle completed levels triggered: `{cycle['completed']['levels_with_trigger']}/{cycle['completed']['levels']}`",
        f"- Persistent-cycle incomplete levels triggered: `{cycle['incomplete']['levels_with_trigger']}/{cycle['incomplete']['levels']}`",
        f"- Persistent-cycle trigger counts: completed `{cycle['completed']['triggers']}`, incomplete `{cycle['incomplete']['triggers']}`",
        f"- Memory-dev persistent-cycle completed levels triggered: `{memory_cycle['completed']['levels_with_trigger']}/{memory_cycle['completed']['levels']}`",
        f"- Memory-dev persistent-cycle incomplete levels triggered: `{memory_cycle['incomplete']['levels_with_trigger']}/{memory_cycle['incomplete']['levels']}`",
        f"- Memory-dev persistent-cycle trigger counts: completed `{memory_cycle['completed']['triggers']}`, incomplete `{memory_cycle['incomplete']['triggers']}`",
        "",
        "## Checkpoint evidence",
        "",
        "| Game | Step | Action | Effect | Cycle | Evidence chars |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for row in report["rows"]:
        summary = row["summary"]
        lines.append(
            f"| {row['game_id']} | {row['analysis_step']} | "
            f"{row['action_num']} | {summary['effect']} | "
            f"{summary['cycle_period']} | {len(row['rendered'])} |"
        )
    lines.extend(
        [
            "",
            report["claim_boundary"],
            "",
            "## First rendered example",
            "",
            "```text",
            report["rows"][0]["rendered"] if report["rows"] else "(none)",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--drain-audit",
        type=Path,
        default=DEFAULT_DRAIN_AUDIT,
    )
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--public-events-dir",
        type=Path,
        default=DEFAULT_PUBLIC_EVENTS,
    )
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-markdown", type=Path)
    args = parser.parse_args()
    report = replay_evidence(args.drain_audit, args.events_dir)
    report["memory_dev_transition_outcomes"] = transition_outcome_audit(
        args.events_dir
    )
    report["public_transition_outcomes"] = transition_outcome_audit(
        args.public_events_dir
    )
    report["cycle_trigger_audit"] = cycle_trigger_audit(
        args.public_events_dir
    )
    report["memory_dev_cycle_trigger_audit"] = cycle_trigger_audit(
        args.events_dir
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


if __name__ == "__main__":
    main()
