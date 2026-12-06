"""Audit safe alternative actions at repeated/no-op public game states.

Each recorded event trace is replayed against its exact official-public
environment. At states already seen in the current level, or immediately after
a no-op, available primitive controls are counterfactually probed. The audit
measures whether a scouting batch could expose a safe, visibly effective action
that the recorded policy did not choose.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from src.arc3_state_evidence_v2 import _transition_evidence
from src.arc3_counterfactual_effect_trees import (
    CounterfactualEffectTreeModel,
)
from src.audit_arc3_parametric_tree_ood import (
    DEFAULT_MODEL,
    ACTION_TO_ID,
    _rank_actions,
)
from src.audit_arc3_goal_relational_transfer import (
    relational_frame_features,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET as DEFAULT_ROUTES,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.build_arc3_public_noop_direction_dataset import _action_input


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = ROOT / "remote_outputs"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_STUCK_SCOUTING_ALTERNATIVES_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_STUCK_SCOUTING_ALTERNATIVES_20261031.md"
)
CONTROL_IDS = {
    "UP": 1,
    "DOWN": 2,
    "LEFT": 3,
    "RIGHT": 4,
    "SPACE": 5,
    "ACTION7": 7,
}
BORDER = 4
MAX_SCOUT_STATES_PER_RUN = 128


def _interior(board: Any) -> np.ndarray:
    array = np.asarray(board, dtype=np.int16)
    if array.shape[0] > 2 * BORDER and array.shape[1] > 2 * BORDER:
        return array[BORDER:-BORDER, BORDER:-BORDER]
    return array


def _digest(board: Any) -> str:
    return hashlib.sha256(_interior(board).tobytes()).hexdigest()


def _events(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("type") in {"initial", "action"}:
            rows.append(row)
    return rows


def _controls(available: Iterable[int]) -> list[str]:
    available_ids = {int(value) for value in available}
    return [
        action
        for action, action_id in CONTROL_IDS.items()
        if action_id in available_ids
    ]


def _probe(
    game: Any,
    *,
    before: np.ndarray,
    actual_action: str,
    seen_states: set[str],
) -> list[dict[str, Any]]:
    rows = []
    for action in _controls(getattr(game, "_available_actions", [])):
        if action == actual_action:
            continue
        try:
            trial = copy.deepcopy(game)
            result = _perform_action_with_timeout(
                trial,
                _action_input(action),
                2.0,
            )
            grid = _result_grid(result)
            if grid is None:
                raise RuntimeError("probe returned no frame")
            after = np.asarray(grid, dtype=np.int16)
            transition = _transition_evidence(before, after)
            after_hash = _digest(after)
            state = str(getattr(result, "state", "")).upper()
            rows.append(
                {
                    "action": action,
                    "effect": transition["effect"],
                    "changed_cells": int(transition["changed_cells"]),
                    "game_over": "GAME_OVER" in state,
                    "win": "WIN" in state,
                    "next_state_hash": after_hash,
                    "novel_state": after_hash not in seen_states,
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "action": action,
                    "effect": "error",
                    "error": repr(exc),
                    "game_over": False,
                    "win": False,
                    "next_state_hash": None,
                    "novel_state": False,
                }
            )
    return rows


def audit_file(
    path: Path,
    routes_dir: Path,
    model: CounterfactualEffectTreeModel,
    *,
    collect_training_rows: bool = False,
) -> dict[str, Any] | None:
    game_name = path.name.split("-", 1)[0]
    route_path = routes_dir / "all_25_optimal_routes.json"
    routes = json.loads(route_path.read_text(encoding="utf-8"))
    if game_name not in routes:
        return {
            "path": str(path),
            "game": game_name,
            "skip": "missing_route",
        }
    rows = _events(path)
    if not rows:
        return None
    game = _instantiate(routes[game_name], routes_dir)
    reset = _perform_action_with_timeout(
        game,
        _action_input("RESET"),
        5.0,
    )
    initial = _result_grid(reset)
    if initial is None:
        return {
            "path": str(path),
            "game": game_name,
            "skip": "reset_without_frame",
        }
    previous = np.asarray(initial, dtype=np.int16)
    level = int(rows[0].get("level") or 1)
    seen: set[str] = set()
    previous_noop = False
    recent_actions: list[str] = []
    recent_action_ids: list[int] = []
    level_counts: Counter[str] = Counter()
    actions = 0
    repeated_states = 0
    noop_states = 0
    opportunities = 0
    safe_effective_states = 0
    safe_novel_states = 0
    level_complete_states = 0
    all_unsafe_states = 0
    probe_errors = 0
    details = []
    training_rows: list[dict[str, Any]] = []
    for event in rows:
        if event.get("type") != "action":
            previous = np.asarray(event.get("board"), dtype=np.int16)
            continue
        if not event.get("action_display"):
            continue
        actions += 1
        event_level = int(event.get("level") or level)
        if event_level != level:
            level = event_level
            seen.clear()
            previous_noop = False
            level_counts.clear()
        before = previous
        before_hash = _digest(before)
        repeated = before_hash in seen
        trigger = repeated or previous_noop
        if trigger:
            repeated_states += int(repeated)
            noop_states += int(previous_noop)
            if len(details) < MAX_SCOUT_STATES_PER_RUN:
                actual_action = str(event["action_display"]).upper()
                probes = _probe(
                    game,
                    before=before,
                    actual_action=actual_action,
                    seen_states=seen,
                )
                probe_errors += sum(row["effect"] == "error" for row in probes)
                safe_effective = [
                    row
                    for row in probes
                    if row["effect"]
                    not in {"noop", "hud_only", "unknown", "error"}
                    and not row["game_over"]
                ]
                level_complete = [
                    row
                    for row in probes
                    if row.get("win")
                    or row["effect"] == "level_completed"
                ]
                safe_novel = [
                    row
                    for row in safe_effective
                    if row["novel_state"]
                ]
                has_safe = bool(safe_effective)
                opportunities += 1
                safe_effective_states += int(has_safe)
                safe_novel_states += int(bool(safe_novel))
                level_complete_states += int(bool(level_complete))
                all_unsafe_states += int(
                    not has_safe
                    and bool(probes)
                    and all(
                        row["effect"] in {"noop", "hud_only", "unknown", "error"}
                        or row["game_over"]
                        for row in probes
                    )
                )
                probe_by_action = {
                    row["action"]: row for row in probes
                }
                alternatives = [
                    action
                    for action in _controls(
                        getattr(game, "_available_actions", [])
                    )
                    if action != actual_action
                ]
                policy_actions: dict[str, str] = {}
                if alternatives:
                    def last_distance(action: str) -> int:
                        for distance, value in enumerate(
                            reversed(recent_actions)
                        ):
                            if value == action:
                                return distance
                        return 10_000

                    policy_actions["least_recent"] = max(
                        alternatives,
                        key=lambda action: (
                            last_distance(action),
                            -CONTROL_IDS[action],
                        ),
                    )
                    policy_actions["least_frequent_level"] = min(
                        alternatives,
                        key=lambda action: (
                            level_counts[action],
                            CONTROL_IDS[action],
                        ),
                    )
                    if actual_action in CONTROL_IDS:
                        full_order = list(CONTROL_IDS)
                        start = full_order.index(actual_action) + 1
                        cycled = full_order[start:] + full_order[:start]
                    else:
                        cycled = list(CONTROL_IDS)
                    policy_actions["cycle_next"] = next(
                        action
                        for action in cycled
                        if action in alternatives
                    )
                tree_result = None
                controls = _controls(
                    getattr(game, "_available_actions", [])
                )
                if len(controls) >= 2:
                    try:
                        ranked, scores, margin = _rank_actions(
                            model,
                            before,
                            controls,
                            recent_action_ids[-12:],
                        )
                        tree_result = {
                            "ranked": ranked,
                            "scores": scores,
                            "margin": margin,
                            "top1": ranked[0],
                        }
                        if ranked[0] in probe_by_action:
                            policy_actions["tree_top1"] = ranked[0]
                        if (
                            margin >= 0.25
                            and ranked[0] in probe_by_action
                        ):
                            policy_actions[
                                "tree_top1_margin_025"
                            ] = ranked[0]
                    except Exception as exc:
                        tree_result = {"error": repr(exc)}
                details.append(
                    {
                        "action_num": int(event.get("action_num") or actions),
                        "level": level,
                        "state_hash": before_hash,
                        "repeated_state": repeated,
                        "previous_noop": previous_noop,
                        "actual_action": actual_action,
                        "safe_effective_actions": [
                            row["action"] for row in safe_effective
                        ],
                        "level_complete_actions": [
                            row["action"] for row in level_complete
                        ],
                        "safe_novel_actions": [
                            row["action"] for row in safe_novel
                        ],
                        "policy_actions": policy_actions,
                        "policy_effects": {
                            name: probe_by_action[action]
                            for name, action in policy_actions.items()
                        },
                        "tree_result": tree_result,
                        "probe_effects": {
                            row["action"]: row["effect"]
                            for row in probes
                        },
                    }
                )
                if collect_training_rows:
                    base_features = relational_frame_features(before)
                    for probe in probes:
                        action = probe["action"]
                        action_id = CONTROL_IDS[action]
                        safe_effective_label = (
                            probe["effect"]
                            not in {
                                "noop",
                                "hud_only",
                                "unknown",
                                "error",
                            }
                            and not probe["game_over"]
                        )
                        training_rows.append(
                            {
                                "state_id": before_hash,
                                "game": game_name,
                                "level": level,
                                "action": action,
                                "actual_action": actual_action,
                                "recent_action_ids": list(recent_action_ids),
                                "features": [
                                    *base_features,
                                    *[
                                        float(action_id == value)
                                        for value in range(1, 8)
                                    ],
                                    len(recent_action_ids) / 16.0,
                                    recent_action_ids.count(action_id)
                                    / max(1, len(recent_action_ids)),
                                    float(
                                        bool(recent_action_ids)
                                        and recent_action_ids[-1]
                                        == action_id
                                    ),
                                    len(set(recent_action_ids)) / 7.0,
                                ],
                                "safe_effective": bool(
                                    safe_effective_label
                                ),
                                "safe_novel": bool(
                                    safe_effective_label
                                    and probe["novel_state"]
                                ),
                                "game_over": bool(probe["game_over"]),
                            }
                        )
        seen.add(before_hash)
        try:
            result = _perform_action_with_timeout(
                game,
                _action_input(str(event["action_display"])),
                5.0,
            )
            grid = _result_grid(result)
            if grid is None:
                raise RuntimeError("actual action returned no frame")
            after = np.asarray(grid, dtype=np.int16)
        except Exception as exc:
            details.append(
                {
                    "action_num": int(event.get("action_num") or actions),
                    "level": level,
                    "replay_error": repr(exc),
                }
            )
            break
        logged = np.asarray(event["board"], dtype=np.int16)
        if not np.array_equal(after, logged):
            details.append(
                {
                    "action_num": int(event.get("action_num") or actions),
                    "level": level,
                    "frame_mismatch": True,
                }
            )
            break
        previous_noop = _digest(before) == _digest(after)
        previous = after
        executed = str(event["action_display"]).upper()
        recent_actions = (recent_actions + [executed])[-12:]
        if executed in ACTION_TO_ID:
            recent_action_ids = (
                recent_action_ids + [ACTION_TO_ID[executed]]
            )[-12:]
        level_counts[executed] += 1
        if event.get("level_completed") or event.get("game_over"):
            seen.clear()
            previous_noop = False
            level_counts.clear()
    return {
        "path": str(path),
        "game": game_name,
        "actions": actions,
        "trigger_states": repeated_states + noop_states,
        "repeated_states": repeated_states,
        "noop_states": noop_states,
        "scope_states": opportunities,
        "safe_effective_states": safe_effective_states,
        "safe_novel_states": safe_novel_states,
        "level_complete_states": level_complete_states,
        "all_unsafe_states": all_unsafe_states,
        "probe_errors": probe_errors,
        "details": details,
        "training_rows": training_rows,
    }


def build_report(
    root: Path,
    routes_dir: Path,
    model_path: Path,
) -> dict[str, Any]:
    files = sorted(root.rglob("artifacts/*_p0_events.jsonl"))
    model = CounterfactualEffectTreeModel.load(model_path)
    reports = []
    for path in files:
        result = audit_file(path, routes_dir, model)
        if result is not None:
            reports.append(result)
    usable = [row for row in reports if "scope_states" in row]
    total_actions = sum(row["actions"] for row in usable)
    scopes = sum(row["scope_states"] for row in usable)
    safe = sum(row["safe_effective_states"] for row in usable)
    by_game = defaultdict(list)
    for row in usable:
        by_game[row["game"]].append(row)
    unique_scope: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in usable:
        for detail in row["details"]:
            if "state_hash" not in detail:
                continue
            key = (
                row["game"],
                detail["level"],
                detail["state_hash"],
                detail["actual_action"],
                detail["repeated_state"],
                detail["previous_noop"],
            )
            unique_scope.setdefault(key, detail)
    unique_safe = sum(
        bool(detail["safe_effective_actions"])
        for detail in unique_scope.values()
    )
    unique_novel = sum(
        bool(detail["safe_novel_actions"])
        for detail in unique_scope.values()
    )
    policies: dict[str, dict[str, int]] = {}
    for policy in (
        "least_recent",
        "least_frequent_level",
        "cycle_next",
        "tree_top1",
        "tree_top1_margin_025",
    ):
        selected = [
            detail["policy_effects"][policy]
            for detail in unique_scope.values()
            if policy in detail.get("policy_effects", {})
        ]
        policies[policy] = {
            "states": len(selected),
            "safe_effective": sum(
                row["effect"]
                not in {"noop", "hud_only", "unknown", "error"}
                and not row["game_over"]
                for row in selected
            ),
            "safe_novel": sum(
                row["effect"]
                not in {"noop", "hud_only", "unknown", "error"}
                and not row["game_over"]
                and row["novel_state"]
                for row in selected
            ),
            "game_over": sum(row["game_over"] for row in selected),
            "noop_or_hud": sum(
                row["effect"] in {"noop", "hud_only", "unknown", "error"}
                for row in selected
            ),
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(root),
        "tree_model": str(model_path),
        "event_files": len(files),
        "usable_files": len(usable),
        "skipped_files": len(reports) - len(usable),
        "games": len(by_game),
        "summary": {
            "actions": total_actions,
            "trigger_states": sum(row["trigger_states"] for row in usable),
            "scouting_scope_states": scopes,
            "safe_effective_states": safe,
            "safe_effective_rate_at_scope": safe / max(1, scopes),
            "unique_scope_states": len(unique_scope),
            "unique_safe_effective_states": unique_safe,
            "unique_safe_effective_rate": unique_safe
            / max(1, len(unique_scope)),
            "unique_safe_novel_states": unique_novel,
            "unique_safe_novel_rate": unique_novel
            / max(1, len(unique_scope)),
            "policies": policies,
            "level_complete_states": sum(
                row["level_complete_states"] for row in usable
            ),
            "all_unsafe_states": sum(
                row["all_unsafe_states"] for row in usable
            ),
            "probe_errors": sum(row["probe_errors"] for row in usable),
            "files_with_scope": sum(row["scope_states"] > 0 for row in usable),
            "files_with_safe_alternative": sum(
                row["safe_effective_states"] > 0 for row in usable
            ),
            "games_with_scope": sum(
                any(row["scope_states"] > 0 for row in rows)
                for rows in by_game.values()
            ),
            "games_with_safe_alternative": sum(
                any(row["safe_effective_states"] > 0 for row in rows)
                for rows in by_game.values()
            ),
        },
        "by_game": {
            game: {
                "files": len(rows),
                "actions": sum(row["actions"] for row in rows),
                "scope_states": sum(row["scope_states"] for row in rows),
                "safe_effective_states": sum(
                    row["safe_effective_states"] for row in rows
                ),
                "safe_novel_states": sum(
                    row["safe_novel_states"] for row in rows
                ),
                "level_complete_states": sum(
                    row["level_complete_states"] for row in rows
                ),
                "all_unsafe_states": sum(
                    row["all_unsafe_states"] for row in rows
                ),
            }
            for game, rows in sorted(by_game.items())
        },
        "reports": reports,
        "claim_boundary": (
            "Observed public counterfactual probes only. A safe one-step "
            "change is not proof of useful route progress or score gain."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 stuck-state scouting alternatives",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Method",
        "",
        f"- event files: `{report['event_files']}`",
        f"- usable files: `{report['usable_files']}`",
        f"- games: `{report['games']}`",
        "- replay exact public environments",
        "- probe alternative primitive controls at repeated states or after no-op",
        "- safe means visible non-HUD gameplay change without immediate game over",
        "",
        "## Results",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Actions | {summary['actions']} |",
        f"| Trigger states | {summary['trigger_states']} |",
        f"| Scouting scope states | {summary['scouting_scope_states']} |",
        f"| States with safe alternative | {summary['safe_effective_states']} |",
        f"| Safe-alternative rate | "
        f"{summary['safe_effective_rate_at_scope']:.4f} |",
        f"| Unique scoped states | {summary['unique_scope_states']} |",
        f"| Unique safe-effective states | "
        f"{summary['unique_safe_effective_states']} |",
        f"| Unique safe-effective rate | "
        f"{summary['unique_safe_effective_rate']:.4f} |",
        f"| Unique safe-novel states | "
        f"{summary['unique_safe_novel_states']} |",
        f"| Unique safe-novel rate | "
        f"{summary['unique_safe_novel_rate']:.4f} |",
        f"| Immediate level completion | "
        f"{summary['level_complete_states']} |",
        f"| All alternatives unsafe | {summary['all_unsafe_states']} |",
        f"| Games with safe alternative | "
        f"{summary['games_with_safe_alternative']} |",
        "",
        "## Deterministic single-action policies",
        "",
        "| Policy | States | Safe effective | Safe novel | Game over | No-op/HUD |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for policy, row in summary["policies"].items():
        lines.append(
            f"| `{policy}` | {row['states']} | "
            f"{row['safe_effective']} | {row['safe_novel']} | "
            f"{row['game_over']} | {row['noop_or_hud']} |"
        )
    lines.extend(
        [
        "",
        report["claim_boundary"],
        "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--routes-dir", type=Path, default=DEFAULT_ROUTES)
    parser.add_argument("--tree-model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.root, args.routes_dir, args.tree_model)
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
