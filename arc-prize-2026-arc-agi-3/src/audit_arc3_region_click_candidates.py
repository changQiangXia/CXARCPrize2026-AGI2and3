"""Audit deterministic region-level click candidate recall and latency."""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_click_effect import (
    ClickEffectModel,
    click_feature_row,
)
from src.build_arc3_public_click_counterfactual import _components


DEFAULT_DATA = ROOT / "datasets" / "arc3_public_click_counterfactual_v1" / "games"
DEFAULT_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_REGION_CLICK_CANDIDATE_AUDIT.json"
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$",
    re.IGNORECASE,
)


def _mouse_coordinate(value: Any) -> tuple[int, int] | None:
    match = MOUSE_RE.fullmatch(str(value or "").strip())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _board(text: str) -> np.ndarray:
    return np.asarray(
        [
            [int(char, 16) for char in row]
            for row in text.splitlines()
        ],
        dtype=np.int16,
    )


def _load_states(
    dataset: Path,
) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, int, int, str], list[dict[str, Any]]] = (
        defaultdict(list)
    )
    for path in sorted(dataset.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            key = (
                str(record["game"]),
                int(record["level"]),
                int(record["checkpoint_offset"]),
                str(record["state_hash_full"]),
            )
            grouped[key].append(record)
    states = []
    for records in grouped.values():
        target = _mouse_coordinate(records[0].get("actual_next_action"))
        if target is None:
            continue
        states.append(
            {
                "game": str(records[0]["game"]),
                "board": _board(str(records[0]["board_ascii"])),
                "recent_actions": [
                    str(value)
                    for value in (records[0].get("recent_actions") or [])
                ],
                "target": target,
            }
        )
    return states


def _deduplicate(
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    result = []
    seen = set()
    for candidate in candidates:
        key = (int(candidate["row"]), int(candidate["col"]))
        if key in seen:
            continue
        seen.add(key)
        result.append(candidate)
    return result


def _candidate_families(
    board: np.ndarray,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    components = _components(board)
    non_border = []
    border = []
    for component in components:
        row, col = component["center"]
        candidate = {
            "row": int(row),
            "col": int(col),
            "kind": (
                "border_component"
                if component["border_touch"]
                else "component_center"
            ),
        }
        (border if component["border_touch"] else non_border).append(candidate)

    interior_grid = [
        {"row": row, "col": col, "kind": "interior_grid"}
        for row in range(2, 63, 4)
        for col in range(2, 63, 4)
    ]
    border_anchors = []
    for row in (1, 62):
        for col in range(2, 63, 4):
            border_anchors.append(
                {"row": row, "col": col, "kind": "border_anchor"}
            )
    for col in (1, 62):
        for row in range(2, 63, 4):
            border_anchors.append(
                {"row": row, "col": col, "kind": "border_anchor"}
            )
    return (
        {
            "centers_nonborder": _deduplicate(non_border),
            "centers_all": _deduplicate(non_border + border),
            "expanded": _deduplicate(
                non_border + border + interior_grid + border_anchors
            ),
        },
        {
            "components": len(components),
            "nonborder_centers": len(_deduplicate(non_border)),
            "border_centers": len(_deduplicate(border)),
            "interior_grid": len(interior_grid),
            "border_anchors": len(border_anchors),
        },
    )


def _score_candidates(
    model: ClickEffectModel,
    state: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    board = state["board"]
    components = _components(board)
    rows = [
        click_feature_row(
            board,
            int(candidate["row"]),
            int(candidate["col"]),
            components=components,
            recent_actions=state["recent_actions"],
        )
        for candidate in candidates
    ]
    probabilities = model.predict(np.asarray(rows, dtype=float))
    return sorted(
        [
            {
                **candidate,
                "effective_probability": float(probability),
            }
            for candidate, probability in zip(candidates, probabilities)
        ],
        key=lambda item: (
            -item["effective_probability"],
            int(item["row"]),
            int(item["col"]),
        ),
    )


def _distance(
    candidate: dict[str, Any],
    target: tuple[int, int],
) -> int:
    return abs(int(candidate["row"]) - target[0]) + abs(
        int(candidate["col"]) - target[1]
    )


def _recall(
    distances: list[int],
    k: int,
    tolerance: int,
) -> float:
    return float(
        np.mean(
            [
                min(values[:k]) <= tolerance
                for values in distances
            ]
        )
    )


def audit(
    dataset: Path,
    model_path: Path,
) -> dict[str, Any]:
    states = _load_states(dataset)
    model = ClickEffectModel.load(model_path)
    distances: dict[str, list[list[int]]] = {
        "centers_nonborder_ranked": [],
        "centers_all_ranked": [],
        "expanded_ranked": [],
        "expanded_family_top5": [],
    }
    candidate_counts = Counter()
    family_counts = Counter()
    per_game_delta = defaultdict(list)
    started = time.monotonic()
    for state in states:
        families, counts = _candidate_families(state["board"])
        candidate_counts.update(
            {
                "centers_nonborder": len(families["centers_nonborder"]),
                "centers_all": len(families["centers_all"]),
                "expanded": len(families["expanded"]),
            }
        )
        family_counts.update(counts)
        target = state["target"]
        for name in ("centers_nonborder", "centers_all", "expanded"):
            ranked = _score_candidates(
                model,
                state,
                families[name],
            )
            group_name = f"{name}_ranked"
            values = [_distance(candidate, target) for candidate in ranked]
            distances[group_name].append(values)

        scored = _score_candidates(model, state, families["expanded"])
        component = [
            candidate
            for candidate in scored
            if candidate["kind"] in {"component_center", "border_component"}
        ][:2]
        interior = [
            candidate
            for candidate in scored
            if candidate["kind"] == "interior_grid"
        ][:2]
        border = [
            candidate
            for candidate in scored
            if candidate["kind"] == "border_anchor"
        ][:1]
        family_top5 = component + interior + border
        values = [_distance(candidate, target) for candidate in family_top5]
        distances["expanded_family_top5"].append(values)
        center_hit = min(
            [
                _distance(candidate, target)
                for candidate in _score_candidates(
                    model,
                    state,
                    families["centers_all"],
                )[:5]
            ],
            default=999,
        ) <= 2
        expanded_hit = min(values, default=999) <= 2
        per_game_delta[state["game"]].append(
            int(expanded_hit) - int(center_hit)
        )

    metrics = {}
    for name, values_by_state in distances.items():
        metrics[name] = {
            "top1_exact": _recall(values_by_state, 1, 0),
            "top1_within1": _recall(values_by_state, 1, 1),
            "top1_within2": _recall(values_by_state, 1, 2),
            "top3_within2": _recall(values_by_state, 3, 2),
            "top5_exact": _recall(values_by_state, 5, 0),
            "top5_within1": _recall(values_by_state, 5, 1),
            "top5_within2": _recall(values_by_state, 5, 2),
            "top10_within2": _recall(values_by_state, 10, 2),
        }
    game_delta = {
        game: float(statistics.mean(values))
        for game, values in sorted(per_game_delta.items())
    }
    wins = sum(value > 0 for value in game_delta.values())
    losses = sum(value < 0 for value in game_delta.values())
    baseline = metrics["centers_all_ranked"]["top5_within2"]
    treatment = metrics["expanded_family_top5"]["top5_within2"]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "model": str(model_path),
        "states": len(states),
        "games": len({state["game"] for state in states}),
        "metrics": metrics,
        "mean_candidate_counts": {
            key: value / max(1, len(states))
            for key, value in candidate_counts.items()
        },
        "mean_component_counts": {
            key: value / max(1, len(states))
            for key, value in family_counts.items()
        },
        "family_top5_vs_center_top5": {
            "baseline_top5_within2": baseline,
            "treatment_top5_within2": treatment,
            "delta": treatment - baseline,
            "game_delta": game_delta,
            "game_win_tie_loss": {
                "win": wins,
                "tie": len(game_delta) - wins - losses,
                "loss": losses,
            },
        },
        "elapsed_seconds": time.monotonic() - started,
        "seconds_per_state": (
            time.monotonic() - started
        )
        / max(1, len(states)),
        "claim_boundary": (
            "Route-click candidate recall on official-public states only. "
            "Distance is a tolerance proxy, not measured complete-game RHAE."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(
        args.dataset.resolve(),
        args.model.resolve(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
