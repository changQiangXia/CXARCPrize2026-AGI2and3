"""Offline audit of NVARC candidate generation and selection.

The two public seed archives contain every raw candidate, its beam score, and
eight augmented-NLL scores. This script reuses the exact local NVARC grouping
and kgmon score while evaluating cross-seed selection policies on the public
120-task evaluation set.

No Kaggle API calls, model loads, training, or submission files are involved.
"""

from __future__ import annotations

import argparse
import bz2
import hashlib
import json
import pickle
import sys
import tarfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    PROJECT_ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
sys.path.insert(0, str(LOCAL_WORK))

import arc_decoder as D  # noqa: E402


@dataclass(frozen=True)
class CandidateGroup:
    grid: np.ndarray
    guesses: tuple[dict, ...]
    per_run: dict[str, tuple[dict, ...]]

    @property
    def kgmon(self) -> float:
        return float(D.getter_kgmon(list(self.guesses)))

    @property
    def run_count(self) -> int:
        return len(self.per_run)

    @property
    def balanced_evidence(self) -> float:
        return float(
            sum(
                len(run_guesses)
                - np.mean(
                    [
                        score
                        for guess in run_guesses
                        for score in guess["score_aug"]
                    ]
                )
                for run_guesses in self.per_run.values()
            )
        )


def _iter_archive(path: Path) -> Iterable[tuple[str, bytes]]:
    if path.is_dir():
        for item in sorted(path.iterdir()):
            if item.is_file():
                yield item.name, item.read_bytes()
        return
    with tarfile.open(path) as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            handle = archive.extractfile(member)
            if handle is None:
                continue
            yield Path(member.name).name, handle.read()


def load_candidates(path: Path, run: str) -> dict[str, dict[str, dict]]:
    """Load one candidate archive into NVARC's output-key keyed layout."""
    candidates: dict[str, dict[str, dict]] = defaultdict(dict)
    for filename, payload in _iter_archive(path):
        output_key = filename.split(".")[0]
        for index, sample in enumerate(pickle.loads(bz2.decompress(payload))):
            sample_id = f"{run}:{filename}:out{index}"
            candidates[output_key][sample_id] = sample
    return dict(candidates)


def pool_candidates(
    runs: dict[str, dict[str, dict[str, dict]]],
) -> dict[str, dict[str, dict]]:
    pooled: dict[str, dict[str, dict]] = defaultdict(dict)
    for run, candidates in runs.items():
        for output_key, samples in candidates.items():
            for sample_id, sample in samples.items():
                pooled[output_key][f"{run}:{sample_id}"] = sample
    return dict(pooled)


def grouped_candidates(
    samples: dict[str, dict],
) -> dict[tuple, CandidateGroup]:
    grouped: dict[tuple, list[tuple[str, dict]]] = defaultdict(list)
    for sample_id, sample in samples.items():
        grouped[D.hashable(sample["solution"])].append((sample_id, sample))

    result: dict[tuple, CandidateGroup] = {}
    for grid_key, items in grouped.items():
        per_run: dict[str, list[dict]] = defaultdict(list)
        for sample_id, sample in items:
            run = sample_id.split(":", 1)[0]
            per_run[run].append(sample)
        result[grid_key] = CandidateGroup(
            grid=np.asarray(items[0][1]["solution"]),
            guesses=tuple(sample for _, sample in items),
            per_run={run: tuple(values) for run, values in per_run.items()},
        )
    return result


def ranked_groups(
    samples: dict[str, dict],
    score: Callable[[CandidateGroup], float],
) -> list[CandidateGroup]:
    groups = grouped_candidates(samples)
    return sorted(
        groups.values(),
        key=lambda group: (-score(group), tuple(map(tuple, group.grid))),
    )


def top_unique(
    groups: Iterable[CandidateGroup],
    limit: int = 2,
) -> list[np.ndarray]:
    result: list[np.ndarray] = []
    seen: set[tuple] = set()
    for group in groups:
        key = D.hashable(group.grid)
        if key in seen:
            continue
        seen.add(key)
        result.append(group.grid)
        if len(result) == limit:
            break
    return result


def exact_kgmon_rank(samples: dict[str, dict]) -> list[np.ndarray]:
    return D.score_kgmon(samples)


def output_weights(
    solutions: dict[str, list[list[list[int]]]],
) -> dict[str, float]:
    return {
        f"{task}_{index}": 1.0 / len(outputs)
        for task, outputs in solutions.items()
        for index in range(len(outputs))
    }


def score_outputs(
    selected: dict[str, list[np.ndarray]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    task_count: int,
) -> tuple[float, set[str]]:
    solved = {
        output_key
        for output_key, guesses in selected.items()
        if any(np.array_equal(guess, truth[output_key]) for guess in guesses[:2])
    }
    score = 100.0 * sum(weights[key] for key in solved) / task_count
    return score, solved


def task_score_map(
    solved: set[str],
    weights: dict[str, float],
) -> dict[str, float]:
    scores: dict[str, float] = defaultdict(float)
    for output_key in solved:
        task = output_key.rsplit("_", 1)[0]
        scores[task] += weights[output_key]
    return dict(scores)


def task_fold(task: str, folds: int = 5) -> int:
    """Stable task-disjoint fold assignment independent of process hash seeds."""
    digest = hashlib.sha256(task.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % folds


def fold_scores(
    task_scores: dict[str, float],
    task_folds: dict[str, int],
) -> dict[str, dict]:
    groups: dict[int, list[float]] = defaultdict(list)
    for task, score in task_scores.items():
        groups[task_folds[task]].append(float(score))
    return {
        str(fold): {
            "tasks": len(values),
            "score": float(np.mean(values)) if values else 0.0,
        }
        for fold, values in sorted(groups.items())
    }


def paired_bootstrap(
    selected: set[str],
    baseline: set[str],
    weights: dict[str, float],
    task_count: int,
    iterations: int,
    seed: int = 20261021,
) -> dict:
    task_ids = sorted(
        {output_key.rsplit("_", 1)[0] for output_key in weights}
    )
    selected_by_task = task_score_map(selected, weights)
    baseline_by_task = task_score_map(baseline, weights)
    differences = np.asarray(
        [
            selected_by_task.get(task, 0.0)
            - baseline_by_task.get(task, 0.0)
            for task in task_ids
        ]
    )
    rng = np.random.default_rng(seed)
    indices = rng.integers(
        0,
        len(differences),
        size=(iterations, len(differences)),
    )
    means = 100.0 * differences[indices].mean(axis=1)
    return {
        "delta_points": 100.0 * float(differences.mean()),
        "bootstrap_95_ci_points": [
            float(np.quantile(means, 0.025)),
            float(np.quantile(means, 0.975)),
        ],
        "probability_delta_positive": float(np.mean(means > 0)),
        "tasks_gained": int(np.sum(differences > 0)),
        "tasks_lost": int(np.sum(differences < 0)),
        "bootstrap_iterations": iterations,
    }


def oracle_outputs(
    candidates: dict[str, dict[str, dict]],
    truth: dict[str, np.ndarray],
) -> set[str]:
    return {
        output_key
        for output_key, samples in candidates.items()
        if any(
            np.array_equal(sample["solution"], truth[output_key])
            for sample in samples.values()
        )
    }


def confidence_gated(
    base: dict[str, dict[str, dict]],
    other: dict[str, dict[str, dict]],
    base_name: str,
    other_name: str,
    quantile: float,
) -> dict[str, list[np.ndarray]]:
    base_ranked = {
        output_key: ranked_groups(samples, lambda group: group.kgmon)
        for output_key, samples in base.items()
    }
    confidences = [
        groups[0].kgmon for groups in base_ranked.values() if groups
    ]
    threshold = float(np.quantile(confidences, quantile))
    pooled = pool_candidates({base_name: base, other_name: other})

    selected: dict[str, list[np.ndarray]] = {}
    for output_key, groups in base_ranked.items():
        if groups and groups[0].kgmon <= threshold:
            selected[output_key] = top_unique(
                ranked_groups(pooled[output_key], lambda group: group.kgmon)
            )
        else:
            selected[output_key] = top_unique(groups)
    return selected


def confidence_gated_union(
    base: dict[str, dict[str, dict]],
    other: dict[str, dict[str, dict]],
    base_name: str,
    other_name: str,
    quantile: float,
) -> dict[str, list[np.ndarray]]:
    """Use per-run top-2 evidence only on low-confidence base outputs."""
    base_ranked = {
        output_key: ranked_groups(samples, lambda group: group.kgmon)
        for output_key, samples in base.items()
    }
    confidences = [
        groups[0].kgmon for groups in base_ranked.values() if groups
    ]
    threshold = float(np.quantile(confidences, quantile))
    union = union_per_run_top2(
        {base_name: base, other_name: other}
    )
    selected: dict[str, list[np.ndarray]] = {}
    for output_key, groups in base_ranked.items():
        if groups and groups[0].kgmon <= threshold:
            selected[output_key] = union.get(output_key, [])
        else:
            selected[output_key] = top_unique(groups)
    return selected


def confidence_gated_best_run(
    base: dict[str, dict[str, dict]],
    other: dict[str, dict[str, dict]],
    quantile: float,
) -> dict[str, list[np.ndarray]]:
    """On low-confidence outputs, keep one pass's calibrated top-2 intact."""
    base_ranked = {
        output_key: ranked_groups(samples, lambda group: group.kgmon)
        for output_key, samples in base.items()
    }
    other_ranked = {
        output_key: ranked_groups(samples, lambda group: group.kgmon)
        for output_key, samples in other.items()
    }
    confidences = [
        groups[0].kgmon for groups in base_ranked.values() if groups
    ]
    threshold = float(np.quantile(confidences, quantile))

    selected: dict[str, list[np.ndarray]] = {}
    for output_key in sorted(set(base_ranked) | set(other_ranked)):
        base_groups = base_ranked.get(output_key, [])
        other_groups = other_ranked.get(output_key, [])
        use_other = (
            other_groups
            and (
                not base_groups
                or (
                    base_groups[0].kgmon <= threshold
                    and other_groups[0].kgmon > base_groups[0].kgmon
                )
            )
        )
        selected[output_key] = top_unique(
            other_groups if use_other else base_groups
        )
    return selected


def confidence_gated_rank_vote(
    base: dict[str, dict[str, dict]],
    other: dict[str, dict[str, dict]],
    quantile: float,
) -> dict[str, list[np.ndarray]]:
    """Rerank uncertain outputs without comparing raw cross-pass scores."""
    base_ranked = {
        output_key: ranked_groups(samples, lambda group: group.kgmon)
        for output_key, samples in base.items()
    }
    other_ranked = {
        output_key: ranked_groups(samples, lambda group: group.kgmon)
        for output_key, samples in other.items()
    }
    confidences = [
        groups[0].kgmon for groups in base_ranked.values() if groups
    ]
    threshold = float(np.quantile(confidences, quantile))

    selected: dict[str, list[np.ndarray]] = {}
    for output_key in sorted(set(base_ranked) | set(other_ranked)):
        base_groups = base_ranked.get(output_key, [])
        if base_groups and base_groups[0].kgmon > threshold:
            selected[output_key] = top_unique(base_groups)
            continue
        fused: dict[tuple, dict] = {}
        for groups in (base_groups, other_ranked.get(output_key, [])):
            for rank, group in enumerate(groups[:6], start=1):
                key = D.hashable(group.grid)
                entry = fused.setdefault(
                    key,
                    {
                        "grid": group.grid,
                        "top_votes": 0,
                        "best_reciprocal_rank": 0.0,
                    },
                )
                entry["top_votes"] += int(rank == 1)
                entry["best_reciprocal_rank"] = max(
                    entry["best_reciprocal_rank"], 1.0 / rank
                )
        ordered = sorted(
            fused.values(),
            key=lambda entry: (
                -entry["top_votes"],
                -entry["best_reciprocal_rank"],
                D.hashable(entry["grid"]),
            ),
        )
        selected[output_key] = [
            entry["grid"] for entry in ordered[:2]
        ]
        if len(selected[output_key]) < 2:
            selected[output_key] = top_unique(
                [
                    CandidateGroup(np.asarray(grid), (), {})
                    for grid in (
                        selected[output_key]
                        + [group.grid for group in base_groups[:2]]
                        + [
                            group.grid
                            for group in other_ranked.get(output_key, [])[:2]
                        ]
                    )
                ]
            )
    return selected


def symmetric_gated(
    run0: dict[str, dict[str, dict]],
    run1: dict[str, dict[str, dict]],
    quantile: float,
) -> dict[str, list[np.ndarray]]:
    left = confidence_gated(run0, run1, "run0", "run1", quantile)
    right = confidence_gated(run1, run0, "run1", "run0", quantile)
    keys = sorted(set(left) | set(right))
    return {
        key: top_unique(
            [
                CandidateGroup(np.asarray(grid), (), {})
                for grid in left.get(key, []) + right.get(key, [])
            ]
        )
        for key in keys
    }


def diverse_attempts(
    run0: dict[str, dict[str, dict]],
    run1: dict[str, dict[str, dict]],
) -> dict[str, list[np.ndarray]]:
    keys = sorted(set(run0) | set(run1))
    selected: dict[str, list[np.ndarray]] = {}
    for key in keys:
        picks: list[np.ndarray] = []
        for run in (run0, run1):
            if key not in run:
                continue
            ranked = ranked_groups(run[key], lambda group: group.kgmon)
            if ranked:
                picks.append(ranked[0].grid)
        selected[key] = top_unique(
            [
                CandidateGroup(np.asarray(grid), (), {})
                for grid in picks
            ]
        )
    return selected


def union_per_run_top2(
    runs: dict[str, dict[str, dict[str, dict]]],
    limit: int = 2,
) -> dict[str, list[np.ndarray]]:
    """Rank the union of each run's own top-2 by best run-local kgmon.

    Unlike pooled kgmon, this does not let repeated generation across runs
    amplify support for the same wrong grid before the two attempts are chosen.
    """
    ranked = {
        run: {
            output_key: ranked_groups(
                samples, lambda group: group.kgmon
            )[:limit]
            for output_key, samples in candidates.items()
        }
        for run, candidates in runs.items()
    }
    keys = sorted({key for output in ranked.values() for key in output})
    selected: dict[str, list[np.ndarray]] = {}
    for key in keys:
        candidates: dict[tuple, tuple[float, np.ndarray]] = {}
        for output in ranked.values():
            for group in output.get(key, []):
                grid_key = D.hashable(group.grid)
                previous = candidates.get(grid_key)
                if previous is None or group.kgmon > previous[0]:
                    candidates[grid_key] = (group.kgmon, group.grid)
        ordered = sorted(
            candidates.values(),
            key=lambda item: (
                -item[0],
                tuple(map(tuple, item[1])),
            ),
        )
        selected[key] = [grid for _, grid in ordered[:limit]]
    return selected


def safe_fill(
    base: dict[str, dict[str, dict]],
    other: dict[str, dict[str, dict]],
    base_name: str,
    other_name: str,
) -> dict[str, list[np.ndarray]]:
    """Preserve base top-2 and use the other run only for empty slots."""
    pooled = pool_candidates({base_name: base, other_name: other})
    selected: dict[str, list[np.ndarray]] = {}
    for output_key in sorted(set(base) | set(other)):
        primary = top_unique(
            ranked_groups(
                base.get(output_key, {}),
                lambda group: group.kgmon,
            )
        )
        if len(primary) == 2:
            selected[output_key] = primary
            continue
        extras = top_unique(
            ranked_groups(
                pooled[output_key],
                lambda group: group.kgmon,
            )
        )
        selected[output_key] = top_unique(
            [
                CandidateGroup(np.asarray(grid), (), {})
                for grid in primary + extras
            ]
        )
    return selected


def report_strategy(
    name: str,
    selected: dict[str, list[np.ndarray]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    task_count: int,
    baseline_solved: set[str] | None = None,
    bootstrap_iterations: int = 5000,
) -> dict:
    score, solved = score_outputs(selected, truth, weights, task_count)
    row = {
        "name": name,
        "score": score,
        "solved_outputs": len(solved),
        "solved": sorted(solved),
        "solved_tasks": sorted(task_score_map(solved, weights)),
        "task_scores": dict(sorted(task_score_map(solved, weights).items())),
    }
    if baseline_solved is not None:
        row["gained"] = sorted(solved - baseline_solved)
        row["lost"] = sorted(baseline_solved - solved)
        row["paired_baseline"] = paired_bootstrap(
            solved,
            baseline_solved,
            weights,
            task_count,
            bootstrap_iterations,
        )
    print(
        f"{name:28s} score={score:6.2f}% "
        f"outputs={len(solved):3d}/172"
    )
    if baseline_solved is not None:
        print(
            f"{'':28s} gained={row['gained']} lost={row['lost']}"
        )
        paired = row["paired_baseline"]
        print(
            f"{'':28s} paired_delta={paired['delta_points']:+.2f} "
            f"95%CI=[{paired['bootstrap_95_ci_points'][0]:+.2f}, "
            f"{paired['bootstrap_95_ci_points'][1]:+.2f}] "
            f"P(delta>0)={paired['probability_delta_positive']:.3f}"
        )
    return row


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate_archives", nargs="+", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        help="optional JSON report path",
    )
    parser.add_argument(
        "--bootstrap-iterations",
        type=int,
        default=5000,
    )
    args = parser.parse_args()

    challenges = json.loads(
        (
            PROJECT_ROOT / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    solutions = json.loads(
        (
            PROJECT_ROOT / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)

    runs = {
        f"run{index}": load_candidates(path, f"run{index}")
        for index, path in enumerate(args.candidate_archives)
    }
    pooled = pool_candidates(runs)
    report: dict = {
        "inputs": [str(path) for path in args.candidate_archives],
        "task_count": len(challenges),
        "output_count": len(truth),
        "folds": 5,
        "holdout_fold": 0,
        "task_folds": {
            task: task_fold(task)
            for task in sorted(challenges)
        },
        "runs": {},
        "strategies": [],
    }

    baseline_solved: set[str] | None = None
    for run_name, candidates in runs.items():
        baseline = {
            key: exact_kgmon_rank(samples)
            for key, samples in candidates.items()
        }
        oracle = oracle_outputs(candidates, truth)
        score, solved = score_outputs(
            baseline, truth, weights, len(challenges)
        )
        if baseline_solved is None:
            baseline_solved = solved
        run_report = {
            "archive": str(args.candidate_archives[int(run_name[-1])]),
            "covered_outputs": len(candidates),
            "oracle_outputs": len(oracle),
            "oracle_score": (
                100.0
                * sum(weights[key] for key in oracle)
                / len(challenges)
            ),
            "kgmon_score": score,
            "kgmon_solved_outputs": len(solved),
        }
        report["runs"][run_name] = run_report
        print(
            f"{run_name}: covered={len(candidates):3d}/172 "
            f"oracle={run_report['oracle_score']:6.2f}% "
            f"kgmon={score:6.2f}%"
        )

    pooled_kgmon = {
        key: exact_kgmon_rank(samples)
        for key, samples in pooled.items()
    }
    report["strategies"].append(
        report_strategy(
            "pooled_kgmon",
            pooled_kgmon,
            truth,
            weights,
            len(challenges),
            baseline_solved,
            args.bootstrap_iterations,
        )
    )

    balanced = {
        key: top_unique(
            ranked_groups(
                samples,
                lambda group: group.balanced_evidence,
            )
        )
        for key, samples in pooled.items()
    }
    report["strategies"].append(
        report_strategy(
            "pooled_balanced_evidence",
            balanced,
            truth,
            weights,
            len(challenges),
            baseline_solved,
            args.bootstrap_iterations,
        )
    )

    agreement = {
        key: top_unique(
            ranked_groups(
                samples,
                lambda group: (
                    1000.0 * group.run_count + group.kgmon
                ),
            )
        )
        for key, samples in pooled.items()
    }
    report["strategies"].append(
        report_strategy(
            "cross_seed_agreement",
            agreement,
            truth,
            weights,
            len(challenges),
            baseline_solved,
            args.bootstrap_iterations,
        )
    )

    if "run0" in runs and "run1" in runs:
        report["strategies"].append(
            report_strategy(
                "union_per_run_top2",
                union_per_run_top2(runs),
                truth,
                weights,
                len(challenges),
                baseline_solved,
                args.bootstrap_iterations,
            )
        )
        report["strategies"].append(
            report_strategy(
                "safe_fill_run1",
                safe_fill(
                    runs["run0"], runs["run1"], "run0", "run1"
                ),
                truth,
                weights,
                len(challenges),
                baseline_solved,
                args.bootstrap_iterations,
            )
        )
        for quantile in (0.4, 0.5):
            report["strategies"].append(
                report_strategy(
                    f"gated_rank_vote_q{quantile:g}",
                    confidence_gated_rank_vote(
                        runs["run0"],
                        runs["run1"],
                        quantile,
                    ),
                    truth,
                    weights,
                    len(challenges),
                    baseline_solved,
                    args.bootstrap_iterations,
                )
            )
        report["strategies"].append(
            report_strategy(
                "diverse_run_top1",
                diverse_attempts(runs["run0"], runs["run1"]),
                truth,
                weights,
                len(challenges),
                baseline_solved,
                args.bootstrap_iterations,
            )
        )
        for quantile in (0.25, 0.5, 0.75):
            report["strategies"].append(
                report_strategy(
                    f"gated_best_run_q{quantile:g}",
                    confidence_gated_best_run(
                        runs["run0"],
                        runs["run1"],
                        quantile,
                    ),
                    truth,
                    weights,
                    len(challenges),
                    baseline_solved,
                    args.bootstrap_iterations,
                )
            )
            report["strategies"].append(
                report_strategy(
                    f"gated_union_q{quantile:g}",
                    confidence_gated_union(
                        runs["run0"],
                        runs["run1"],
                        "run0",
                        "run1",
                        quantile,
                    ),
                    truth,
                    weights,
                    len(challenges),
                    baseline_solved,
                    args.bootstrap_iterations,
                )
            )
            report["strategies"].append(
                report_strategy(
                    f"gated_pool_q{quantile:g}",
                    confidence_gated(
                        runs["run0"],
                        runs["run1"],
                        "run0",
                        "run1",
                        quantile,
                    ),
                    truth,
                    weights,
                    len(challenges),
                    baseline_solved,
                    args.bootstrap_iterations,
                )
            )
            report["strategies"].append(
                report_strategy(
                    f"symmetric_gated_q{quantile:g}",
                    symmetric_gated(
                        runs["run0"], runs["run1"], quantile
                    ),
                    truth,
                    weights,
                    len(challenges),
                    baseline_solved,
                    args.bootstrap_iterations,
                )
            )

    for strategy in report["strategies"]:
        strategy["fold_scores"] = fold_scores(
            strategy["task_scores"],
            report["task_folds"],
        )

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
