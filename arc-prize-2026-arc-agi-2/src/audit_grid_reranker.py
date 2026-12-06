"""Task-disjoint audit of answer-free grid features for NVARC reranking."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from audit_nvarc_candidates import (
    confidence_gated_rank_vote,
    D,
    load_candidates,
    output_weights,
    paired_bootstrap,
    pool_candidates,
    ranked_groups,
    score_outputs,
    task_fold,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED0 = (
    ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s0"
    / "cands_seed0.tar"
)
DEFAULT_SEED1 = (
    ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s1"
    / "cands_seed1.tar"
)


def _shape_reply(grid: np.ndarray) -> str:
    return f"{grid.shape[0]}x{grid.shape[1]}"


def _palette(grid: np.ndarray) -> set[int]:
    return {int(value) for value in np.unique(grid)}


def _symmetry_ratio(grid: np.ndarray, axis: int) -> float:
    mirrored = np.flip(grid, axis=axis)
    return float(np.mean(grid == mirrored))


def _adjacent_disagreement(grid: np.ndarray) -> float:
    total = 0
    changed = 0
    if grid.shape[0] > 1:
        total += grid[:-1, :].size
        changed += int(np.sum(grid[:-1, :] != grid[1:, :]))
    if grid.shape[1] > 1:
        total += grid[:, :-1].size
        changed += int(np.sum(grid[:, :-1] != grid[:, 1:]))
    return changed / max(total, 1)


def _grid_features(
    grid: np.ndarray,
    task: dict,
    test_index: int,
) -> dict[str, float]:
    train = task["train"]
    test_input = np.asarray(task["test"][test_index]["input"])
    train_inputs = [np.asarray(pair["input"]) for pair in train]
    train_outputs = [np.asarray(pair["output"]) for pair in train]
    train_out_shapes = [_shape_reply(value) for value in train_outputs]
    input_palette = _palette(test_input)
    output_palette = set().union(*(_palette(value) for value in train_outputs))
    palette = _palette(grid)
    flat_counts = Counter(grid.ravel().tolist())
    total = max(1, int(grid.size))
    probabilities = np.asarray(
        [count / total for count in flat_counts.values()],
        dtype=float,
    )
    entropy = float(-np.sum(probabilities * np.log2(probabilities)))
    same_shape = grid.shape == test_input.shape
    if same_shape:
        changed_ratio = float(np.mean(grid != test_input))
    else:
        changed_ratio = 1.0
    union_palette = input_palette | palette
    output_union = output_palette | palette
    return {
        "height": float(grid.shape[0]),
        "width": float(grid.shape[1]),
        "area_ratio": float(grid.size / max(test_input.size, 1)),
        "height_delta": float(abs(grid.shape[0] - test_input.shape[0])),
        "width_delta": float(abs(grid.shape[1] - test_input.shape[1])),
        "same_test_shape": float(same_shape),
        "train_output_shape": float(_shape_reply(grid) in train_out_shapes),
        "exact_test_input": float(same_shape and np.array_equal(grid, test_input)),
        "exact_train_output": float(
            any(np.array_equal(grid, value) for value in train_outputs)
        ),
        "changed_from_input": changed_ratio,
        "palette_count": float(len(palette)),
        "palette_input_overlap": float(
            len(palette & input_palette) / max(len(union_palette), 1)
        ),
        "palette_output_overlap": float(
            len(palette & output_palette) / max(len(output_union), 1)
        ),
        "unseen_output_colors": float(len(palette - output_palette)),
        "background_ratio": float(max(flat_counts.values()) / total),
        "color_entropy": entropy,
        "row_symmetry": _symmetry_ratio(grid, 1),
        "column_symmetry": _symmetry_ratio(grid, 0),
        "unique_row_ratio": float(
            len({tuple(row) for row in grid}) / max(grid.shape[0], 1)
        ),
        "unique_column_ratio": float(
            len({tuple(column) for column in grid.T}) / max(grid.shape[1], 1)
        ),
        "adjacent_disagreement": _adjacent_disagreement(grid),
        "border_uniform": float(
            len(
                {
                    *grid[0, :].tolist(),
                    *grid[-1, :].tolist(),
                    *grid[:, 0].tolist(),
                    *grid[:, -1].tolist(),
                }
            )
            == 1
        ),
        "train_pairs": float(len(train)),
        "all_train_same_shape": float(
            all(i.shape == o.shape for i, o in zip(train_inputs, train_outputs))
        ),
        "output_shape_diversity": float(len(set(train_out_shapes))),
    }


def extract_candidates(
    runs: dict[str, dict[str, dict[str, dict]]],
    challenges: dict,
    truth: dict[str, np.ndarray],
    *,
    top_k: int = 8,
) -> tuple[list[dict], dict[str, list[dict]]]:
    pooled = pool_candidates(runs)
    rows_by_output: dict[str, list[dict]] = {}
    for output_key, samples in pooled.items():
        task_id, index_text = output_key.rsplit("_", 1)
        if task_id not in challenges:
            continue
        test_index = int(index_text)
        candidates: dict[tuple, dict] = {}
        for run_name, run_candidates in runs.items():
            ranked = ranked_groups(
                run_candidates.get(output_key, {}),
                lambda group: group.kgmon,
            )
            top_score = ranked[0].kgmon if ranked else 0.0
            for rank, group in enumerate(ranked[:top_k], start=1):
                key = D.hashable(group.grid)
                entry = candidates.setdefault(
                    key,
                    {
                        "grid": group.grid,
                        "output_key": output_key,
                        "task": task_id,
                        "fold": task_fold(task_id),
                        "ranks": {},
                        "score_deltas": {},
                        "support": 0,
                    },
                )
                entry["ranks"][run_name] = rank
                entry["score_deltas"][run_name] = group.kgmon - top_score
                entry["support"] += len(group.guesses)
        rows = []
        for entry in candidates.values():
            ranks = entry.pop("ranks")
            deltas = entry.pop("score_deltas")
            top_votes = sum(rank == 1 for rank in ranks.values())
            reciprocal = sum(1.0 / rank for rank in ranks.values())
            task = challenges[entry["task"]]
            grid = np.asarray(entry.pop("grid"))
            rows.append(
                {
                    **entry,
                    "grid": grid,
                    "label": int(
                        output_key in truth
                        and np.array_equal(grid, truth[output_key])
                    ),
                    "features": {
                        **_grid_features(grid, task, test_index),
                        "top_votes": float(top_votes),
                        "reciprocal_rank": reciprocal,
                        "best_rank": float(min(ranks.values())),
                        "run_coverage": float(len(ranks)),
                        "best_score_delta": float(max(deltas.values())),
                        "sample_support": float(
                            math.log1p(max(0, entry["support"]))
                        ),
                    },
                }
            )
        rows_by_output[output_key] = rows
    return [row for rows in rows_by_output.values() for row in rows], rows_by_output


def rank_vote_output(rows: list[dict]) -> list[np.ndarray]:
    features = [row["features"] for row in rows]
    ordered = sorted(
        range(len(rows)),
        key=lambda index: (
            -features[index]["top_votes"],
            -features[index]["reciprocal_rank"],
            features[index]["best_rank"],
            rows[index]["output_key"],
        ),
    )
    return [
        rows[index]["grid"] for index in ordered[:2]
    ]


def evaluate_model(
    rows_by_output: dict[str, list[dict]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    task_count: int,
    *,
    c_value: float,
    low_confidence_outputs: set[str],
    fallback: dict[str, list[np.ndarray]],
    baseline_fold_scores: dict[int, float],
) -> tuple[dict[str, list[np.ndarray]], list[dict]]:
    selected: dict[str, list[np.ndarray]] = {}
    fold_rows = []
    for fold in range(5):
        train = [
            row
            for rows in rows_by_output.values()
            for row in rows
            if row["fold"] != fold
        ]
        test = [
            row
            for rows in rows_by_output.values()
            for row in rows
            if row["fold"] == fold
        ]
        feature_names = sorted(train[0]["features"])
        x_train = np.asarray(
            [[row["features"][name] for name in feature_names] for row in train]
        )
        y_train = np.asarray([row["label"] for row in train])
        model = make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=c_value,
                class_weight="balanced",
                max_iter=3000,
                random_state=20261021,
            ),
        )
        model.fit(x_train, y_train)
        grouped: dict[str, list[tuple[float, dict]]] = defaultdict(list)
        x_test = np.asarray(
            [[row["features"][name] for name in feature_names] for row in test]
        )
        probabilities = model.predict_proba(x_test)[:, 1]
        for row, probability in zip(test, probabilities, strict=True):
            grouped[row["output_key"]].append((float(probability), row))
        fold_selected = {}
        for output_key, candidates in grouped.items():
            if output_key not in low_confidence_outputs:
                fold_selected[output_key] = fallback.get(output_key, [])
                continue
            candidates.sort(
                key=lambda item: (
                    -item[0],
                    item[1]["features"]["top_votes"],
                    item[1]["features"]["best_rank"],
                )
            )
            fold_selected[output_key] = [
                row["grid"] for _, row in candidates[:2]
            ]
        selected.update(fold_selected)
        score, _ = score_outputs(fold_selected, truth, weights, task_count)
        fold_rows.append(
            {
                "fold": fold,
                "score": score,
                "baseline": baseline_fold_scores[fold],
                "delta": score - baseline_fold_scores[fold],
            }
        )
    return selected, fold_rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed0", type=Path, default=DEFAULT_SEED0)
    parser.add_argument("--seed1", type=Path, default=DEFAULT_SEED1)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "GRID_RERANKER_AUDIT.json",
    )
    parser.add_argument(
        "--c-values",
        type=float,
        nargs="+",
        default=[0.01, 0.03, 0.1, 0.3, 1.0],
    )
    args = parser.parse_args()

    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, grids in solutions.items()
        for index, grid in enumerate(grids)
    }
    weights = output_weights(solutions)
    runs = {
        "run0": load_candidates(args.seed0, "run0"),
        "run1": load_candidates(args.seed1, "run1"),
    }
    _rows, rows_by_output = extract_candidates(
        runs, challenges, truth
    )
    primary_confidences = [
        ranked_groups(
            runs["run0"].get(output_key, {}),
            lambda group: group.kgmon,
        )[0].kgmon
        for output_key in rows_by_output
        if ranked_groups(
            runs["run0"].get(output_key, {}),
            lambda group: group.kgmon,
        )
    ]
    confidence_threshold = float(np.quantile(primary_confidences, 0.4))
    low_confidence_outputs = {
        output_key
        for output_key in rows_by_output
        if not ranked_groups(
            runs["run0"].get(output_key, {}),
            lambda group: group.kgmon,
        )
        or ranked_groups(
            runs["run0"].get(output_key, {}),
            lambda group: group.kgmon,
        )[0].kgmon <= confidence_threshold
    }
    rank_vote = confidence_gated_rank_vote(
        runs["run0"],
        runs["run1"],
        0.4,
    )
    rank_vote_score, rank_vote_solved = score_outputs(
        rank_vote, truth, weights, len(challenges)
    )
    results = []
    solved_by_c: dict[float, set[str]] = {}
    baseline_fold_scores = {}
    for fold in range(5):
        score, _ = score_outputs(
            {
                output_key: grids
                for output_key, grids in rank_vote.items()
                if task_fold(output_key.rsplit("_", 1)[0]) == fold
            },
            truth,
            weights,
            len(challenges),
        )
        baseline_fold_scores[fold] = score
    for c_value in args.c_values:
        selected, folds = evaluate_model(
            rows_by_output,
            truth,
            weights,
            len(challenges),
            c_value=c_value,
            low_confidence_outputs=low_confidence_outputs,
            fallback=rank_vote,
            baseline_fold_scores=baseline_fold_scores,
        )
        score, solved = score_outputs(
            selected, truth, weights, len(challenges)
        )
        paired = paired_bootstrap(
            solved,
            rank_vote_solved,
            weights,
            len(challenges),
            5000,
        )
        results.append(
            {
                "c": c_value,
                "score": score,
                "fold_scores": folds,
                "delta_vs_rank_vote": score - rank_vote_score,
                "gained": sorted(solved - rank_vote_solved),
                "lost": sorted(rank_vote_solved - solved),
                "paired_vs_rank_vote": paired,
            }
        )
        solved_by_c[c_value] = solved

    report = {
        "evidence": "task-disjoint 5-fold out-of-fold candidate reranking",
        "task_count": len(challenges),
        "output_count": len(truth),
        "candidate_rows": sum(len(rows) for rows in rows_by_output.values()),
        "positive_rows": sum(
            row["label"]
            for rows in rows_by_output.values()
            for row in rows
        ),
        "rank_vote_score": rank_vote_score,
        "rank_vote_solved_outputs": len(rank_vote_solved),
        "models": results,
        "decision": (
            "promote"
            if any(
                result["delta_vs_rank_vote"] >= 1.0
                and not result["lost"]
                and sum(
                    fold["delta"] > 0 for fold in result["fold_scores"]
                )
                >= 2
                for result in results
            )
            else "reject"
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"rank-vote score: {rank_vote_score:.2f}%")
    for result in results:
        print(
            f"C={result['c']:.3f} score={result['score']:.2f}% "
            f"delta={result['delta_vs_rank_vote']:+.2f} "
            f"gained={len(result['gained'])} lost={len(result['lost'])}"
        )
    print("decision:", report["decision"])
    print("wrote", args.output)


if __name__ == "__main__":
    main()
