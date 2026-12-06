"""Counterfactual audit of the three safe-arbiter v3 action replacements.

Each replacement is restored from the exact native public engine state. The
requested and replacement actions are then executed on independent deep copies
and followed by the identical recorded action suffix. This measures
trajectory compatibility with the observed continuation, not the hidden score.
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib.util
import json
import pickle
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "arc3_safe_arbiter_v3_replacement_cases.json"
DEFAULT_EVENTS = (
    ROOT / "remote_outputs" / "arc3_safe_arbiter_dev_v3_complete" / "artifacts"
)
DEFAULT_ENVIRONMENTS = ROOT / "input" / "environment_files"
DEFAULT_ARTIFACTS = (
    ROOT
    / "remote_outputs"
    / "arc3_safe_arbiter_dev_v3_complete"
    / "tree_direction_advisor"
    / "artifacts.jsonl"
)
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_V3_REPLACEMENT_FORK_AUDIT_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_V3_REPLACEMENT_FORK_AUDIT_20261031.md"
)
DEFAULT_HORIZONS = (0, 1, 4, 12, 32)
REJOIN_DEPTH = 2
REJOIN_ACTIONS = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE", "UNDO")
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*row\s*=\s*(-?\d+)\s*,\s*col\s*=\s*(-?\d+)\s*\)$",
    re.IGNORECASE,
)
ACTION_IDS = {
    "UP": "ACTION1",
    "DOWN": "ACTION2",
    "LEFT": "ACTION3",
    "RIGHT": "ACTION4",
    "SPACE": "ACTION5",
    "UNDO": "ACTION7",
    "RESET": "RESET",
}


@dataclass(frozen=True)
class ReplacementCase:
    case_id: str
    game: str
    game_id: str
    action_num: int
    requested_action: str
    replacement_action: str
    margin: float
    artifact_index: int | None
    event_path: str | None
    recorded_branch: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "ReplacementCase":
        return cls(
            case_id=str(payload["case_id"]),
            game=str(payload["game"]),
            game_id=str(payload["game_id"]),
            action_num=int(payload["action_num"]),
            requested_action=normalize_action(payload["requested_action"]),
            replacement_action=normalize_action(
                payload["replacement_action"]
            ),
            margin=float(payload["margin"]),
            artifact_index=(
                int(payload["artifact_index"])
                if payload.get("artifact_index") is not None
                else None
            ),
            event_path=(
                str(payload["event_path"])
                if payload.get("event_path")
                else None
            ),
            recorded_branch=str(payload.get("recorded_branch") or "requested"),
        )


def normalize_action(value: Any) -> str:
    text = " ".join(str(value or "").split()).upper()
    mouse = MOUSE_RE.fullmatch(text)
    if mouse is not None:
        return f"MOUSE(row={int(mouse.group(1))},col={int(mouse.group(2))})"
    aliases = {
        "ACTION1": "UP",
        "ACTION2": "DOWN",
        "ACTION3": "LEFT",
        "ACTION4": "RIGHT",
        "ACTION5": "SPACE",
        "ACTION7": "UNDO",
        "INTERACT": "SPACE",
    }
    return aliases.get(text, text)


def action_input(action: Any):
    """Convert a model-facing action into an arcengine ActionInput."""

    from arcengine import ActionInput, GameAction

    normalized = normalize_action(action)
    mouse = MOUSE_RE.fullmatch(normalized)
    if mouse is not None:
        row, col = int(mouse.group(1)), int(mouse.group(2))
        return ActionInput(
            id=GameAction.ACTION6,
            data={"x": col, "y": row},
        )
    action_name = ACTION_IDS.get(normalized)
    if action_name is None:
        raise ValueError(f"unsupported action: {action!r}")
    return ActionInput(id=GameAction[action_name], data={})


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module: {path}")
    module = importlib.util.module_from_spec(spec)
    # Deep-copied runtime objects refer to the dynamic module. Keeping it in
    # sys.modules makes their pickle representation stable and reproducible.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def game_class_name(path: Path) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = [
        node.name
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        and any(
            isinstance(base, ast.Name) and base.id == "ARCBaseGame"
            for base in node.bases
        )
    ]
    if len(names) != 1:
        raise RuntimeError(
            f"{path} must define exactly one ARCBaseGame subclass; found {names}"
        )
    return names[0]


def game_source(
    environments: Path,
    game: str,
    game_id: str,
) -> Path:
    path = environments / game / game_id / f"{game}.py"
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def load_game(
    environments: Path,
    game: str,
    game_id: str,
    *,
    module_name: str,
):
    source = game_source(environments, game, game_id)
    module = _load_module(source, module_name)
    return getattr(module, game_class_name(source))()


def event_grid(event: dict[str, Any]) -> np.ndarray:
    return np.asarray(event["board"], dtype=np.int16)


def game_grid(game: Any) -> np.ndarray:
    return np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    )


def board_digest(board: np.ndarray) -> str:
    values = np.asarray(board, dtype=np.int16)
    return hashlib.sha256(
        values.shape.__repr__().encode("ascii") + values.tobytes()
    ).hexdigest()


def deep_digest(value: Any) -> str:
    return hashlib.sha256(pickle.dumps(value, protocol=5)).hexdigest()


def logical_state_digest(game: Any) -> str:
    """Hash durable game state while excluding counters and trajectory syntax."""

    normalized = copy.deepcopy(game)
    for name, value in (
        ("_action", None),
        ("_action_complete", True),
        ("_action_count", 0),
        ("_state", None),
        ("_next_level", False),
        ("_full_reset", False),
    ):
        if hasattr(normalized, name):
            setattr(normalized, name, value)
    if hasattr(normalized, "flqblmrxsla"):
        # This game-specific undo stack is path syntax. Rejoin searches do not
        # treat differing stack representations alone as a durable difference.
        normalized.flqblmrxsla = []
    return deep_digest(normalized)


def state_snapshot(
    game: Any,
    *,
    action: str | None = None,
    result: Any | None = None,
) -> dict[str, Any]:
    board = game_grid(game)
    snapshot = {
        "board_sha256": board_digest(board),
        "deep_state_sha256": deep_digest(game),
        "logical_state_sha256": logical_state_digest(game),
        "score": int(getattr(game, "_score", 0) or 0),
        "level_index": int(getattr(game, "_current_level_index", -1)),
        "state": str(getattr(game, "_state", "")),
        "action_count": int(getattr(game, "_action_count", 0) or 0),
        "next_level": bool(getattr(game, "_next_level", False)),
        "action_complete": bool(getattr(game, "_action_complete", False)),
        "available_actions": [
            int(value)
            for value in (getattr(game, "_available_actions", []) or [])
        ],
    }
    if action is not None:
        snapshot["action"] = normalize_action(action)
    if result is not None:
        snapshot["result"] = {
            "state": str(getattr(result, "state", "")),
            "levels_completed": int(
                getattr(result, "levels_completed", 0) or 0
            ),
            "available_actions": [
                int(value)
                for value in (getattr(result, "available_actions", []) or [])
            ],
            "full_reset": bool(getattr(result, "full_reset", False)),
        }
    return snapshot


def perform_action(game: Any, action: Any):
    return game.perform_action(action_input(action), raw=True)


def load_events(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    initial = next((row for row in rows if row.get("type") == "initial"), None)
    if initial is None:
        raise RuntimeError(f"missing initial event in {path}")
    actions = [row for row in rows if row.get("type") == "action"]
    return initial, actions


def replay_exact_prefix(
    game: Any,
    initial: dict[str, Any],
    actions: Sequence[dict[str, Any]],
    stop_index: int,
) -> dict[str, Any]:
    if not np.array_equal(game_grid(game), event_grid(initial)):
        raise RuntimeError("initial native engine state does not match event log")
    mismatches = []
    for index, event in enumerate(actions[:stop_index]):
        perform_action(game, event["action_display"])
        if not np.array_equal(game_grid(game), event_grid(event)):
            mismatches.append(
                {
                    "action_index": index,
                    "action_num": event.get("action_num"),
                    "action": event.get("action_display"),
                }
            )
            break
    if mismatches:
        raise RuntimeError(
            f"recorded prefix does not replay exactly: {mismatches[0]}"
        )
    return {
        "actions_replayed": stop_index,
        "exact_board_matches": stop_index,
        "mismatches": 0,
    }


def _at_horizons(
    step: int,
    horizons: Iterable[int],
) -> bool:
    return step in set(horizons)


def branch_rollout(
    base_game: Any,
    first_action: str,
    suffix_actions: Sequence[str],
    *,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
) -> dict[str, Any]:
    game = copy.deepcopy(base_game)
    result = perform_action(game, first_action)
    states = {0: state_snapshot(game, action=first_action, result=result)}
    applied = 0
    for index, action in enumerate(suffix_actions, start=1):
        result = perform_action(game, action)
        applied = index
        if _at_horizons(index, horizons):
            states[index] = state_snapshot(game, action=action, result=result)
    final_index = len(suffix_actions)
    if final_index not in states:
        if suffix_actions:
            states[final_index] = state_snapshot(
                game,
                action=suffix_actions[-1],
                result=result,
            )
        else:
            states[0] = state_snapshot(
                game,
                action=first_action,
                result=result,
            )
    return {
        "first_action": normalize_action(first_action),
        "states": states,
        "suffix_actions_requested": len(suffix_actions),
        "suffix_actions_applied": applied,
        "final_horizon": final_index,
    }


def compare_branch_states(
    requested: dict[str, Any],
    replacement: dict[str, Any],
    *,
    horizons: Sequence[int],
    final_horizon: int,
) -> dict[str, Any]:
    compared_horizons = list(dict.fromkeys([*horizons, final_horizon]))
    rows = []
    for horizon in compared_horizons:
        left = requested["states"].get(horizon)
        right = replacement["states"].get(horizon)
        if left is None or right is None:
            rows.append(
                {
                    "horizon": horizon,
                    "missing_requested": left is None,
                    "missing_replacement": right is None,
                }
            )
            continue
        rows.append(
            {
                "horizon": horizon,
                "same_board": left["board_sha256"] == right["board_sha256"],
                "same_deep_state": (
                    left["deep_state_sha256"]
                    == right["deep_state_sha256"]
                ),
                "requested_score": left["score"],
                "replacement_score": right["score"],
                "score_delta_replacement_minus_requested": (
                    right["score"] - left["score"]
                ),
                "requested_level_index": left["level_index"],
                "replacement_level_index": right["level_index"],
                "level_delta_replacement_minus_requested": (
                    right["level_index"] - left["level_index"]
                ),
                "requested_state": left["result"]["state"],
                "replacement_state": right["result"]["state"],
            }
        )
    convergent = [
        row["horizon"]
        for row in rows
        if row.get("same_deep_state") is True
    ]
    final_row = next(
        (row for row in rows if row["horizon"] == final_horizon),
        None,
    )
    return {
        "horizons": rows,
        "first_convergent_horizon": min(convergent) if convergent else None,
        "final_score_delta_replacement_minus_requested": (
            final_row.get("score_delta_replacement_minus_requested")
            if final_row
            else None
        ),
        "final_level_delta_replacement_minus_requested": (
            final_row.get("level_delta_replacement_minus_requested")
            if final_row
            else None
        ),
    }


def enumerate_logical_neighborhood(
    game: Any,
    *,
    actions: Sequence[str] = REJOIN_ACTIONS,
    depth: int = REJOIN_DEPTH,
) -> dict[str, tuple[str, ...]]:
    initial_digest = logical_state_digest(game)
    paths = {initial_digest: ()}
    frontier = [(game, ())]
    for _ in range(max(0, int(depth))):
        next_frontier = []
        for current, path in frontier:
            for action in actions:
                trial = copy.deepcopy(current)
                try:
                    perform_action(trial, action)
                except Exception:
                    continue
                digest = logical_state_digest(trial)
                if digest in paths:
                    continue
                next_path = (*path, normalize_action(action))
                paths[digest] = next_path
                next_frontier.append((trial, next_path))
        frontier = next_frontier
    return paths


def shortest_logical_rejoin(
    requested_branch_game: Any,
    replacement_branch_game: Any,
    *,
    actions: Sequence[str] = REJOIN_ACTIONS,
    depth: int = REJOIN_DEPTH,
) -> dict[str, Any]:
    requested = enumerate_logical_neighborhood(
        requested_branch_game,
        actions=actions,
        depth=depth,
    )
    replacement = enumerate_logical_neighborhood(
        replacement_branch_game,
        actions=actions,
        depth=depth,
    )
    common = set(requested) & set(replacement)
    if not common:
        return {
            "found": False,
            "search_depth_per_branch": int(depth),
            "classification": "no_join_within_search_depth",
        }
    digest = min(
        common,
        key=lambda item: (
            len(requested[item]) + len(replacement[item]),
            len(requested[item]),
            len(replacement[item]),
            requested[item],
            replacement[item],
        ),
    )
    requested_path = requested[digest]
    replacement_path = replacement[digest]
    total = len(requested_path) + len(replacement_path)
    if (
        total == 1
        and len(requested_path) == 1
        and not replacement_path
    ):
        classification = "replacement_shortcut"
    elif (
        total == 1
        and not requested_path
        and len(replacement_path) == 1
    ):
        classification = "requested_shortcut"
    elif requested_path and replacement_path:
        classification = "mutually_recoverable"
    else:
        classification = "same_logical_state"
    return {
        "found": True,
        "search_depth_per_branch": int(depth),
        "total_extra_actions_to_join": total,
        "requested_extra_actions": list(requested_path),
        "replacement_extra_actions": list(replacement_path),
        "classification": classification,
        "joined_logical_state_sha256": digest,
    }


def load_artifact(path: Path, index: int) -> dict[str, Any]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if index < 0 or index >= len(rows):
        raise IndexError(f"artifact index {index} outside 0..{len(rows) - 1}")
    return rows[index]


def validate_artifact(
    artifact: dict[str, Any],
    case: ReplacementCase,
) -> None:
    if artifact.get("status") != "safe_arbiter_replaced":
        raise RuntimeError(f"artifact {case.artifact_index} is not a replacement")
    if normalize_action(artifact.get("from_action")) != case.requested_action:
        raise RuntimeError(f"requested action mismatch for {case.case_id}")
    if normalize_action(artifact.get("to_action")) != case.replacement_action:
        raise RuntimeError(f"replacement action mismatch for {case.case_id}")
    if abs(float(artifact.get("margin")) - case.margin) > 1e-9:
        raise RuntimeError(f"margin mismatch for {case.case_id}")


def audit_case(
    case: ReplacementCase,
    *,
    events_root: Path,
    environments: Path,
    artifact_path: Path,
) -> dict[str, Any]:
    artifact = (
        load_artifact(artifact_path, case.artifact_index)
        if case.artifact_index is not None
        else None
    )
    if artifact is not None:
        validate_artifact(artifact, case)
    if case.event_path:
        event_path = Path(case.event_path)
        if not event_path.is_absolute():
            event_path = ROOT / event_path
        event_paths = [event_path] if event_path.is_file() else []
    else:
        event_paths = sorted(
            events_root.glob(f"{case.game}-{case.game_id}_p0_events.jsonl")
        )
    if len(event_paths) != 1:
        raise RuntimeError(
            f"expected one event file for {case.case_id}; found {event_paths}"
        )
    initial, actions = load_events(event_paths[0])
    target_index = next(
        (
            index
            for index, event in enumerate(actions)
            if int(event.get("action_num", -1)) == case.action_num
        ),
        None,
    )
    if target_index is None:
        raise RuntimeError(f"action {case.action_num} not found for {case.case_id}")
    target = actions[target_index]
    expected_recorded_action = (
        case.replacement_action
        if case.recorded_branch == "replacement"
        else case.requested_action
    )
    if case.recorded_branch not in {"requested", "replacement"}:
        raise RuntimeError(
            f"invalid recorded branch for {case.case_id}: {case.recorded_branch}"
        )
    if normalize_action(target.get("action_display")) != expected_recorded_action:
        raise RuntimeError(
            "recorded event action does not equal the declared branch for "
            f"{case.case_id}"
        )

    module_name = f"safe_arbiter_audit_{case.game}_{case.game_id}"
    base = load_game(
        environments,
        case.game,
        case.game_id,
        module_name=module_name,
    )
    replay = replay_exact_prefix(base, initial, actions, target_index)
    before = state_snapshot(base)
    suffix = [
        normalize_action(event["action_display"])
        for event in actions[target_index + 1 :]
    ]
    requested = branch_rollout(base, case.requested_action, suffix)
    replacement = branch_rollout(base, case.replacement_action, suffix)
    requested_branch_game = _branch_game_for_board_check(
        base,
        case.requested_action,
    )
    replacement_branch_game = _branch_game_for_board_check(
        base,
        case.replacement_action,
    )
    rejoin = shortest_logical_rejoin(
        requested_branch_game,
        replacement_branch_game,
    )
    comparison = compare_branch_states(
        requested,
        replacement,
        horizons=DEFAULT_HORIZONS,
        final_horizon=len(suffix),
    )
    recorded_board_match = (
        np.array_equal(
            event_grid(target),
            game_grid(
                _branch_game_for_board_check(base, expected_recorded_action)
            ),
        )
    )
    return {
        "case": {
            "case_id": case.case_id,
            "game": case.game,
            "game_id": case.game_id,
            "action_num": case.action_num,
            "target_action_index": target_index,
            "requested_action": case.requested_action,
            "replacement_action": case.replacement_action,
            "margin": case.margin,
            "artifact_index": case.artifact_index,
            "recorded_branch": case.recorded_branch,
            "event_path": str(event_paths[0].resolve()),
        },
        "artifact": artifact,
        "replay": replay,
        "before": before,
        "recorded_branch_board_match": recorded_board_match,
        "suffix_actions": len(suffix),
        "requested": requested,
        "replacement": replacement,
        "logical_rejoin": rejoin,
        "comparison": comparison,
    }


def _branch_game_for_board_check(base_game: Any, action: str):
    game = copy.deepcopy(base_game)
    perform_action(game, action)
    return game


def build_report(
    *,
    config_path: Path = DEFAULT_CONFIG,
    events_root: Path = DEFAULT_EVENTS,
    environments: Path = DEFAULT_ENVIRONMENTS,
    artifact_path: Path = DEFAULT_ARTIFACTS,
) -> dict[str, Any]:
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    cases = [
        ReplacementCase.from_payload(row)
        for row in payload.get("cases") or []
    ]
    if not cases:
        raise RuntimeError("replacement case list is empty")
    results = [
        audit_case(
            case,
            events_root=events_root,
            environments=environments,
            artifact_path=artifact_path,
        )
        for case in cases
    ]
    materially_diverged = [
        row
        for row in results
        if (
            row["comparison"][
                "final_level_delta_replacement_minus_requested"
            ]
            or 0
        )
        > 0
    ]
    converged = [
        row
        for row in results
        if row["comparison"]["first_convergent_horizon"] is not None
    ]
    all_artifacts_valid = all(
        row["artifact"] is None
        or row["artifact"].get("status") == "safe_arbiter_replaced"
        for row in results
    )
    all_prefixes_exact = all(
        row["replay"]["mismatches"] == 0 for row in results
    )
    all_recorded_branches_match_events = all(
        row["recorded_branch_board_match"] for row in results
    )
    rejoin_class_counts: dict[str, int] = {}
    for row in results:
        classification = row["logical_rejoin"]["classification"]
        rejoin_class_counts[classification] = (
            rejoin_class_counts.get(classification, 0) + 1
        )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "config": str(config_path.resolve()),
            "events": str(events_root.resolve()),
            "environments": str(environments.resolve()),
            "artifacts": str(artifact_path.resolve()),
        },
        "protocol": {
            "restore": "exact native engine replay and board verification",
            "branches": "requested action versus safe-arbiter replacement",
            "continuation": "identical recorded action suffix",
            "horizons": list(DEFAULT_HORIZONS),
            "primary_observation": (
                "final score and completed-level delta after the full recorded "
                "continuation"
            ),
        },
        "checks": {
            "artifacts_valid": all_artifacts_valid,
            "prefixes_exact": all_prefixes_exact,
            "recorded_branches_match_events": (
                all_recorded_branches_match_events
            ),
            "rejoin_search_depth_per_branch": REJOIN_DEPTH,
        },
        "summary": {
            "cases": len(results),
            "unique_logical_pre_states": len(
                {
                    row["before"]["logical_state_sha256"]
                    for row in results
                }
            ),
            "convergent_within_full_suffix": len(converged),
            "materially_diverged_score_or_level": len(materially_diverged),
            "material_divergence_case_ids": [
                row["case"]["case_id"] for row in materially_diverged
            ],
            "logical_rejoin_classification_counts": rejoin_class_counts,
            "replacement_shortcuts": rejoin_class_counts.get(
                "replacement_shortcut",
                0,
            ),
            "requested_shortcuts": rejoin_class_counts.get(
                "requested_shortcut",
                0,
            ),
            "mutually_recoverable": rejoin_class_counts.get(
                "mutually_recoverable",
                0,
            ),
            "no_join_within_depth": rejoin_class_counts.get(
                "no_join_within_search_depth",
                0,
            ),
            "decision": (
                "insufficient_for_dev"
                if len(results) < 10 or len(materially_diverged) < 2
                else "requires_independent_replication"
            ),
        },
        "cases": results,
        "claim_boundary": (
            "The identical recorded suffix was generated after the replacement "
            "action. It is a matched compatibility test, not an unbiased "
            "branch-independent policy and not a hidden-score estimate."
        ),
    }


def _format_horizon(row: dict[str, Any]) -> str:
    if "missing_requested" in row:
        return "| {horizon} | missing | missing |".format(**row)
    return (
        f"| {row['horizon']} | "
        f"{'yes' if row['same_deep_state'] else 'no'} | "
        f"{row['requested_score']} -> {row['replacement_score']} | "
        f"{row['requested_level_index']} -> "
        f"{row['replacement_level_index']} | "
        f"{row['requested_state']} -> {row['replacement_state']} |"
    )


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Safe-Arbiter Replacement Fork Audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Method",
        "",
        "- Replay every recorded prefix in the exact native public engine.",
        "- Deep-copy the verified pre-action environment.",
        "- Execute the requested action on one copy and the safe-arbiter",
        "  replacement on the other.",
        "- Continue both copies with the identical recorded action suffix.",
        "- Compare boards, complete pickle state, score, level, terminal state,",
        "  action count, and available actions.",
        "",
        "This is a matched compatibility audit. The suffix was chosen after the",
        "replacement action, so it is not a hidden-score estimate.",
        "",
        "## Checks",
        "",
        f"- Artifact records valid: `{report['checks']['artifacts_valid']}`",
        f"- Exact prefix replays: `{report['checks']['prefixes_exact']}`",
        "- Declared recorded branches match event boards: "
        f"`{report['checks']['recorded_branches_match_events']}`",
        "- Logical rejoin search depth per branch: "
        f"`{report['checks']['rejoin_search_depth_per_branch']}`",
        "",
        "## Cases",
        "",
        "| Case | Margin | Converged at | Final score delta | Final level delta |",
        "|---|---:|---:|---:|---:|",
    ]
    for result in report["cases"]:
        case = result["case"]
        comparison = result["comparison"]
        lines.append(
            f"| `{case['case_id']}` | {case['margin']:.6f} | "
            f"{comparison['first_convergent_horizon']} | "
            f"{comparison['final_score_delta_replacement_minus_requested']:+d} | "
            f"{comparison['final_level_delta_replacement_minus_requested']:+d} |"
        )
    for result in report["cases"]:
        case = result["case"]
        lines.extend(
            [
                "",
                f"### `{case['case_id']}`",
                "",
                f"`{case['requested_action']}` -> "
                f"`{case['replacement_action']}` at action "
                f"`{case['action_num']}`; suffix "
                f"`{result['suffix_actions']}` actions.",
                "",
                "Logical rejoin: "
                f"`{result['logical_rejoin']['classification']}`; requested "
                f"extra `{result['logical_rejoin'].get('requested_extra_actions')}`, "
                "replacement extra "
                f"`{result['logical_rejoin'].get('replacement_extra_actions')}`.",
                "",
                "| Horizon | Same complete state | Score req -> repl | "
                "Level req -> repl | Terminal req -> repl |",
                "|---:|---|---:|---:|---|",
            ]
        )
        lines.extend(
            _format_horizon(row)
            for row in result["comparison"]["horizons"]
        )
    summary = report["summary"]
    lines.extend(
        [
            "",
            "## Result",
            "",
            f"- Cases: `{summary['cases']}`.",
            "- Unique logical pre-action states: "
            f"`{summary['unique_logical_pre_states']}`.",
            "- Converged within the full recorded suffix: "
            f"`{summary['convergent_within_full_suffix']}`.",
            "- Cases with a positive final level delta: "
            f"`{summary['materially_diverged_score_or_level']}`.",
            "- Replacement shortcuts: "
            f"`{summary['replacement_shortcuts']}`.",
            "- Requested shortcuts: "
            f"`{summary['requested_shortcuts']}`.",
            "- Mutually recoverable joins: "
            f"`{summary['mutually_recoverable']}`.",
            "- No logical join within search depth: "
            f"`{summary['no_join_within_depth']}`.",
            "- Diverged cases: "
            f"`{', '.join(summary['material_divergence_case_ids']) or 'none'}`.",
            f"- Decision: `{summary['decision']}`.",
            "",
            "Recorded-suffix divergence and logical rejoin answer different",
            "questions. A replacement can fail to follow the old suffix while",
            "still landing one action earlier on the requested branch's",
            "durable state. A dev request is not justified until the effect is",
            "both large enough and replicated beyond this game/state family.",
            "",
            "## Claim Boundary",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def run(args: argparse.Namespace) -> dict[str, Any]:
    report = build_report(
        config_path=args.config,
        events_root=args.events,
        environments=args.environments,
        artifact_path=args.artifacts,
    )
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--environments",
        type=Path,
        default=DEFAULT_ENVIRONMENTS,
    )
    parser.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = run(args)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
