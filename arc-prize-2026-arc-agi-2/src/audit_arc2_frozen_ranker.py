"""Measure whether K2 pixel predictions rank known Qwen selection misses."""

from __future__ import annotations

import bz2
import json
import pickle
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POOL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)
DEFAULT_K2 = (
    ROOT / "research" / "ARC2_FROZEN_LEARNER_SELECTION_SUBMISSION_20261101.json"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_FROZEN_RANKER_AUDIT_20261101.json"

SELECTION_KEYS = (
    "142ca369_0",
    "20270e3b_0",
    "3dc255db_0",
    "4c7dc4dd_0",
    "4c7dc4dd_1",
    "58490d8a_0",
    "78332cb0_0",
    "800d221b_0",
    "8f215267_0",
    "a395ee82_0",
    "b5ca7ac4_0",
    "b6f77b65_0",
    "b9e38dc0_0",
    "c7f57c3e_0",
    "d59b0160_0",
    "dfadab01_0",
)


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _grid_key(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(
        tuple(int(value) for value in row)
        for row in np.asarray(grid, dtype=int)
    )


def normalized_distance(
    grid: np.ndarray,
    predictions: list[np.ndarray],
) -> float:
    source = np.asarray(grid, dtype=int)
    distances = []
    for prediction in predictions:
        target = np.asarray(prediction, dtype=int)
        if source.shape == target.shape:
            distances.append(float(np.count_nonzero(source != target)) / source.size)
    return min(distances) if distances else 2.0


def audit(pool: Path, k2_path: Path) -> dict[str, Any]:
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    k2 = _load(k2_path)
    rows = []
    for output_key in SELECTION_KEYS:
        task_id, index_text = output_key.rsplit("_", 1)
        index = int(index_text)
        truth = np.asarray(solutions[task_id][index], dtype=int)
        predictions = list(k2[task_id][index].values())
        grids: dict[tuple, np.ndarray] = {}
        counts: Counter[tuple] = Counter()
        best_beam: dict[tuple, float] = {}
        for path in sorted(pool.iterdir()):
            if not path.is_file() or path.name.split(".")[0] != output_key:
                continue
            try:
                with bz2.BZ2File(path, "rb") as handle:
                    records = pickle.load(handle)
            except (OSError, EOFError, pickle.UnpicklingError):
                continue
            for record in records:
                grid = np.asarray(record["solution"], dtype=int)
                key = _grid_key(grid)
                grids.setdefault(key, grid)
                counts[key] += 1
                best_beam[key] = min(
                    best_beam.get(key, float("inf")),
                    float(record.get("beam_score", float("inf"))),
                )
        ranked = sorted(
            grids.values(),
            key=lambda grid: (
                normalized_distance(grid, predictions),
                -counts[_grid_key(grid)],
                best_beam[_grid_key(grid)],
                _grid_key(grid),
            ),
        )
        truth_rank = next(
            (
                rank
                for rank, grid in enumerate(ranked, 1)
                if np.array_equal(grid, truth)
            ),
            None,
        )
        top = ranked[0] if ranked else None
        rows.append(
            {
                "output_key": output_key,
                "candidates": len(ranked),
                "truth_shape_matches_k2": any(
                    truth.shape == np.asarray(grid, dtype=int).shape
                    for grid in predictions
                ),
                "truth_distance": normalized_distance(truth, predictions),
                "truth_rank": truth_rank,
                "k2_top1_exact": bool(
                    top is not None and np.array_equal(top, truth)
                ),
                "k2_top1_distance": (
                    normalized_distance(top, predictions)
                    if top is not None
                    else None
                ),
            }
        )
    ranks = [row["truth_rank"] or 10**9 for row in rows]
    return {
        "schema_version": 1,
        "method": "minimum normalized pixel distance to K2 top-two",
        "outputs": len(rows),
        "truth_shape_match": sum(
            row["truth_shape_matches_k2"] for row in rows
        ),
        "truth_rank_median": float(np.median(ranks)),
        "truth_top1": sum(rank == 1 for rank in ranks),
        "truth_top3": sum(rank <= 3 for rank in ranks),
        "k2_top1_exact": sum(row["k2_top1_exact"] for row in rows),
        "rows": rows,
        "decision": (
            "reject_k2_soft_ranker"
            if sum(rank == 1 for rank in ranks) < len(rows) // 2
            else "advance_k2_soft_ranker"
        ),
        "claim_boundary": (
            "Known public Qwen selection-miss panel. Truth is used only to "
            "measure post-prediction rank, never to select the K2 prediction."
        ),
    }


def main() -> None:
    report = audit(DEFAULT_POOL, DEFAULT_K2)
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
