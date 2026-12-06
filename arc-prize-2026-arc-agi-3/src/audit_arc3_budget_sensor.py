"""Audit a read-only action-budget sensor on the parametric-25 games.

The sensor looks only for compact, contiguous colour runs on the outer eight
rows/columns.  A candidate is an action meter when the same run shrinks
monotonically, its movement is approximately linear in action count, and a
repeated-action depletion probe preserves the level until the run reaches
zero and the environment reports GAME_OVER.

Parametric-25 is evaluation-only.  This module records aggregate behaviour and
must not be used to train a model or as hidden-score evidence.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_BUDGET_SENSOR_AUDIT_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_BUDGET_SENSOR_AUDIT_20261031.md"
DEFAULT_SEEDS = (10000,)
EDGE_BAND = 8
MIN_PREFIX_FRAMES = 4
MIN_START_COUNT = 3
MIN_NONZERO_CHANGES = 3
MIN_DELTA_CONSISTENCY = 0.70
MIN_LINEAR_R2 = 0.95
MAX_PROBE_ACTIONS = 256
MOUSE_PROBE_CELLS = (
    (32, 32),
    (4, 4),
    (60, 60),
    (32, 4),
    (4, 32),
    (60, 32),
    (32, 60),
    (12, 12),
    (52, 52),
)


@dataclass(frozen=True)
class CounterTrack:
    side: str
    orientation: str
    index: int
    color: int
    values: tuple[int, ...]
    slope: float
    intercept: float
    r2: float
    delta_consistency: float
    quantum: int

    @property
    def start_count(self) -> int:
        return self.values[0]

    @property
    def end_count(self) -> int:
        return self.values[-1]

    @property
    def transitions(self) -> int:
        return len(self.values) - 1

    @property
    def nonzero_changes(self) -> int:
        return sum(left != right for left, right in zip(self.values, self.values[1:]))

    def as_dict(self) -> dict[str, Any]:
        return {
            "side": self.side,
            "orientation": self.orientation,
            "index": self.index,
            "color": self.color,
            "start_count": self.start_count,
            "end_count": self.end_count,
            "transitions": self.transitions,
            "slope": self.slope,
            "r2": self.r2,
            "delta_consistency": self.delta_consistency,
            "quantum": self.quantum,
            "values": list(self.values),
        }


def longest_run(line: Iterable[int], color: int) -> int:
    """Return the longest contiguous run of ``color`` in one row or column."""
    best = 0
    current = 0
    for value in line:
        if int(value) == int(color):
            current += 1
            best = max(best, current)
        else:
            current = 0
    return best


def _longest_color_runs(sequences: np.ndarray) -> np.ndarray:
    """Vectorised longest run per frame and colour for one edge line."""
    values = np.asarray(sequences, dtype=np.int16)
    if values.ndim != 2:
        raise ValueError("sequences must be frames x line length")
    best = np.zeros((values.shape[0], 16), dtype=np.int16)
    current = np.zeros_like(best)
    colors = np.arange(16, dtype=np.int16)[None, :]
    for index in range(values.shape[1]):
        current = np.where(values[:, index, None] == colors, current + 1, 0)
        best = np.maximum(best, current)
    return best


def _line(frame: np.ndarray, track: CounterTrack) -> np.ndarray:
    if track.orientation == "row":
        return np.asarray(frame[track.index, :])
    return np.asarray(frame[:, track.index])


def _fit(values: np.ndarray) -> tuple[float, float, float]:
    x = np.arange(len(values), dtype=float)
    slope, intercept = np.polyfit(x, values, 1)
    prediction = slope * x + intercept
    denominator = float(np.sum((values - values.mean()) ** 2))
    if denominator <= 1e-12:
        r2 = 0.0
    else:
        r2 = 1.0 - float(np.sum((values - prediction) ** 2)) / denominator
    return float(slope), float(intercept), max(0.0, min(1.0, r2))


def scan_counter_tracks(
    frames: list[np.ndarray] | tuple[np.ndarray, ...],
    *,
    edge_band: int = EDGE_BAND,
    min_prefix_frames: int = MIN_PREFIX_FRAMES,
    min_start_count: int = MIN_START_COUNT,
    min_nonzero_changes: int = MIN_NONZERO_CHANGES,
    min_delta_consistency: float = MIN_DELTA_CONSISTENCY,
    min_linear_r2: float = MIN_LINEAR_R2,
) -> list[CounterTrack]:
    """Find compact, monotonically shrinking edge counters.

    This is intentionally conservative.  A result is a *counter candidate*,
    not by itself proof that the counter is an action budget.
    """
    if len(frames) < min_prefix_frames:
        return []
    arrays = [np.asarray(frame, dtype=np.int16) for frame in frames]
    shape = arrays[0].shape
    if any(frame.shape != shape for frame in arrays):
        return []
    height, width = shape
    tracks: list[CounterTrack] = []

    line_specs: list[tuple[str, str, int]] = []
    for index in range(min(edge_band, height)):
        line_specs.append(("top", "row", index))
    for index in range(max(0, height - edge_band), height):
        line_specs.append(("bottom", "row", index))
    for index in range(min(edge_band, width)):
        line_specs.append(("left", "col", index))
    for index in range(max(0, width - edge_band), width):
        line_specs.append(("right", "col", index))

    for side, orientation, index in line_specs:
        if orientation == "row":
            sequences = np.asarray([frame[index, :] for frame in arrays])
        else:
            sequences = np.asarray([frame[:, index] for frame in arrays])
        run_counts = _longest_color_runs(sequences)
        for color in range(16):
            values = run_counts[:, color].astype(float)
            if (
                max(values) < min_start_count
                or len(set(int(value) for value in values)) < 3
            ):
                continue
            deltas = np.diff(values)
            nonzero = [int(delta) for delta in deltas if delta]
            if (
                len(nonzero) < min_nonzero_changes
                or any(delta > 0 for delta in nonzero)
            ):
                continue
            zero_changes = int(np.sum(deltas == 0))
            if zero_changes > max(2, len(deltas) // 4):
                continue
            magnitudes = [-delta for delta in nonzero]
            quantum = max(1, int(round(statistics.median(magnitudes))))
            mode_count = sum(
                abs(magnitude - quantum) <= 1
                for magnitude in magnitudes
            )
            consistency = mode_count / len(deltas)
            if consistency < min_delta_consistency:
                continue
            slope, intercept, r2 = _fit(values)
            if slope >= 0 or r2 < min_linear_r2:
                continue
            tracks.append(
                CounterTrack(
                    side=side,
                    orientation=orientation,
                    index=index,
                    color=color,
                    values=tuple(int(value) for value in values),
                    slope=slope,
                    intercept=intercept,
                    r2=r2,
                    delta_consistency=consistency,
                    quantum=max(1, int(quantum)),
                )
            )
    return tracks


def pick_counter_track(
    frames: list[np.ndarray] | tuple[np.ndarray, ...],
) -> CounterTrack | None:
    """Choose the strongest shrinking counter from a frame prefix."""
    tracks = scan_counter_tracks(frames)
    if not tracks:
        return None
    return sorted(
        tracks,
        key=lambda track: (
            track.r2,
            track.delta_consistency,
            track.nonzero_changes,
            track.start_count,
            -track.quantum,
        ),
        reverse=True,
    )[0]


def estimate_remaining_actions(
    frames: list[np.ndarray] | tuple[np.ndarray, ...],
) -> dict[str, Any] | None:
    """Estimate remaining ordinary actions from a visible shrinking counter."""
    track = pick_counter_track(frames)
    if track is None or track.slope >= 0:
        return None
    remaining = max(
        0,
        int(math.ceil(track.end_count / max(1e-9, -track.slope))),
    )
    confidence = min(
        1.0,
        max(
            0.0,
            (
                min(1.0, (len(frames) - MIN_PREFIX_FRAMES + 1) / 6.0)
                * track.delta_consistency
                * track.r2
            ),
        ),
    )
    return {
        "active": True,
        "remaining_actions": remaining,
        "confidence": confidence,
        "observed_actions": len(frames) - 1,
        "track": track.as_dict(),
    }


def _load_arcgames():
    try:
        from arcgames.bench import GAMES, make, solution
    except ImportError as exc:
        raise RuntimeError(
            "budget audit requires the parametric-25 Python 3.12 venv"
        ) from exc
    return GAMES, make, solution


def _recorded_route(
    adapter: Any,
    *,
    game_id: str,
    seed: int,
    level: int,
    solution: Any,
) -> tuple[list[np.ndarray], Any]:
    current = copy.deepcopy(adapter)
    plan = solution(game_id, seed, level)
    frames = [np.asarray(current.current_frame(), dtype=np.int16).copy()]
    if plan is None:
        return frames, current
    start_level = int(current.current_level_index())
    for action_id, data in plan:
        result = current.step(int(action_id), dict(data or {}))
        frame = np.asarray(result.frame_after, dtype=np.int16)
        if int(current.current_level_index()) != start_level:
            break
        frames.append(frame.copy())
    return frames, current


def find_route_counter_level(
    adapter: Any,
    *,
    game_id: str,
    seed: int,
    solution: Any,
) -> tuple[int | None, CounterTrack | None, list[np.ndarray]]:
    """Find the first level whose reference route exposes a shrinking counter."""
    current = copy.deepcopy(adapter)
    for level in range(int(current.win_levels)):
        frames, _ = _recorded_route(
            current,
            game_id=game_id,
            seed=seed,
            level=level,
            solution=solution,
        )
        track = pick_counter_track(frames)
        if track is not None:
            return level, track, frames
        plan = solution(game_id, seed, level)
        if plan is None:
            break
        progressed = False
        for action_id, data in plan:
            before = int(current.current_level_index())
            current.step(int(action_id), dict(data or {}))
            if int(current.current_level_index()) != before:
                progressed = True
                break
        if not progressed:
            break
    return None, None, []


def _action_candidates(available_actions: Iterable[int]) -> list[tuple[int, dict[str, Any]]]:
    actions = {int(action) for action in available_actions}
    candidates: list[tuple[int, dict[str, Any]]] = []
    for action_id in (1, 2, 3, 4, 5, 7):
        if action_id in actions:
            candidates.append((action_id, {}))
    if 6 in actions:
        candidates.extend(
            (6, {"x": x, "y": y}) for x, y in MOUSE_PROBE_CELLS
        )
    return candidates


def _advance_to_level(
    adapter: Any,
    *,
    game_id: str,
    seed: int,
    level: int,
    solution: Any,
) -> Any:
    current = copy.deepcopy(adapter)
    for prior_level in range(level):
        plan = solution(game_id, seed, prior_level)
        if plan is None:
            raise RuntimeError(f"missing route before level {level}")
        for action_id, data in plan:
            current.step(int(action_id), dict(data or {}))
    if int(current.current_level_index()) != level:
        raise RuntimeError(
            f"route did not reach level {level}: "
            f"{int(current.current_level_index())}"
        )
    return current


def _probe_repeated_action(
    adapter: Any,
    *,
    game_id: str,
    seed: int,
    level: int,
    action_id: int,
    data: dict[str, Any],
    solution: Any,
    max_actions: int = MAX_PROBE_ACTIONS,
) -> tuple[list[np.ndarray] | None, str]:
    current = _advance_to_level(
        adapter,
        game_id=game_id,
        seed=seed,
        level=level,
        solution=solution,
    )
    frames = [np.asarray(current.current_frame(), dtype=np.int16).copy()]
    for _ in range(max_actions):
        try:
            result = current.step(int(action_id), dict(data))
        except Exception:
            return None, "step_error"
        frames.append(
            np.asarray(result.frame_after, dtype=np.int16).copy()
        )
        if int(current.current_level_index()) != level:
            return None, "level_changed"
        state = str(current.state())
        if state.endswith("GAME_OVER"):
            return frames, "game_over"
        if state.endswith("WIN"):
            return None, "win"
    return None, "timeout"


def confirm_action_budget(
    adapter: Any,
    *,
    game_id: str,
    seed: int,
    level: int,
    route_track: CounterTrack | None,
    solution: Any,
) -> dict[str, Any] | None:
    """Confirm that a visible edge counter tracks actions until GAME_OVER."""
    for action_id, data in _action_candidates(adapter.available_actions):
        frames, reason = _probe_repeated_action(
            adapter,
            game_id=game_id,
            seed=seed,
            level=level,
            action_id=action_id,
            data=data,
            solution=solution,
        )
        if frames is None:
            continue
        full_track = pick_counter_track(frames)
        if full_track is None:
            continue
        same_visual_track = route_track is None or (
            full_track.side == route_track.side
            and full_track.orientation == route_track.orientation
            and abs(full_track.index - route_track.index) <= 1
        )
        terminal_count = longest_run(
            _line(frames[-1], full_track),
            full_track.color,
        )
        if (
            not same_visual_track
            or terminal_count > max(2, full_track.quantum * 2)
        ):
            continue
        return {
            "confirmed": True,
            "reason": reason,
            "level": level + 1,
            "action_id": action_id,
            "action_data": data,
            "terminal_actions": len(frames) - 1,
            "track": full_track.as_dict(),
            "frames": frames,
        }
    return None


def evaluate_probe_estimates(
    frames: list[np.ndarray],
) -> dict[str, Any]:
    """Evaluate prefix-only remaining-action estimates on one probe."""
    terminal_actions = len(frames) - 1
    rows: list[dict[str, Any]] = []
    for observed_actions in range(MIN_PREFIX_FRAMES - 1, terminal_actions):
        estimate = estimate_remaining_actions(frames[: observed_actions + 1])
        if estimate is None:
            continue
        predicted = int(estimate["remaining_actions"])
        actual = terminal_actions - observed_actions
        rows.append(
            {
                "observed_actions": observed_actions,
                "predicted_remaining": predicted,
                "actual_remaining": actual,
                "absolute_error": abs(predicted - actual),
                "signed_error": predicted - actual,
                "confidence": estimate["confidence"],
                "track": estimate["track"],
            }
        )
    if not rows:
        return {
            "predictions": 0,
            "detection_rate": 0.0,
            "rows": [],
        }
    attempted = terminal_actions - (MIN_PREFIX_FRAMES - 1)
    errors = [row["absolute_error"] for row in rows]
    by_observed = {}
    for observed_actions in sorted(
        {row["observed_actions"] for row in rows}
    ):
        bucket = [
            row for row in rows if row["observed_actions"] == observed_actions
        ]
        bucket_errors = [row["absolute_error"] for row in bucket]
        by_observed[str(observed_actions)] = {
            "predictions": len(bucket),
            "mae": statistics.mean(bucket_errors),
            "max_absolute_error": max(bucket_errors),
            "within_1": statistics.mean(error <= 1 for error in bucket_errors),
            "within_2": statistics.mean(error <= 2 for error in bucket_errors),
            "mean_confidence": statistics.mean(
                row["confidence"] for row in bucket
            ),
        }
    confidence_summaries = {}
    for threshold in (0.5, 0.75):
        bucket = [row for row in rows if row["confidence"] >= threshold]
        bucket_errors = [row["absolute_error"] for row in bucket]
        confidence_summaries[str(threshold)] = {
            "predictions": len(bucket),
            "coverage": len(bucket) / len(rows),
            "mae": statistics.mean(bucket_errors) if bucket else None,
            "max_absolute_error": max(bucket_errors) if bucket else None,
            "within_1": (
                statistics.mean(error <= 1 for error in bucket_errors)
                if bucket
                else None
            ),
            "within_2": (
                statistics.mean(error <= 2 for error in bucket_errors)
                if bucket
                else None
            ),
        }
    return {
        "predictions": len(rows),
        "attempted": attempted,
        "detection_rate": len(rows) / attempted,
        "mae": statistics.mean(errors),
        "max_absolute_error": max(errors),
        "within_1": statistics.mean(error <= 1 for error in errors),
        "within_2": statistics.mean(error <= 2 for error in errors),
        "overprediction_rate": statistics.mean(
            row["signed_error"] > 0 for row in rows
        ),
        "underprediction_rate": statistics.mean(
            row["signed_error"] < 0 for row in rows
        ),
        "by_observed_actions": by_observed,
        "confidence_thresholds": confidence_summaries,
        "rows": rows,
    }


def audit_game(
    *,
    game_id: str,
    seed: int,
    make: Any,
    solution: Any,
) -> dict[str, Any]:
    adapter = make(game_id, seed=seed)
    adapter.reset()
    level, route_track, route_frames = find_route_counter_level(
        adapter,
        game_id=game_id,
        seed=seed,
        solution=solution,
    )
    if level is None or route_track is None:
        return {
            "game": game_id,
            "route_counter": False,
            "budget_confirmed": False,
            "reason": "no_route_counter",
        }
    confirmation = confirm_action_budget(
        adapter,
        game_id=game_id,
        seed=seed,
        level=level,
        route_track=route_track,
        solution=solution,
    )
    if confirmation is None:
        return {
            "game": game_id,
            "route_counter": True,
            "budget_confirmed": False,
            "reason": "depletion_probe_failed",
            "route_level": level + 1,
            "route_frames": len(route_frames),
            "route_track": route_track.as_dict(),
        }
    probe_frames = confirmation.pop("frames")
    estimates = evaluate_probe_estimates(probe_frames)
    estimates.pop("rows")
    return {
        "game": game_id,
        "route_counter": True,
        "budget_confirmed": True,
        "route_level": level + 1,
        "route_frames": len(route_frames),
        "route_track": route_track.as_dict(),
        "confirmation": confirmation,
        "estimates": estimates,
    }


def _aggregate(games: list[dict[str, Any]]) -> dict[str, Any]:
    confirmed = [game for game in games if game["budget_confirmed"]]
    predictions = [game for game in confirmed if game["estimates"]["predictions"]]
    errors = [
        game["estimates"]["mae"]
        for game in predictions
        if game["estimates"].get("mae") is not None
    ]
    high_confidence = []
    high_confidence_rows = 0
    all_rows = 0
    for game in predictions:
        summary = game["estimates"]["confidence_thresholds"]["0.75"]
        if summary["predictions"]:
            high_confidence.append(summary)
            high_confidence_rows += int(summary["predictions"])
        all_rows += int(game["estimates"]["predictions"])
    return {
        "games": len(games),
        "route_counter_games": sum(game["route_counter"] for game in games),
        "budget_confirmed_games": len(confirmed),
        "budget_confirmed_rate": len(confirmed) / max(1, len(games)),
        "unconfirmed_route_counter_games": [
            game["game"]
            for game in games
            if game["route_counter"] and not game["budget_confirmed"]
        ],
        "prediction_games": len(predictions),
        "prediction_checkpoints": sum(
            game["estimates"]["predictions"] for game in predictions
        ),
        "mean_game_mae": statistics.mean(errors) if errors else None,
        "max_game_mae": max(errors) if errors else None,
        "within_1": (
            statistics.mean(
                game["estimates"]["within_1"] for game in predictions
            )
            if predictions
            else None
        ),
        "within_2": (
            statistics.mean(
                game["estimates"]["within_2"] for game in predictions
            )
            if predictions
            else None
        ),
        "confidence_0_75": {
            "prediction_games": len(high_confidence),
            "prediction_checkpoints": high_confidence_rows,
            "row_coverage": high_confidence_rows / max(1, all_rows),
            "mean_game_mae": (
                statistics.mean(row["mae"] for row in high_confidence)
                if high_confidence
                else None
            ),
            "max_game_mae": (
                max(row["max_absolute_error"] for row in high_confidence)
                if high_confidence
                else None
            ),
            "within_1": (
                statistics.mean(row["within_1"] for row in high_confidence)
                if high_confidence
                else None
            ),
            "within_2": (
                statistics.mean(row["within_2"] for row in high_confidence)
                if high_confidence
                else None
            ),
        },
    }


def build_report(seeds: tuple[int, ...]) -> dict[str, Any]:
    games, make, solution = _load_arcgames()
    by_seed: dict[str, Any] = {}
    all_game_rows: list[dict[str, Any]] = []
    for seed in seeds:
        rows = [
            audit_game(
                game_id=str(row["id"]),
                seed=seed,
                make=make,
                solution=solution,
            )
            for row in games
        ]
        all_game_rows.extend(rows)
        by_seed[str(seed)] = {
            "summary": _aggregate(rows),
            "games": rows,
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "game_set": "parametric-25",
            "seeds": list(seeds),
            "license": "CC BY-NC 4.0 with evaluation-only restriction",
            "training_used": False,
            "sensor_inputs": [
                "public frame pixels",
                "action count within the current level attempt",
            ],
            "sensor_excludes": [
                "game ids",
                "mechanic source",
                "reference solutions",
                "scorer baselines",
            ],
        },
        "summary": _aggregate(all_game_rows),
        "by_seed": by_seed,
        "claim_boundary": (
            "Parametric-25 is evaluation-only and has not been used for "
            "training. Confirmation uses repeated-action depletion probes in "
            "the exact local engine. The audit establishes visual countdown "
            "semantics and prefix estimation accuracy in these games, not "
            "public-game transfer, hidden-score gain, or dev readiness."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    high_confidence = summary["confidence_0_75"]
    lines = [
        "# ARC3 budget sensor audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Scope",
        "",
        "- parametric-25, evaluation only; no training",
        f"- seeds: `{report['source']['seeds']}`",
        "- input: frame pixels and within-level action count",
        "- excluded from detector: game id, mechanic source, solutions, baselines",
        "",
        "## Aggregate",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Games | {summary['games']} |",
        f"| Route counter detected | {summary['route_counter_games']} |",
        f"| Budget confirmed by depletion | {summary['budget_confirmed_games']} |",
        f"| Mean game MAE | {summary['mean_game_mae'] or 0.0:.3f} |",
        f"| Max game MAE | {summary['max_game_mae'] or 0.0:.3f} |",
        f"| Predictions within 1 action | {summary['within_1'] or 0.0:.3f} |",
        f"| Predictions within 2 actions | {summary['within_2'] or 0.0:.3f} |",
        f"| High-confidence checkpoints | {high_confidence['prediction_checkpoints']} |",
        f"| High-confidence mean game MAE | "
        f"{high_confidence['mean_game_mae'] or 0.0:.3f} |",
        f"| High-confidence within 1 | "
        f"{high_confidence['within_1'] or 0.0:.3f} |",
        "",
        "## Per seed",
        "",
        "| Seed | Counters | Confirmed | Prediction games | Checkpoints | Mean game MAE | Within 1 |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for seed, payload in report["by_seed"].items():
        row = payload["summary"]
        lines.append(
            f"| {seed} | {row['route_counter_games']} | "
            f"{row['budget_confirmed_games']} | {row['prediction_games']} | "
            f"{row['prediction_checkpoints']} | "
            f"{row['mean_game_mae'] or 0.0:.3f} | "
            f"{row['within_1'] or 0.0:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Confirmed games",
            "",
            "| Seed | Game | Route level | Mean MAE | Max error | Within 1 | Within 2 |",
            "|---:|---|---:|---:|---:|---:|---:|",
        ]
    )
    for seed, payload in report["by_seed"].items():
        for game in payload["games"]:
            if not game["budget_confirmed"]:
                continue
            estimates = game["estimates"]
            lines.append(
                f"| {seed} | `{game['game']}` | {game['route_level']} | "
                f"{estimates['mae']:.3f} | "
                f"{estimates['max_absolute_error']} | "
                f"{estimates['within_1']:.3f} | "
                f"{estimates['within_2']:.3f} |"
            )
    lines.extend(["", "## Claim boundary", "", report["claim_boundary"], ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=list(DEFAULT_SEEDS))
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(tuple(args.seeds))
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
