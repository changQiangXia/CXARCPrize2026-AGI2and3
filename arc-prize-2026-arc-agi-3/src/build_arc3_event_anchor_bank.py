"""Build a game-clustered decision-anchor bank from Tufa ARC3 histories.

The bank stores state references, not duplicated board frames. Each anchor is
an action-history index that can later be replayed against the exact public
environment. Repeated anchors inside one game/pass remain correlated; the
manifest therefore reports both raw anchors and independent game clusters.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_PREFERENCE_MANIFEST = (
    ROOT / "datasets" / "arc3_goal_preference_v1" / "manifest.json"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json"


class AnchorBankError(ValueError):
    """The input corpus or its split metadata is inconsistent."""


@dataclass
class Candidate:
    index: int
    category: str
    reasons: set[str] = field(default_factory=set)
    priority: int = 100


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _short_game_id(value: Any) -> str:
    return str(value).split("-", 1)[0]


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _split_map(path: Path) -> dict[str, str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    games = payload.get("games")
    if not isinstance(games, dict):
        raise AnchorBankError("preference manifest has no games mapping")
    result: dict[str, str] = {}
    for split in ("train", "validation"):
        for game in games.get(split, []):
            short = _short_game_id(game)
            previous = result.get(short)
            if previous is not None and previous != split:
                raise AnchorBankError(
                    f"game {short!r} appears in both {previous!r} and {split!r}"
                )
            result[short] = split
    if not result:
        raise AnchorBankError("preference manifest has an empty game split")
    return result


def _load_action_events(path: Path) -> list[dict[str, Any]]:
    return [
        row
        for row in (
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if row.get("type") == "action"
    ]


def _event_map_for_run(
    run: dict[str, Any],
    *,
    events_dir: Path,
    is_pass_zero: bool,
) -> tuple[dict[int, dict[str, Any]], dict[str, Any]]:
    if not is_pass_zero:
        return {}, {"available": False, "reason": "not_pass_zero"}
    path = events_dir / f"{run['game_id']}_p0_events.jsonl"
    if not path.is_file():
        return {}, {"available": False, "reason": "missing_event_file"}
    events = _load_action_events(path)
    history_size = len(run.get("history") or [])
    aligned_size = min(history_size, len(events))
    return (
        {index: events[index] for index in range(aligned_size)},
        {
            "available": True,
            "path": str(path),
            "sha256": _sha256(path),
            "history_events": history_size,
            "logged_action_events": len(events),
            "aligned_events": aligned_size,
            "complete_alignment": history_size == len(events),
        },
    )


def _add(
    candidates: dict[int, Candidate],
    index: int,
    category: str,
    reason: str,
    *,
    priority: int,
    size: int,
) -> None:
    if size <= 0:
        return
    bounded = min(size - 1, max(0, int(index)))
    candidate = candidates.setdefault(
        bounded,
        Candidate(index=bounded, category=category, priority=priority),
    )
    candidate.reasons.add(reason)
    if priority < candidate.priority:
        candidate.priority = priority
        candidate.category = category


def _top_indexes(
    values: Iterable[tuple[int, float]],
    limit: int,
) -> list[int]:
    return [
        index
        for index, _value in sorted(
            values,
            key=lambda item: (-item[1], item[0]),
        )[:limit]
    ]


def select_anchor_indexes(
    run: dict[str, Any],
    events: dict[int, dict[str, Any]],
    *,
    max_anchors: int = 12,
    quantiles: tuple[float, ...] = (0.2, 0.4, 0.6, 0.8),
) -> tuple[list[int], dict[int, set[str]]]:
    """Choose deterministic, event-stratified action-history anchors."""

    if max_anchors < 4:
        raise AnchorBankError("max_anchors must be at least four")
    history = run.get("history") or []
    size = len(history)
    if size == 0:
        return [], {}

    candidates: dict[int, Candidate] = {}
    _add(candidates, 0, "edge", "start", priority=0, size=size)
    _add(
        candidates,
        size - 1,
        "edge",
        "pre_terminal",
        priority=0,
        size=size,
    )
    for quantile in quantiles:
        index = round((size - 1) * float(quantile))
        _add(
            candidates,
            index,
            "quantile",
            f"quantile_{round(float(quantile) * 100):02d}",
            priority=5,
            size=size,
        )

    running = 0
    for level, raw_count in enumerate(
        run.get("actions_per_level") or [],
        start=1,
    ):
        count = max(0, int(raw_count or 0))
        if count == 0:
            continue
        running += count
        boundary = running
        if not 0 < boundary <= size:
            continue
        _add(
            candidates,
            boundary - 1,
            "level",
            f"level_{level}_end",
            priority=10,
            size=size,
        )
        if boundary < size:
            _add(
                candidates,
                boundary,
                "level",
                f"level_{level + 1}_start",
                priority=10,
                size=size,
            )

    no_change = [
        index
        for index, event in events.items()
        if event.get("board_changed") is False
    ]
    for rank, index in enumerate(no_change[:6], start=1):
        _add(
            candidates,
            index,
            "no_change",
            f"no_change_{rank}",
            priority=20,
            size=size,
        )

    plan = sorted(
        (
            (index, int(event.get("batch_size") or 1))
            for index, event in events.items()
            if int(event.get("batch_size") or 1) > 1
        ),
        key=lambda item: (-item[1], item[0]),
    )
    for rank, (index, batch_size) in enumerate(plan[:6], start=1):
        _add(
            candidates,
            index,
            "plan",
            f"multi_action_plan_{rank}_size_{batch_size}",
            priority=20,
            size=size,
        )

    for rank, index in enumerate(
        (
            index
            for index, event in events.items()
            if bool(event.get("level_completed"))
        ),
        start=1,
    ):
        _add(
            candidates,
            index,
            "level_complete",
            f"level_complete_{rank}",
            priority=15,
            size=size,
        )

    for rank, index in enumerate(
        _top_indexes(
            (
                (index, float(item.get("generated_tokens") or 0.0))
                for index, item in enumerate(history)
            ),
            3,
        ),
        start=1,
    ):
        _add(
            candidates,
            index,
            "tokens",
            f"high_generated_tokens_{rank}",
            priority=30,
            size=size,
        )
    for rank, index in enumerate(
        _top_indexes(
            (
                (index, float(item.get("wallclock_seconds") or 0.0))
                for index, item in enumerate(history)
            ),
            3,
        ),
        start=1,
    ):
        _add(
            candidates,
            index,
            "latency",
            f"high_wallclock_{rank}",
            priority=30,
            size=size,
        )
    for rank, index in enumerate(
        _top_indexes(
            (
                (index, float(item.get("uncached_input_tokens") or 0.0))
                for index, item in enumerate(history)
            ),
            2,
        ),
        start=1,
    ):
        _add(
            candidates,
            index,
            "input_tokens",
            f"high_uncached_input_{rank}",
            priority=35,
            size=size,
        )

    previous_action = None
    for index, item in enumerate(history):
        action = str((item.get("action") or {}).get("id") or "UNKNOWN")
        if action != previous_action:
            _add(
                candidates,
                index,
                "action_switch",
                f"action_switch_{action}",
                priority=40,
                size=size,
            )
            previous_action = action

    ordered = sorted(
        candidates.values(),
        key=lambda item: (item.priority, item.index, item.category),
    )
    by_category: dict[str, list[Candidate]] = defaultdict(list)
    for candidate in ordered:
        by_category[candidate.category].append(candidate)
    category_order = [
        "edge",
        "quantile",
        "level_complete",
        "level",
        "no_change",
        "plan",
        "tokens",
        "latency",
        "input_tokens",
        "action_switch",
    ]
    selected: list[int] = []
    selected_set: set[int] = set()
    cursor = Counter()
    for category in ("edge", "quantile"):
        for candidate in by_category.get(category, []):
            if candidate.index in selected_set:
                continue
            selected.append(candidate.index)
            selected_set.add(candidate.index)
            if len(selected) >= max_anchors:
                break
        if len(selected) >= max_anchors:
            break
    while len(selected) < max_anchors:
        added = False
        for category in category_order:
            if category in {"edge", "quantile"}:
                continue
            pool = by_category.get(category, [])
            offset = cursor[category]
            if offset >= len(pool):
                continue
            candidate = pool[offset]
            cursor[category] += 1
            if candidate.index in selected_set:
                continue
            selected.append(candidate.index)
            selected_set.add(candidate.index)
            added = True
            if len(selected) >= max_anchors:
                break
        if not added:
            break

    if len(selected) < min(max_anchors, size):
        for index in range(size):
            if index in selected_set:
                continue
            selected.append(index)
            selected_set.add(index)
            if len(selected) >= min(max_anchors, size):
                break

    reasons: dict[int, set[str]] = defaultdict(set)
    for candidate in candidates.values():
        if candidate.index in selected_set:
            reasons[candidate.index].update(candidate.reasons)
    return sorted(selected), reasons


def _level_before_action(
    action_index: int,
    actions_per_level: list[int],
) -> int:
    running = 0
    for level, raw_count in enumerate(actions_per_level, start=1):
        count = max(0, int(raw_count or 0))
        if count == 0:
            continue
        running += count
        if int(action_index) < running:
            return level
    return len(actions_per_level) + 1


def build_anchor_bank(
    *,
    benchmark_path: Path = DEFAULT_BENCHMARK,
    events_dir: Path = DEFAULT_EVENTS,
    preference_manifest: Path = DEFAULT_PREFERENCE_MANIFEST,
    output: Path = DEFAULT_OUTPUT,
    max_anchors: int = 12,
) -> dict[str, Any]:
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    games = benchmark.get("game_runs")
    if not isinstance(games, list) or not games:
        raise AnchorBankError("benchmark has no game_runs")
    split_by_game = _split_map(preference_manifest)

    pass_ordinals: Counter[str] = Counter()
    anchors: list[dict[str, Any]] = []
    run_summaries: list[dict[str, Any]] = []
    event_alignment: list[dict[str, Any]] = []
    for run in sorted(
        games,
        key=lambda item: (
            str(item.get("game_id") or ""),
            str(item.get("started_at") or ""),
        ),
    ):
        full_game_id = str(run.get("game_id") or "")
        short_game_id = _short_game_id(full_game_id)
        if not full_game_id or short_game_id not in split_by_game:
            continue
        pass_index = pass_ordinals[full_game_id]
        pass_ordinals[full_game_id] += 1
        history = run.get("history") or []
        actions_per_level = [
            max(0, int(value or 0))
            for value in (run.get("actions_per_level") or [])
        ]
        events, alignment = _event_map_for_run(
            run,
            events_dir=events_dir,
            is_pass_zero=pass_index == 0,
        )
        alignment.update(
            {
                "run_id": f"{full_game_id}:p{pass_index:02d}",
                "pass_index": pass_index,
            }
        )
        event_alignment.append(alignment)
        indexes, reasons = select_anchor_indexes(
            run,
            events,
            max_anchors=max_anchors,
        )
        split = split_by_game[short_game_id]
        for action_index in indexes:
            item = history[action_index] if action_index < len(history) else {}
            event = events.get(action_index, {})
            anchor_id = (
                f"{full_game_id}:p{pass_index:02d}:s{action_index:04d}"
            )
            anchors.append(
                {
                    "id": anchor_id,
                    "game_id": short_game_id,
                    "full_game_id": full_game_id,
                    "pass_index": pass_index,
                    "split": split,
                    "action_index": action_index,
                    "action_fraction": (
                        round(action_index / max(1, len(history) - 1), 6)
                        if history
                        else 0.0
                    ),
                    "level": _level_before_action(
                        action_index,
                        actions_per_level,
                    ),
                    "action_name": str(
                        (item.get("action") or {}).get("id") or "UNKNOWN"
                    ),
                    "action_display": event.get("action_display"),
                    "batch_size": int(event.get("batch_size") or 1),
                    "board_changed": event.get("board_changed"),
                    "level_completed": event.get("level_completed"),
                    "generated_tokens": int(item.get("generated_tokens") or 0),
                    "uncached_input_tokens": int(
                        item.get("uncached_input_tokens") or 0
                    ),
                    "wallclock_seconds": round(
                        float(item.get("wallclock_seconds") or 0.0),
                        6,
                    ),
                    "reasons": sorted(reasons.get(action_index, set())),
                }
            )
        run_summaries.append(
            {
                "run_id": f"{full_game_id}:p{pass_index:02d}",
                "game_id": short_game_id,
                "pass_index": pass_index,
                "split": split,
                "history_events": len(history),
                "actions": sum(actions_per_level),
                "levels_completed": int(run.get("levels_completed") or 0),
                "number_of_levels": int(run.get("number_of_levels") or 0),
                "score": round(float(run.get("final_score") or 0.0), 6),
                "anchors": len(indexes),
                "event_log_aligned": bool(events),
            }
        )

    if not anchors:
        raise AnchorBankError("no anchors were produced")
    anchor_ids = [item["id"] for item in anchors]
    if len(anchor_ids) != len(set(anchor_ids)):
        raise AnchorBankError("duplicate anchor ids")

    reason_counts = Counter(
        reason
        for item in anchors
        for reason in item["reasons"]
    )
    split_anchors = Counter(item["split"] for item in anchors)
    split_games = {
        split: sorted(
            {
                item["game_id"]
                for item in anchors
                if item["split"] == split
            }
        )
        for split in ("train", "validation")
    }
    action_counts = Counter(item["action_name"] for item in anchors)
    pass_count_by_game = Counter(
        item["game_id"] for item in run_summaries
    )
    run_scores_by_game: dict[str, list[float]] = defaultdict(list)
    run_levels_by_game: dict[str, list[float]] = defaultdict(list)
    for item in run_summaries:
        run_scores_by_game[item["game_id"]].append(float(item["score"]))
        run_levels_by_game[item["game_id"]].append(
            float(item["levels_completed"])
        )
    score_sds = [
        statistics.pstdev(values)
        for values in run_scores_by_game.values()
        if len(values) > 1
    ]
    level_sds = [
        statistics.pstdev(values)
        for values in run_levels_by_game.values()
        if len(values) > 1
    ]
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "arc3_tufa_event_anchor_bank_v1",
        "source": {
            "benchmark": str(benchmark_path),
            "benchmark_sha256": _sha256(benchmark_path),
            "events_dir": str(events_dir),
            "split_source": str(preference_manifest),
            "model": benchmark.get("solver_label"),
            "passes": int(benchmark.get("n_passes") or 0),
        },
        "selection": {
            "max_anchors_per_run": max_anchors,
            "quantiles": [0.2, 0.4, 0.6, 0.8],
            "events": [
                "start",
                "pre_terminal",
                "level boundary",
                "level completion",
                "no-change action",
                "multi-action plan",
                "high generated tokens",
                "high wall clock",
                "high uncached input",
                "action switch",
            ],
            "state_storage": (
                "action-history references; replay the exact environment to "
                "restore boards"
            ),
        },
        "counts": {
            "game_clusters": len(split_games["train"])
            + len(split_games["validation"]),
            "runs": len(run_summaries),
            "raw_anchors": len(anchors),
            "train_games": len(split_games["train"]),
            "validation_games": len(split_games["validation"]),
            "train_anchors": split_anchors["train"],
            "validation_anchors": split_anchors["validation"],
            "event_logged_pass_zero_runs": sum(
                item["event_log_aligned"] for item in run_summaries
            ),
            "passes_per_game_min": min(pass_count_by_game.values(), default=0),
            "passes_per_game_max": max(pass_count_by_game.values(), default=0),
        },
        "coverage": {
            "split_games": split_games,
            "passes_per_game": dict(sorted(pass_count_by_game.items())),
            "action_names": dict(sorted(action_counts.items())),
            "reasons": dict(sorted(reason_counts.items())),
        },
        "variance_calibration": {
            "mean_within_game_score_sd": (
                round(statistics.mean(score_sds), 6) if score_sds else None
            ),
            "median_within_game_score_sd": (
                round(statistics.median(score_sds), 6) if score_sds else None
            ),
            "mean_within_game_levels_sd": (
                round(statistics.mean(level_sds), 6) if level_sds else None
            ),
            "median_within_game_levels_sd": (
                round(statistics.median(level_sds), 6) if level_sds else None
            ),
            "run_score_mean": round(
                statistics.mean(
                    float(item["score"]) for item in run_summaries
                ),
                6,
            ),
            "run_levels_mean": round(
                statistics.mean(
                    float(item["levels_completed"])
                    for item in run_summaries
                ),
                6,
            ),
            "note": (
                "Run-level dispersion is from one public model family and is "
                "used to calibrate local repeats, not to estimate hidden "
                "leaderboard variance."
            ),
        },
        "event_alignment": sorted(
            event_alignment,
            key=lambda item: item["run_id"],
        ),
        "runs": sorted(
            run_summaries,
            key=lambda item: item["run_id"],
        ),
        "anchors": sorted(
            anchors,
            key=lambda item: item["id"],
        ),
        "claim_boundary": (
            "Public Tufa Qwen3.6 reference histories. The 500 runs are not 500 "
            "independent games: bootstrap and split selection must cluster by "
            "the 25 game ids. This is a local decision-resolution bank, not a "
            "hidden-score estimator."
        ),
    }
    _write_json(output, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--preference-manifest",
        type=Path,
        default=DEFAULT_PREFERENCE_MANIFEST,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-anchors", type=int, default=12)
    args = parser.parse_args()
    payload = build_anchor_bank(
        benchmark_path=args.benchmark,
        events_dir=args.events_dir,
        preference_manifest=args.preference_manifest,
        output=args.output,
        max_anchors=args.max_anchors,
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "counts": payload["counts"],
                "reasons": payload["coverage"]["reasons"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
