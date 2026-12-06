"""Audit ARC3 probe rankings against verified optimal public-game routes.

The audit replays the CC-BY-4.0 25-game route dataset against its bundled game
definitions. At fixed within-level checkpoints it computes the production
candidate's visible evidence, executes alternative probe rankings on restored
engine states, and measures whether they select the verified next action or
reach a future canonical state.

This is an independent ranking audit, not a hidden-score estimator. The routes
are successful-only, so they intentionally do not establish exploration value.
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib.util
import json
import os
import random
import re
import signal
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import numpy as np

from src.arc3_state_evidence import (
    EvidenceConfig,
    arbitrate_probe_modalities,
    summarize_action_effects,
    summarize_board_evidence,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "external" / "maoxin123_arc3_25_optimal"
STATE_EVIDENCE = Path(__file__).with_name("arc3_state_evidence.py")
DATASET_URL = "https://www.kaggle.com/datasets/maoxin123/arc3-25-optimal-solutions"
DATASET_CREDIT = "Xin Mao and ARC-AGI Open Source Community (2026), CC-BY-4.0"
CHECKPOINT_OFFSETS = (4, 8, 16, 24, 32, 48, 64)
FUTURE_WINDOW = 12
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025
ACTION_NAMES = {
    1: "UP",
    2: "DOWN",
    3: "LEFT",
    4: "RIGHT",
    5: "INTERACT",
    6: "MOUSE",
    7: "ACTION7",
}
CONTROL_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT", "ACTION7")
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$"
)
CANONICAL_ACTION_TIMEOUT_SECONDS = 5.0
PROBE_TIMEOUT_SECONDS = 0.1
VERBOSE_AUDIT = os.environ.get("ARC3_ROUTE_AUDIT_VERBOSE") == "1"


class ProbeTimeoutError(RuntimeError):
    """One counterfactual action exceeded the bounded audit budget."""


def _perform_action_with_timeout(game: Any, action: Any, timeout: float):
    def timeout_handler(signum: int, frame: Any) -> None:
        del signum, frame
        raise ProbeTimeoutError(
            f"counterfactual action exceeded {timeout:.1f}s"
        )

    previous = signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, max(0.05, float(timeout)))
    try:
        return game.perform_action(action, raw=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load game module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _game_class_name(path: Path) -> str:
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


def _game_source(dataset: Path, game: str) -> Path:
    matches = sorted(
        (dataset / "environment_files" / game).glob(f"*/{game}.py")
    )
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one game source for {game!r}; found {matches}"
        )
    return matches[0]


def _instantiate(route: dict[str, Any], dataset: Path):
    source = _game_source(dataset, str(route["game_name"]))
    class_name = _game_class_name(source)
    module = _load_module(source, f"optimal_{route['game_name']}")
    return getattr(module, class_name)()


def _action_display(action: dict[str, Any]) -> str:
    action_id = int(action["action_id"])
    if action_id == 6:
        data = action.get("data") or {}
        return f"MOUSE(row={int(data['y'])},col={int(data['x'])})"
    return ACTION_NAMES[action_id]


def _normalize_action(value: Any) -> str:
    text = " ".join(str(value or "").split()).upper()
    match = MOUSE_RE.fullmatch(text)
    if match:
        return f"MOUSE({int(match.group(1))},{int(match.group(2))})"
    return text


def _mouse_coordinate(action: str) -> tuple[int, int] | None:
    match = MOUSE_RE.fullmatch(" ".join(str(action).split()).upper())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _available_control_names(route: dict[str, Any]) -> list[str]:
    return [
        ACTION_NAMES[action_id]
        for action_id in route.get("available_actions") or []
        if action_id in ACTION_NAMES
    ]


def _effect_by_action(
    effects: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    inferred = {
        str(item["action"]): {
            "action": str(item["action"]),
            "reason": f"inferred d={item['expected_delta_rc']}",
            "mixed": False,
            "effect": "inferred",
            "observations": 0,
        }
        for item in effects.get("inferred_controls") or []
    }
    return {
        **inferred,
        **{
            str(item["action"]): item
            for item in effects.get("controls") or []
        },
    }


def _unique_controls(
    items: Iterable[tuple[str, str]],
    *,
    limit: int = 2,
) -> list[dict[str, str]]:
    result = []
    seen = set()
    for action, reason in items:
        action = _normalize_action(action)
        if not action or action in seen:
            continue
        seen.add(action)
        result.append({"action": action, "reason": reason, "kind": "control"})
        if len(result) >= limit:
            break
    return result


def _current_control_rank(
    effects: dict[str, Any],
) -> list[tuple[str, str]]:
    return [
        (str(item["action"]), str(item.get("reason") or "control"))
        for item in effects.get("probe_controls") or []
    ]


def _continuation_candidate(
    last_action: str,
    effects: dict[str, Any],
) -> tuple[str, str] | None:
    action = _normalize_action(last_action)
    if action not in CONTROL_ORDER:
        return None
    row = _effect_by_action(effects).get(action)
    if not row:
        return None
    if row.get("mixed") or row.get("effect") not in {
        "local_change",
        "global_change",
    }:
        return None
    return action, "continue stable effect"


def rank_control_actions(
    strategy: str,
    effects: dict[str, Any],
    board: dict[str, Any],
    recent_actions: Sequence[str],
    *,
    limit: int = 2,
) -> list[dict[str, str]]:
    """Return a bounded control ranking for one registered strategy."""

    current = _current_control_rank(effects)
    last_action = _normalize_action(recent_actions[-1] if recent_actions else "")
    continuation = _continuation_candidate(last_action, effects)
    rows = _effect_by_action(effects)
    mixed = [
        (action, "mixed")
        for action, row in rows.items()
        if row.get("mixed")
    ]
    changes = [
        (action, "changes")
        for action, row in rows.items()
        if not row.get("mixed")
        and row.get("effect") in {"local_change", "global_change"}
    ]
    inferred = [
        (str(item["action"]), f"inferred d={item['expected_delta_rc']}")
        for item in effects.get("inferred_controls") or []
    ]
    untried = [
        (str(action), "untried")
        for action in effects.get("unobserved_controls") or []
    ]
    least_observed = sorted(
        (
            (str(row["action"]), "least observed")
            for row in rows.values()
            if str(row["action"]) in CONTROL_ORDER
        ),
        key=lambda item: (
            int(rows[item[0]].get("observations") or 0),
            CONTROL_ORDER.index(item[0]),
        ),
    )

    if strategy == "current":
        selected = current
    elif strategy == "untried_first":
        selected = untried + mixed + changes + inferred + current
    elif strategy == "mixed_inferred":
        selected = mixed + inferred + changes + untried + current
    elif strategy == "least_observed":
        selected = least_observed + untried + current
    elif strategy == "continuation":
        selected = ([continuation] if continuation else []) + current
    elif strategy == "conditional_cycle":
        selected = (
            current
            if int(board.get("cycle_period") or 0)
            else ([continuation] if continuation else []) + current
        )
    elif strategy == "conditional_noop":
        board_effect = str(board.get("effect") or "")
        last_effect = str(
            (rows.get(last_action) or {}).get("effect")
            or board_effect
            or ""
        )
        risky = bool(
            board.get("border_only")
            or int(board.get("cycle_period") or 0)
            or board_effect in {"noop", "border_only"}
            or last_effect in {"noop", "border_only"}
        )
        selected = (
            current
            if risky
            else ([continuation] if continuation else []) + current
        )
    elif strategy == "cycle_or_noop_then_current":
        selected = current
    else:
        raise ValueError(f"unknown ranking strategy: {strategy}")
    return _unique_controls(selected, limit=limit)


def _candidate_probes(
    effects: dict[str, Any],
    board: dict[str, Any],
    recent_actions: Sequence[str],
) -> dict[str, list[dict[str, str]]]:
    current = rank_control_actions(
        "current",
        effects,
        board,
        recent_actions,
    )
    if current:
        return {"current": current}
    coordinate = (
        board.get("probe_candidates", {}).get("coordinate_probes_rc") or []
    )
    row_col = coordinate[:1]
    return {
        "current": [
            {
                "action": f"MOUSE(row={int(row)},col={int(col)})",
                "reason": "coordinate center",
                "kind": "click",
            }
            for row, col in row_col
        ]
    }


def _strategy_probes(
    effects: dict[str, Any],
    board: dict[str, Any],
    recent_actions: Sequence[str],
) -> dict[str, list[dict[str, str]]]:
    base = _candidate_probes(effects, board, recent_actions)
    controls = base["current"] and all(
        item["kind"] == "control" for item in base["current"]
    )
    if not controls:
        return {
            strategy: list(base["current"])
            for strategy in (
                "current",
                "continuation",
                "conditional_noop",
            )
        }
    result = {}
    for strategy in (
        "current",
        "continuation",
        "conditional_noop",
    ):
        result[strategy] = rank_control_actions(
            strategy,
            effects,
            board,
            recent_actions,
        )
    return result


def _render_action(action: str):
    from arcengine import ActionInput, GameAction

    coordinate = _mouse_coordinate(action)
    if coordinate is not None:
        row, col = coordinate
        return ActionInput(
            id=GameAction.ACTION6,
            data={"x": col, "y": row},
        )
    ids = {value: key for key, value in ACTION_NAMES.items()}
    return ActionInput(id=GameAction.from_id(ids[action]), data={})


def _result_grid(result: Any) -> np.ndarray | None:
    frames = getattr(result, "frame", None)
    if not frames:
        return None
    frame = frames[-1]
    return np.asarray(frame, dtype=np.int16)


def _replay_route(
    route: dict[str, Any],
    dataset: Path,
    snapshots_at: set[int],
) -> dict[str, Any]:
    from arcengine import ActionInput, GameAction

    game = _instantiate(route, dataset)
    frames = [
        np.asarray(
            game.camera.render(game.current_level.get_sprites()),
            dtype=np.int16,
        )
    ]
    levels = [1]
    action_names = [""]
    snapshots = {}
    for action_index, raw in enumerate(route["flat_actions"]):
        result = _perform_action_with_timeout(
            game,
            ActionInput(
                id=GameAction.from_id(int(raw["action_id"])),
                data=dict(raw.get("data") or {}),
            ),
            CANONICAL_ACTION_TIMEOUT_SECONDS,
        )
        grid = _result_grid(result)
        if grid is None:
            raise RuntimeError(
                f"{route['game_name']} returned no frame during canonical replay"
            )
        frames.append(grid)
        levels.append(int(game._score) + 1)
        action_names.append(_action_display(raw))
        if action_index in snapshots_at:
            snapshots[action_index] = copy.deepcopy(game)
    return {
        "frames": frames,
        "levels": levels,
        "actions": action_names,
        "snapshots": snapshots,
    }


def _checkpoint_indices(
    route: dict[str, Any],
    offsets: Sequence[int] = CHECKPOINT_OFFSETS,
) -> list[dict[str, int]]:
    checkpoints = []
    start = 0
    for level_index, actions in enumerate(route["actions_by_level"], start=1):
        for offset in offsets:
            if offset >= len(actions):
                continue
            checkpoints.append(
                {
                    "level": level_index,
                    "offset": offset,
                    "action_index": start + offset - 1,
                    "frame_index": start + offset,
                    "level_start": start,
                    "level_end": start + len(actions),
                }
            )
        start += len(actions)
    return checkpoints


def _future_match(
    probe_grid: np.ndarray,
    frames: Sequence[np.ndarray],
    start: int,
    stop: int,
) -> int | None:
    for frame_index in range(start, min(stop, len(frames))):
        if np.array_equal(probe_grid, frames[frame_index]):
            return frame_index - start + 1
    return None


def _audit_checkpoint(
    route: dict[str, Any],
    replay: dict[str, Any],
    checkpoint: dict[str, int],
) -> dict[str, Any]:
    game = replay["snapshots"][checkpoint["action_index"]]

    frame_index = checkpoint["frame_index"]
    frames = replay["frames"]
    actions = replay["actions"]
    valid_actions = _available_control_names(route)
    if "MOUSE" in valid_actions:
        valid_actions[valid_actions.index("MOUSE")] = "MOUSE"
    effect_start = max(checkpoint["level_start"], frame_index - 32)
    effect_frames = frames[effect_start : frame_index + 1]
    effect_actions = actions[effect_start : frame_index + 1]
    effects = summarize_action_effects(
        effect_frames,
        effect_actions,
        valid_actions=valid_actions,
    )
    recent = frames[max(1, frame_index - 7) : frame_index + 1]
    recent_actions = actions[max(1, frame_index - 7) : frame_index + 1]
    board = summarize_board_evidence(
        frames[frame_index],
        frames[frame_index - 1] if frame_index else None,
        recent,
        config=EvidenceConfig(history_window=8),
        valid_actions=valid_actions,
        last_action=actions[frame_index],
        recent_actions=recent_actions,
    )
    # Score the unmodified production ranking before modality arbitration
    # mutates probe_controls in place.
    probes_by_strategy = _strategy_probes(
        copy.deepcopy(effects),
        copy.deepcopy(board),
        recent_actions,
    )
    board = arbitrate_probe_modalities(board, effects)
    actual_next = actions[frame_index + 1]
    records = []
    level_stop = checkpoint["level_end"] + 1
    execution_cache = {}
    for probes in probes_by_strategy.values():
        for probe in probes:
            action = probe["action"]
            if action in execution_cache:
                continue
            if VERBOSE_AUDIT:
                print(
                    f"probe {route['game_name']} level={checkpoint['level']} "
                    f"offset={checkpoint['offset']} action={action}",
                    file=sys.stderr,
                    flush=True,
                )
            trial = copy.deepcopy(game)
            record = {
                "probe_action": probe["action"],
                "probe_reason": probe["reason"],
                "probe_kind": probe["kind"],
                "actual_next_action": actual_next,
                "matches_actual_next": (
                    _normalize_action(action)
                    == _normalize_action(actual_next)
                ),
                "future_state_offset": None,
                "probe_error": None,
            }
            try:
                result = _perform_action_with_timeout(
                    trial,
                    _render_action(action),
                    PROBE_TIMEOUT_SECONDS,
                )
                grid = _result_grid(result)
                if grid is None:
                    raise RuntimeError("probe returned no frame")
                record["future_state_offset"] = _future_match(
                    grid,
                    frames,
                    frame_index + 1,
                    level_stop,
                )
            except Exception as exc:
                record["probe_error"] = repr(exc)
            execution_cache[action] = record
    for strategy, probes in probes_by_strategy.items():
        executed = [
            dict(
                execution_cache[probe["action"]],
                strategy=strategy,
                rank=rank,
            )
            for rank, probe in enumerate(probes, start=1)
        ]
        records.append(
            {
                "strategy": strategy,
                "probes": executed,
                "rank1_state_hit": bool(
                    executed
                    and executed[0]["future_state_offset"] is not None
                ),
                "any_state_hit": any(
                    item["future_state_offset"] is not None
                    for item in executed
                ),
                "rank1_action_hit": bool(
                    executed and executed[0]["matches_actual_next"]
                ),
                "any_action_hit": any(
                    item["matches_actual_next"] for item in executed
                ),
            }
        )
    return {
        "game": route["game_name"],
        "game_id": route["game_id"],
        "level": checkpoint["level"],
        "offset": checkpoint["offset"],
        "action_index": checkpoint["action_index"],
        "actual_next_action": actual_next,
        "cycle_period": int(board.get("cycle_period") or 0),
        "last_effect": board.get("effect"),
        "effective_window_actions": len(effect_actions) - 1,
        "valid_actions": valid_actions,
        "controls": effects.get("controls") or [],
        "unobserved_controls": effects.get("unobserved_controls") or [],
        "inferred_controls": effects.get("inferred_controls") or [],
        "strategies": records,
    }


def _bootstrap_lower_bound(
    values_by_game: dict[str, list[float]],
    *,
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = BOOTSTRAP_SEED,
) -> float:
    games = sorted(values_by_game)
    if not games:
        return 0.0
    rng = random.Random(seed)
    estimates = []
    for _ in range(iterations):
        sample = [rng.choice(games) for _ in games]
        values = [
            value
            for game in sample
            for value in values_by_game[game]
        ]
        estimates.append(statistics.mean(values) if values else 0.0)
    estimates.sort()
    return estimates[int(0.025 * (len(estimates) - 1))]


def _summarize(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    strategies = sorted(
        {
            strategy["strategy"]
            for record in records
            for strategy in record["strategies"]
        }
    )
    by_strategy = {}
    for strategy_name in strategies:
        selected = [
            strategy
            for record in records
            for strategy in record["strategies"]
            if strategy["strategy"] == strategy_name
        ]
        per_game = defaultdict(list)
        for record in records:
            one = next(
                strategy
                for strategy in record["strategies"]
                if strategy["strategy"] == strategy_name
            )
            per_game[record["game"]].append(float(one["rank1_state_hit"]))
        by_strategy[strategy_name] = {
            "checkpoints": len(selected),
            "rank1_action_hits": sum(
                item["rank1_action_hit"] for item in selected
            ),
            "rank1_state_hits": sum(
                item["rank1_state_hit"] for item in selected
            ),
            "any_action_hits": sum(
                item["any_action_hit"] for item in selected
            ),
            "any_state_hits": sum(
                item["any_state_hit"] for item in selected
            ),
            "probe_errors": sum(
                probe.get("probe_error") is not None
                for item in selected
                for probe in item["probes"]
            ),
            "rank1_action_rate": (
                sum(item["rank1_action_hit"] for item in selected)
                / len(selected)
                if selected
                else 0.0
            ),
            "rank1_state_rate": (
                sum(item["rank1_state_hit"] for item in selected)
                / len(selected)
                if selected
                else 0.0
            ),
            "any_action_rate": (
                sum(item["any_action_hit"] for item in selected)
                / len(selected)
                if selected
                else 0.0
            ),
            "any_state_rate": (
                sum(item["any_state_hit"] for item in selected)
                / len(selected)
                if selected
                else 0.0
            ),
            "rank1_state_game_bootstrap_lower": _bootstrap_lower_bound(
                per_game
            ),
        }
    paired = {}
    for strategy_name in strategies:
        if strategy_name == "current":
            continue
        rank1_by_game = defaultdict(list)
        any_by_game = defaultdict(list)
        for record in records:
            current = next(
                strategy
                for strategy in record["strategies"]
                if strategy["strategy"] == "current"
            )
            treatment = next(
                strategy
                for strategy in record["strategies"]
                if strategy["strategy"] == strategy_name
            )
            rank1_by_game[record["game"]].append(
                float(treatment["rank1_state_hit"])
                - float(current["rank1_state_hit"])
            )
            any_by_game[record["game"]].append(
                float(treatment["any_state_hit"])
                - float(current["any_state_hit"])
            )
        rank1_game_means = {
            game: statistics.mean(values)
            for game, values in rank1_by_game.items()
        }
        any_game_means = {
            game: statistics.mean(values)
            for game, values in any_by_game.items()
        }
        paired[strategy_name] = {
            "rank1_state_mean_delta": statistics.mean(
                rank1_game_means.values()
            ),
            "rank1_state_game_bootstrap_lower": _bootstrap_lower_bound(
                rank1_by_game
            ),
            "any_state_mean_delta": statistics.mean(
                any_game_means.values()
            ),
            "any_state_game_bootstrap_lower": _bootstrap_lower_bound(
                any_by_game
            ),
            "rank1_state_game_wins": sum(
                delta > 0 for delta in rank1_game_means.values()
            ),
            "rank1_state_game_losses": sum(
                delta < 0 for delta in rank1_game_means.values()
            ),
            "rank1_state_game_ties": sum(
                delta == 0 for delta in rank1_game_means.values()
            ),
        }
    strata = {}
    for name, predicate in (
        ("cycle", lambda item: item["cycle_period"] > 0),
        ("no_cycle", lambda item: item["cycle_period"] == 0),
        ("offset_ge_48", lambda item: item["offset"] >= 48),
        ("offset_lt_48", lambda item: item["offset"] < 48),
    ):
        subset = [item for item in records if predicate(item)]
        strata[name] = _summarize_strategies_only(subset, strategies)
    return {
        "games": len({item["game"] for item in records}),
        "checkpoints": len(records),
        "strategies": by_strategy,
        "paired_vs_current": paired,
        "strata": strata,
    }


def _summarize_strategies_only(
    records: Sequence[dict[str, Any]],
    strategies: Sequence[str],
) -> dict[str, Any]:
    output = {}
    for strategy_name in strategies:
        selected = [
            next(
                item
                for item in record["strategies"]
                if item["strategy"] == strategy_name
            )
            for record in records
        ]
        output[strategy_name] = {
            "checkpoints": len(selected),
            "rank1_state_hits": sum(
                item["rank1_state_hit"] for item in selected
            ),
            "any_state_hits": sum(item["any_state_hit"] for item in selected),
            "rank1_state_rate": (
                sum(item["rank1_state_hit"] for item in selected)
                / len(selected)
                if selected
                else 0.0
            ),
            "any_state_rate": (
                sum(item["any_state_hit"] for item in selected)
                / len(selected)
                if selected
                else 0.0
            ),
        }
    return output


def run_audit(
    dataset: Path = DEFAULT_DATASET,
    *,
    selected_games: Sequence[str] | None = None,
    checkpoint_offsets: Sequence[int] = CHECKPOINT_OFFSETS,
) -> dict[str, Any]:
    routes_path = dataset / "all_25_optimal_routes.json"
    routes = json.loads(routes_path.read_text(encoding="utf-8"))
    if selected_games:
        missing = sorted(set(selected_games) - set(routes))
        if missing:
            raise ValueError(f"unknown games: {', '.join(missing)}")
        routes = {
            game: routes[game]
            for game in selected_games
        }
    games = []
    records = []
    for game, route in sorted(routes.items()):
        checkpoints = _checkpoint_indices(route, checkpoint_offsets)
        replay = _replay_route(
            route,
            dataset,
            {item["action_index"] for item in checkpoints},
        )
        game_records = [
            _audit_checkpoint(route, replay, checkpoint)
            for checkpoint in checkpoints
        ]
        print(
            f"optimal-route audit: {game} "
            f"({len(game_records)} checkpoints)",
            file=sys.stderr,
            flush=True,
        )
        records.extend(game_records)
        games.append(
            {
                "game": game,
                "game_id": route["game_id"],
                "levels": route["win_levels"],
                "actions": route["total_actions"],
                "checkpoints": len(game_records),
            }
        )
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "dataset": str(dataset),
        "dataset_url": DATASET_URL,
        "dataset_credit": DATASET_CREDIT,
        "dataset_license": "CC-BY-4.0",
        "routes_sha256": _sha256(routes_path),
        "state_evidence_sha256": _sha256(STATE_EVIDENCE),
        "readme_sha256": _sha256(dataset / "README.md"),
        "purpose": (
            "Independent successful-route ranking audit; not a hidden-score "
            "estimate and not sufficient for promotion without matched A/B."
        ),
        "checkpoint_offsets": list(checkpoint_offsets),
        "future_window": FUTURE_WINDOW,
        "games": games,
        "records": records,
        "summary": _summarize(records),
    }


def merge_game_reports(
    reports: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    if not reports:
        raise ValueError("no per-game reports to merge")
    first = reports[0]
    records = [
        record
        for report in reports
        for record in report.get("records") or []
    ]
    games = [
        game
        for report in reports
        for game in report.get("games") or []
    ]
    route_path = Path(first["dataset"]) / "all_25_optimal_routes.json"
    expected_games = sorted(
        json.loads(route_path.read_text(encoding="utf-8"))
    )
    actual_games = {item["game"] for item in games}
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "dataset": first["dataset"],
        "dataset_url": DATASET_URL,
        "dataset_credit": DATASET_CREDIT,
        "dataset_license": first["dataset_license"],
        "routes_sha256": first["routes_sha256"],
        "state_evidence_sha256": _sha256(STATE_EVIDENCE),
        "readme_sha256": first["readme_sha256"],
        "purpose": first["purpose"],
        "checkpoint_offsets": first["checkpoint_offsets"],
        "future_window": first["future_window"],
        "games": sorted(games, key=lambda item: item["game"]),
        "expected_games": expected_games,
        "missing_games": sorted(set(expected_games) - actual_games),
        "records": records,
        "summary": _summarize(records),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Optimal-Route Ranking Audit",
        "",
        f"- Created: `{report['created_at']}`",
        f"- Dataset license: `{report['dataset_license']}`",
        f"- Dataset credit: {report['dataset_credit']}",
        f"- Dataset URL: {report['dataset_url']}",
        f"- Routes SHA-256: `{report['routes_sha256']}`",
        f"- State-evidence SHA-256: `{report['state_evidence_sha256']}`",
        f"- Games/checkpoints: `{summary['games']}` / `{summary['checkpoints']}`",
        f"- Expected/audited games: "
        f"`{len(report.get('expected_games', []))}` / "
        f"`{summary['games']}`",
        f"- Missing games: `{report.get('missing_games', [])}`",
        f"- Checkpoint offsets: `{report['checkpoint_offsets']}`",
        "",
        "| Strategy | Rank-1 action | Rank-1 state | Any state | "
        "Rank-1 state game-bootstrap lower | Probe errors |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, row in sorted(summary["strategies"].items()):
        lines.append(
            f"| {name} | {row['rank1_action_rate']:.3f} | "
            f"{row['rank1_state_rate']:.3f} | {row['any_state_rate']:.3f} | "
            f"{row['rank1_state_game_bootstrap_lower']:.3f} | "
            f"{row['probe_errors']} |"
        )
    lines.extend(
        [
            "",
            "## Paired ranking deltas vs current",
            "",
            "| Strategy | Mean rank-1 state delta | "
            "Game-bootstrap lower | Win/loss/tie games |",
            "|---|---:|---:|---:|",
        ]
    )
    for name, row in sorted(summary["paired_vs_current"].items()):
        lines.append(
            f"| {name} | {row['rank1_state_mean_delta']:+.3f} | "
            f"{row['rank1_state_game_bootstrap_lower']:+.3f} | "
            f"{row['rank1_state_game_wins']}/"
            f"{row['rank1_state_game_losses']}/"
            f"{row['rank1_state_game_ties']} |"
        )
    lines.extend(
        [
            "",
            "## Strata",
            "",
            "| Stratum | Strategy | Checkpoints | Rank-1 state | Any state |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for stratum, strategies in summary["strata"].items():
        for name, row in sorted(strategies.items()):
            lines.append(
                f"| {stratum} | {name} | {row['checkpoints']} | "
                f"{row['rank1_state_rate']:.3f} | "
                f"{row['any_state_rate']:.3f} |"
            )
    lines.extend(
        [
            "",
            report["purpose"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--game", action="append")
    parser.add_argument("--merge-dir", type=Path)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-markdown", type=Path)
    args = parser.parse_args()
    if args.merge_dir:
        reports = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(args.merge_dir.glob("*.json"))
        ]
        report = merge_game_reports(reports)
    else:
        report = run_audit(args.dataset, selected_games=args.game)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(text, encoding="utf-8")
    if args.output_markdown:
        args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
        args.output_markdown.write_text(
            render_markdown(report),
            encoding="utf-8",
        )
    print(text, end="")


if __name__ == "__main__":
    main()
