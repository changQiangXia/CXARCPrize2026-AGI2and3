"""Counterfactual audit of ARC3 click-selection operators.

The audit restores verified optimal public routes and compares the previous
largest-object click heuristic with the production spatial-repeat click
operator. It evaluates only states immediately before a verified mouse action.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.arc3_state_evidence import (
    EvidenceConfig,
    _click_targets,
    arbitrate_probe_modalities,
    summarize_action_effects,
    summarize_board_evidence,
)
from src.audit_arc3_optimal_route_rankings import (
    DATASET_CREDIT,
    DATASET_URL,
    DEFAULT_DATASET,
    _action_display,
    _instantiate,
    _mouse_coordinate,
    _result_grid,
)


CLICK_GAMES = (
    "bp35",
    "cd82",
    "dc22",
    "ft09",
    "lf52",
    "lp85",
    "r11l",
    "s5i5",
    "sb26",
    "sc25",
    "su15",
    "tn36",
    "vc33",
)
DEFAULT_RADIUS = 16
REPEAT_RADII = (DEFAULT_RADIUS,)
FUTURE_WINDOW = 12
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025
STATE_EVIDENCE = Path(__file__).with_name("arc3_state_evidence.py")
ACTION_NAMES = {
    1: "UP",
    2: "DOWN",
    3: "LEFT",
    4: "RIGHT",
    5: "INTERACT",
    6: "MOUSE",
    7: "ACTION7",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _replay(
    route: dict[str, Any],
    dataset: Path,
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
    actions = [""]
    snapshots = {}
    for action_index, raw in enumerate(route["flat_actions"]):
        result = game.perform_action(
            ActionInput(
                id=GameAction.from_id(int(raw["action_id"])),
                data=dict(raw.get("data") or {}),
            ),
            raw=True,
        )
        grid = _result_grid(result)
        if grid is None:
            raise RuntimeError(
                f"{route['game_name']} returned no frame at {action_index}"
            )
        frames.append(grid)
        levels.append(int(game._score) + 1)
        actions.append(_action_display(raw))
        snapshots[action_index + 1] = copy.deepcopy(game)
    return {
        "frames": frames,
        "levels": levels,
        "actions": actions,
        "snapshots": snapshots,
    }


def _execute_click(
    snapshot: Any,
    coordinate: Sequence[int],
    timeout_seconds: float = 2.0,
) -> tuple[np.ndarray | None, int | None, str | None]:
    import signal

    from arcengine import ActionInput, GameAction

    class ClickTimeout(RuntimeError):
        pass

    def handler(signum: int, frame: Any) -> None:
        del signum, frame
        raise ClickTimeout(
            f"click exceeded {timeout_seconds:.1f}s"
        )

    previous = signal.signal(signal.SIGALRM, handler)
    signal.setitimer(signal.ITIMER_REAL, timeout_seconds)
    try:
        trial = copy.deepcopy(snapshot)
        result = trial.perform_action(
            ActionInput(
                id=GameAction.ACTION6,
                data={
                    "x": int(coordinate[1]),
                    "y": int(coordinate[0]),
                },
            ),
            raw=True,
        )
        return _result_grid(result), int(trial._score), None
    except Exception as exc:
        return None, None, repr(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _state_offset(
    grid: np.ndarray,
    frames: Sequence[np.ndarray],
    levels: Sequence[int],
    frame_index: int,
) -> int | None:
    level = levels[frame_index]
    stop = min(len(frames), frame_index + FUTURE_WINDOW + 1)
    for future_index in range(frame_index + 1, stop):
        if levels[future_index] != level:
            break
        if np.array_equal(grid, frames[future_index]):
            return future_index - frame_index
    return None


def _candidate_at(
    board: dict[str, Any],
    *,
    legacy: bool,
) -> tuple[int, int] | None:
    probes = board.get("probe_candidates") or {}
    coordinates = (
        probes.get("legacy_coordinate_probes_rc")
        if legacy
        else probes.get("coordinate_probes_rc")
    ) or []
    if not coordinates:
        return None
    row, col = coordinates[0]
    return int(row), int(col)


def _bootstrap_lower(values_by_game: dict[str, list[float]]) -> float:
    games = sorted(values_by_game)
    if not games:
        return 0.0
    rng = random.Random(BOOTSTRAP_SEED)
    estimates = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        sample = [rng.choice(games) for _ in games]
        values = [
            value
            for game in sample
            for value in values_by_game[game]
        ]
        estimates.append(statistics.mean(values) if values else 0.0)
    estimates.sort()
    return estimates[int(0.025 * (len(estimates) - 1))]


def _evaluate_checkpoint(
    game: str,
    replay: dict[str, Any],
    action_index: int,
) -> dict[str, Any]:
    frame_index = action_index + 1
    frames = replay["frames"]
    actions = replay["actions"]
    levels = replay["levels"]
    valid_actions = ["MOUSE"]
    effect_start = max(1, frame_index - 31)
    effect_frames = frames[effect_start : frame_index + 1]
    effect_actions = actions[effect_start : frame_index + 1]
    board = summarize_board_evidence(
        frames[frame_index],
        frames[frame_index - 1],
        frames[max(0, frame_index - 7) : frame_index + 1],
        config=EvidenceConfig(history_window=8),
        valid_actions=valid_actions,
        last_action=actions[frame_index],
        recent_actions=actions[frame_index - min(8, frame_index) : frame_index],
    )
    legacy_coordinates = list(
        board.get("probe_candidates", {}).get(
            "coordinate_probes_rc",
            [],
        )
    )
    board.setdefault("probe_candidates", {})[
        "legacy_coordinate_probes_rc"
    ] = legacy_coordinates

    actual_next = actions[frame_index + 1]
    actual_coordinate = _mouse_coordinate(actual_next)
    risky_state = bool(
        board.get("border_only")
        or int(board.get("cycle_period") or 0)
        or board.get("effect") in {"noop", "border_only"}
    )
    strategies = {}
    for radius in (0, *REPEAT_RADII):
        effects = summarize_action_effects(
            effect_frames,
            effect_actions,
            valid_actions=valid_actions,
            click_repeat_radius=radius,
        )
        strategy_board = copy.deepcopy(board)
        strategy_board["action_effects"] = effects
        arbitrate_probe_modalities(
            strategy_board,
            effects,
            max_clicks=1,
            last_click_priority=False,
        )
        candidate = _candidate_at(strategy_board, legacy=False)
        reason = None
        if candidate:
            reason = (
                strategy_board["probe_candidates"]
                .get("coordinate_probe_reasons", {})
                .get(f"{candidate[0]},{candidate[1]}")
            )
        record = {
            "candidate": list(candidate) if candidate else None,
            "reason": reason,
            "action_match": bool(
                candidate and actual_coordinate == candidate
            ),
            "state_offset": None,
            "state_hit": False,
            "level_advance": False,
            "error": None,
        }
        if candidate:
            grid, level_after, error = _execute_click(
                replay["snapshots"][frame_index],
                candidate,
            )
            record["error"] = error
            if grid is not None:
                record["state_offset"] = _state_offset(
                    grid,
                    frames,
                    levels,
                    frame_index,
                )
                record["state_hit"] = record["state_offset"] is not None
                record["level_advance"] = bool(
                    level_after is not None
                    and level_after > int(levels[frame_index] - 1)
                )
        strategies[strategy_name(radius)] = record

    direct_effects = summarize_action_effects(
        effect_frames,
        effect_actions,
        valid_actions=valid_actions,
        click_repeat_radius=DEFAULT_RADIUS,
    )
    direct_candidate = None
    if not risky_state:
        direct_coordinates = (
            direct_effects.get("coordinate_probes_rc") or []
        )
        if direct_coordinates:
            direct_candidate = (
                int(direct_coordinates[0][0]),
                int(direct_coordinates[0][1]),
            )
    direct_record = {
        "candidate": list(direct_candidate) if direct_candidate else None,
        "reason": (
            (direct_effects.get("click_continuation") or {}).get("reason")
            if direct_candidate
            else None
        ),
        "action_match": bool(
            direct_candidate and actual_coordinate == direct_candidate
        ),
        "state_offset": None,
        "state_hit": False,
        "level_advance": False,
        "error": None,
    }
    if direct_candidate:
        grid, level_after, error = _execute_click(
            replay["snapshots"][frame_index],
            direct_candidate,
        )
        direct_record["error"] = error
        if grid is not None:
            direct_record["state_offset"] = _state_offset(
                grid,
                frames,
                levels,
                frame_index,
            )
            direct_record["state_hit"] = (
                direct_record["state_offset"] is not None
            )
            direct_record["level_advance"] = bool(
                level_after is not None
                and level_after > int(levels[frame_index] - 1)
            )
    strategies["last_click_first"] = direct_record

    previous_component = (
        direct_effects["mouse"][0].get("component")
        if direct_effects.get("mouse")
        else None
    )
    shape_candidate = None
    shape_match_count = 0
    if previous_component:
        matching = [
            target
            for target in _click_targets(frames[frame_index])
            if target["color"] == previous_component["color"]
            and target["shape_hash"] == previous_component["shape_hash"]
        ]
        shape_match_count = len(matching)
        if matching:
            nearest = min(
                matching,
                key=lambda target: (
                    abs(
                        target["center"][0]
                        - previous_component["center"][0]
                    )
                    + abs(
                        target["center"][1]
                        - previous_component["center"][1]
                    ),
                    target["bbox"],
                ),
            )
            shape_candidate = tuple(int(value) for value in nearest["center"])
    interact_available = (
        "INTERACT" in (direct_effects.get("valid_actions") or [])
    )
    if risky_state or interact_available:
        shape_candidate = None
    shape_record = {
        "candidate": list(shape_candidate) if shape_candidate else None,
        "reason": "same color/shape nearest" if shape_candidate else None,
        "match_count": shape_match_count,
        "action_match": bool(
            shape_candidate and actual_coordinate == shape_candidate
        ),
        "state_offset": None,
        "state_hit": False,
        "level_advance": False,
        "error": None,
    }
    if shape_candidate:
        grid, level_after, error = _execute_click(
            replay["snapshots"][frame_index],
            shape_candidate,
        )
        shape_record["error"] = error
        if grid is not None:
            shape_record["state_offset"] = _state_offset(
                grid,
                frames,
                levels,
                frame_index,
            )
            shape_record["state_hit"] = (
                shape_record["state_offset"] is not None
            )
            shape_record["level_advance"] = bool(
                level_after is not None
                and level_after > int(levels[frame_index] - 1)
            )
    strategies["shape_nearest_guarded"] = shape_record

    current_targets = _click_targets(frames[frame_index])
    unique_shape_candidate = None
    unique_area_candidate = None
    if previous_component:
        shape_only = [
            target
            for target in current_targets
            if target["shape_hash"] == previous_component["shape_hash"]
        ]
        area_only = [
            target
            for target in current_targets
            if target["pixels"] == previous_component["pixels"]
        ]
        if len(shape_only) == 1:
            unique_shape_candidate = tuple(
                int(value) for value in shape_only[0]["center"]
            )
        if len(area_only) == 1:
            unique_area_candidate = tuple(
                int(value) for value in area_only[0]["center"]
            )
    if risky_state or interact_available:
        unique_shape_candidate = None
        unique_area_candidate = None

    for name, candidate in (
        ("unique_shape_guarded", unique_shape_candidate),
        ("unique_area_guarded", unique_area_candidate),
    ):
        record = {
            "candidate": list(candidate) if candidate else None,
            "reason": name if candidate else None,
            "action_match": bool(
                candidate and actual_coordinate == candidate
            ),
            "state_offset": None,
            "state_hit": False,
            "level_advance": False,
            "error": None,
        }
        if candidate:
            grid, level_after, error = _execute_click(
                replay["snapshots"][frame_index],
                candidate,
            )
            record["error"] = error
            if grid is not None:
                record["state_offset"] = _state_offset(
                    grid,
                    frames,
                    levels,
                    frame_index,
                )
                record["state_hit"] = record["state_offset"] is not None
                record["level_advance"] = bool(
                    level_after is not None
                    and level_after > int(levels[frame_index] - 1)
                )
        strategies[name] = record

    legacy_candidate = _candidate_at(board, legacy=True)
    legacy_record = {
        "candidate": list(legacy_candidate) if legacy_candidate else None,
        "action_match": bool(
            legacy_candidate and actual_coordinate == legacy_candidate
        ),
        "state_offset": None,
        "state_hit": False,
        "level_advance": False,
        "error": None,
    }
    if legacy_candidate:
        grid, level_after, error = _execute_click(
            replay["snapshots"][frame_index],
            legacy_candidate,
        )
        legacy_record["error"] = error
        if grid is not None:
            legacy_record["state_offset"] = _state_offset(
                grid,
                frames,
                levels,
                frame_index,
            )
            legacy_record["state_hit"] = (
                legacy_record["state_offset"] is not None
            )
            legacy_record["level_advance"] = bool(
                level_after is not None
                and level_after > int(levels[frame_index] - 1)
            )
    return {
        "game": game,
        "action_index": action_index,
        "actual_next_action": actual_next,
        "level": levels[frame_index],
        "legacy": legacy_record,
        "strategies": strategies,
    }


def strategy_name(radius: int) -> str:
    if radius == 0:
        return "safe_components"
    return f"repeat_radius_{radius}"


def _strategy_item(
    record: dict[str, Any],
    name: str,
) -> dict[str, Any]:
    if name == "repeat_click_first":
        direct = record["strategies"]["last_click_first"]
        if (
            direct.get("reason") == "repeat click target"
            and "INTERACT" not in record.get("valid_actions", [])
        ):
            return direct
        return record["strategies"][strategy_name(DEFAULT_RADIUS)]
    if name == "shape_nearest_count8":
        direct = record["strategies"]["last_click_first"]
        if (
            direct.get("reason") == "repeat click target"
            and "INTERACT" not in record.get("valid_actions", [])
        ):
            return direct
        shape = record["strategies"]["shape_nearest_guarded"]
        if 0 < int(shape.get("match_count") or 0) <= 8:
            return shape
        return record["strategies"][strategy_name(DEFAULT_RADIUS)]
    if name == "shape_nearest_count1":
        direct = record["strategies"]["last_click_first"]
        if (
            direct.get("reason") == "repeat click target"
            and "INTERACT" not in record.get("valid_actions", [])
        ):
            return direct
        shape = record["strategies"]["shape_nearest_guarded"]
        if int(shape.get("match_count") or 0) == 1:
            return shape
        return record["strategies"][strategy_name(DEFAULT_RADIUS)]
    if name == "combined_unique_successors":
        direct = record["strategies"]["last_click_first"]
        if (
            direct.get("reason") == "repeat click target"
            and "INTERACT" not in record.get("valid_actions", [])
        ):
            return direct
        shape = record["strategies"]["shape_nearest_guarded"]
        if int(shape.get("match_count") or 0) == 1:
            return shape
        for candidate_name in (
            "unique_shape_guarded",
            "unique_area_guarded",
        ):
            candidate = record["strategies"][candidate_name]
            if candidate.get("candidate"):
                return candidate
        return record["strategies"][strategy_name(DEFAULT_RADIUS)]
    if name == "legacy":
        return record["legacy"]
    return record["strategies"][name]


def _summary(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    names = [
        "legacy",
        *(strategy_name(radius) for radius in (0, *REPEAT_RADII)),
        "last_click_first",
        "repeat_click_first",
        "shape_nearest_guarded",
        "shape_nearest_count8",
        "shape_nearest_count1",
        "unique_shape_guarded",
        "unique_area_guarded",
        "combined_unique_successors",
    ]
    output = {}
    for name in names:
        values = []
        per_game = defaultdict(list)
        reasons = Counter()
        for record in records:
            item = _strategy_item(record, name)
            value = float(
                item["state_hit"] or item["level_advance"]
            )
            values.append(value)
            per_game[record["game"]].append(value)
            if item.get("reason"):
                reasons[item["reason"]] += int(value)
        paired = defaultdict(list)
        paired_production = defaultdict(list)
        if name != "legacy":
            for record in records:
                legacy = (
                    record["legacy"]["state_hit"]
                    or record["legacy"]["level_advance"]
                )
                current = _strategy_item(record, name)
                paired[record["game"]].append(
                    float(current["state_hit"] or current["level_advance"])
                    - float(legacy)
                )
            game_means = {
                game: statistics.mean(items)
                for game, items in paired.items()
            }
            paired_delta = statistics.mean(game_means.values())
            bootstrap_lower = _bootstrap_lower(paired)
            wins = sum(value > 0 for value in game_means.values())
            losses = sum(value < 0 for value in game_means.values())
            ties = sum(value == 0 for value in game_means.values())
            production_name = strategy_name(DEFAULT_RADIUS)
            for record in records:
                production = _strategy_item(record, production_name)
                current = _strategy_item(record, name)
                paired_production[record["game"]].append(
                    float(current["state_hit"] or current["level_advance"])
                    - float(
                        production["state_hit"]
                        or production["level_advance"]
                    )
                )
            production_means = {
                game: statistics.mean(items)
                for game, items in paired_production.items()
            }
            production_delta = statistics.mean(production_means.values())
            production_lower = _bootstrap_lower(paired_production)
            production_wins = sum(
                value > 0 for value in production_means.values()
            )
            production_losses = sum(
                value < 0 for value in production_means.values()
            )
            production_ties = sum(
                value == 0 for value in production_means.values()
            )
        else:
            paired_delta = 0.0
            bootstrap_lower = 0.0
            wins = losses = ties = 0
            production_delta = production_lower = 0.0
            production_wins = production_losses = production_ties = 0
        output[name] = {
            "checkpoints": len(values),
            "state_hits": int(sum(values)),
            "state_hit_rate": (
                statistics.mean(values) if values else 0.0
            ),
            "action_matches": sum(
                bool(
                    _strategy_item(record, name)["action_match"]
                )
                for record in records
            ),
            "errors": sum(
                _strategy_item(record, name)["error"]
                is not None
                for record in records
            ),
            "paired_delta_vs_legacy": paired_delta,
            "paired_game_bootstrap_lower": bootstrap_lower,
            "game_wins": wins,
            "game_losses": losses,
            "game_ties": ties,
            "paired_delta_vs_repeat_16": production_delta,
            "paired_vs_repeat_16_bootstrap_lower": production_lower,
            "vs_repeat_16_game_wins": production_wins,
            "vs_repeat_16_game_losses": production_losses,
            "vs_repeat_16_game_ties": production_ties,
            "reason_success_counts": dict(reasons),
        }
    return {
        "games": len({record["game"] for record in records}),
        "checkpoints": len(records),
        "strategies": output,
    }


def run_audit(
    dataset: Path = DEFAULT_DATASET,
    *,
    selected_games: Sequence[str] | None = None,
    window_stride: int = 1,
) -> dict[str, Any]:
    routes_path = dataset / "all_25_optimal_routes.json"
    routes = json.loads(routes_path.read_text(encoding="utf-8"))
    games_to_run = list(selected_games or CLICK_GAMES)
    missing = sorted(set(games_to_run) - set(routes))
    if missing:
        raise ValueError(f"unknown games: {', '.join(missing)}")
    games = []
    records = []
    for game in games_to_run:
        route = routes[game]
        replay = _replay(route, dataset)
        flat = route["flat_actions"]
        eligible_indices = []
        for action_index, action in enumerate(flat[:-1]):
            if (
                int(action["action_id"]) != 6
                or int(flat[action_index + 1]["action_id"]) != 6
            ):
                continue
            eligible_indices.append(action_index)
        stride = max(1, int(window_stride))
        game_records = []
        for action_index in eligible_indices[::stride]:
            game_records.append(
                _evaluate_checkpoint(game, replay, action_index)
            )
        records.extend(game_records)
        print(
            f"click-operator audit: {game} ({len(game_records)} windows)",
            file=sys.stderr,
            flush=True,
        )
        games.append(
            {
                "game": game,
                "game_id": route["game_id"],
                "windows": len(game_records),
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
        "games": games,
        "records": records,
        "summary": _summary(records),
        "claim_boundary": (
            "Successful public-route click ranking audit. It validates "
            "canonical-state selection but is not a hidden-score estimate."
        ),
    }


def merge_game_reports(
    reports: Sequence[dict[str, Any]],
    *,
    expected_games: Sequence[str] | None = None,
) -> dict[str, Any]:
    if not reports:
        raise ValueError("no per-game reports to merge")
    first = reports[0]
    records = [
        record
        for report in reports
        for record in report.get("records") or []
    ]
    routes_path = Path(first["dataset"]) / "all_25_optimal_routes.json"
    routes = json.loads(routes_path.read_text(encoding="utf-8"))
    for record in records:
        record["valid_actions"] = [
            ACTION_NAMES[int(action_id)]
            for action_id in routes[record["game"]].get(
                "available_actions",
                [],
            )
            if int(action_id) in ACTION_NAMES
        ]
    games = [
        game
        for report in reports
        for game in report.get("games") or []
    ]
    expected = set(expected_games or CLICK_GAMES)
    actual = {game["game"] for game in games}
    games = [game for game in games if game["game"] in expected]
    records = [
        record for record in records if record["game"] in expected
    ]
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "dataset": first["dataset"],
        "dataset_url": first["dataset_url"],
        "dataset_credit": first["dataset_credit"],
        "dataset_license": first["dataset_license"],
        "routes_sha256": first["routes_sha256"],
        "state_evidence_sha256": _sha256(STATE_EVIDENCE),
        "games": sorted(games, key=lambda item: item["game"]),
        "expected_games": sorted(expected),
        "missing_games": sorted(expected - actual),
        "records": records,
        "summary": _summary(records),
        "claim_boundary": first["claim_boundary"],
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Click-Operator Audit",
        "",
        f"- Created: `{report['created_at']}`",
        f"- Dataset credit: {report['dataset_credit']}",
        f"- Dataset URL: {report['dataset_url']}",
        f"- State-evidence SHA-256: `{report['state_evidence_sha256']}`",
        f"- Games/windows: `{summary['games']}` / `{summary['checkpoints']}`",
        f"- Expected/audited games: "
        f"`{len(report.get('expected_games', []))}` / "
        f"`{summary['games']}`",
        f"- Missing games: `{report.get('missing_games', [])}`",
        "",
        "| Strategy | State hits | Rate | Exact actions | Errors | "
        "Paired delta | Bootstrap lower | W/L/T |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in summary["strategies"].items():
        lines.append(
            f"| {name} | {row['state_hits']}/{row['checkpoints']} | "
            f"{row['state_hit_rate']:.3f} | {row['action_matches']} | "
            f"{row['errors']} | {row['paired_delta_vs_legacy']:+.3f} | "
            f"{row['paired_game_bootstrap_lower']:+.3f} | "
            f"{row['game_wins']}/{row['game_losses']}/{row['game_ties']} |"
        )
    lines.extend(
        [
            "",
            "## Paired against current click-first fallback",
            "",
            "| Strategy | Delta vs `repeat_radius_16` | Bootstrap lower | W/L/T |",
            "|---|---:|---:|---:|",
        ]
    )
    for name, row in summary["strategies"].items():
        if name == "legacy":
            continue
        lines.append(
            f"| {name} | {row['paired_delta_vs_repeat_16']:+.3f} | "
            f"{row['paired_vs_repeat_16_bootstrap_lower']:+.3f} | "
            f"{row['vs_repeat_16_game_wins']}/"
            f"{row['vs_repeat_16_game_losses']}/"
            f"{row['vs_repeat_16_game_ties']} |"
        )
    lines.extend(["", report["claim_boundary"], ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--game", action="append")
    parser.add_argument("--merge-dir", type=Path)
    parser.add_argument("--merge-game", action="append")
    parser.add_argument("--window-stride", type=int, default=1)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-markdown", type=Path)
    args = parser.parse_args()
    if args.merge_dir:
        reports = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(args.merge_dir.glob("*.json"))
        ]
        report = merge_game_reports(
            reports,
            expected_games=args.merge_game,
        )
    else:
        report = run_audit(
            args.dataset,
            selected_games=args.game,
            window_stride=args.window_stride,
        )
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
