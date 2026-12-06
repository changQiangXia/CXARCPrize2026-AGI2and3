"""Audit structural attempt-2 diversity on the frozen 120-task ARC2 pool."""

from __future__ import annotations

import bz2
import json
import pickle
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc2_consensus_diversity_selector import (  # noqa: E402
    _hash,
    _kgmon,
    _probmul,
    _rank_grids,
    select_all as select_consensus,
    split_passes,
)
from src.audit_arc2_consensus_diversity_full import (  # noqa: E402
    _load_pool,
    _score,
    _solved,
)
from src.audit_nvarc_candidates import paired_bootstrap  # noqa: E402
from src.arc2_metric_consensus_selector import METRICS, ranking  # noqa: E402
from src.arc2_structural_diversity_selector import (  # noqa: E402
    select_all as select_candidate,
)


OUTPUT = ROOT / "research" / "ARC2_P4_STRUCTURAL_SELECTOR_20261102.json"


def _difference_ratio(left: np.ndarray, right: np.ndarray) -> float:
    left = np.asarray(left)
    right = np.asarray(right)
    if left.shape != right.shape or left.size == 0:
        return 1.0 if left.shape != right.shape else 0.0
    return float(np.count_nonzero(left != right)) / float(left.size)


def _p4_select(
    samples: dict[str, dict],
    threshold: float,
) -> list[np.ndarray]:
    primary, base_secondary, _ = split_passes(samples)
    base = {**primary, **base_secondary}
    kg = _rank_grids(base, _kgmon)
    pm = _rank_grids(base, _probmul)
    if not kg:
        return []

    attempt1 = kg[0]
    for candidate in pm[:2]:
        if not np.array_equal(candidate, attempt1):
            return [attempt1, candidate]

    for candidate in kg[1:8]:
        if (
            _difference_ratio(candidate, attempt1) > threshold
            and not np.array_equal(candidate, attempt1)
        ):
            return [attempt1, candidate]

    for candidate in kg[1:4]:
        if not np.array_equal(candidate, attempt1):
            return [attempt1, candidate]
    return [attempt1, attempt1.copy()]


def _structural_max_select(
    samples: dict[str, dict],
    threshold: float = 0.25,
) -> list[np.ndarray]:
    primary, base_secondary, _ = split_passes(samples)
    base = {**primary, **base_secondary}
    kg = _rank_grids(base, _kgmon)
    pm = _rank_grids(base, _probmul)
    if not kg:
        return []

    attempt1 = kg[0]
    kg_second = next(
        (candidate for candidate in kg[1:] if not np.array_equal(candidate, attempt1)),
        None,
    )
    pm_second = next(
        (
            candidate
            for candidate in pm[:2]
            if not np.array_equal(candidate, attempt1)
        ),
        None,
    )
    agree = bool(pm) and np.array_equal(pm[0], attempt1)
    if not agree and pm_second is not None:
        attempt2 = pm_second
    elif pm_second is not None and kg_second is not None:
        pm_difference = _difference_ratio(pm_second, attempt1)
        kg_difference = _difference_ratio(kg_second, attempt1)
        attempt2 = pm_second if pm_difference > kg_difference else kg_second
    elif pm_second is not None:
        attempt2 = pm_second
    elif kg_second is not None:
        attempt2 = kg_second
    else:
        attempt2 = attempt1.copy()

    if np.array_equal(attempt1, attempt2):
        attempt2 = next(
            (
                candidate
                for candidate in kg[1:8]
                if _difference_ratio(candidate, attempt1) > threshold
            ),
            attempt2,
        )
    return [attempt1, attempt2]


def _consensus3_stacked_select(
    samples: dict[str, dict],
    min_appearance: int = 3,
) -> list[np.ndarray]:
    selected = _structural_max_select(samples)
    if len(selected) != 2:
        return selected
    attempt1, attempt2 = selected
    primary, secondary, _ = split_passes(samples)
    appearances: Counter[tuple] = Counter()
    borda: Counter[tuple] = Counter()
    best_rank: dict[tuple, int] = {}
    grids: dict[tuple, np.ndarray] = {}
    pass_top2: dict[tuple, set[int]] = {}
    for pass_index, pass_samples in enumerate((primary, secondary)):
        for metric in METRICS:
            _, ranks = ranking(pass_samples, metric)
            for key, rank in ranks.items():
                appearances[key] += int(rank <= 2)
                if rank <= 2:
                    pass_top2.setdefault(key, set()).add(pass_index)
                borda[key] += max(0, 3 - rank)
                best_rank[key] = min(best_rank.get(key, 999), rank)
        for sample in pass_samples.values():
            grid = np.asarray(sample["solution"], dtype=int)
            grids[_hash(grid)] = grid
    first_hash = _hash(attempt1)
    second_hash = _hash(attempt2)
    ordered = sorted(
        grids,
        key=lambda key: (
            appearances[key],
            borda[key],
            -best_rank[key],
            key,
        ),
        reverse=True,
    )
    replacement = next(
        (
            grids[key]
            for key in ordered
            if appearances[key] >= min_appearance
            and best_rank[key] == 1
            and pass_top2.get(key) == {0, 1}
            and key not in (first_hash, second_hash)
            and grids[key].shape == attempt2.shape
        ),
        None,
    )
    if replacement is not None:
        attempt2 = replacement
    return [attempt1, attempt2]


def _selected_hash(row: list[np.ndarray]) -> tuple[tuple, ...]:
    return tuple(_hash(grid) for grid in row)


def _load_pool_dirs(
    directories: list[tuple[Path, str]],
) -> dict[str, dict[str, dict]]:
    pool: dict[str, dict[str, dict]] = {}
    for directory, suffix in directories:
        if not directory.is_dir():
            continue
        for path in directory.iterdir():
            if not path.is_file():
                continue
            try:
                with bz2.BZ2File(path) as handle:
                    values = pickle.load(handle)
            except Exception:
                continue
            output_key = path.name.split(".", 1)[0]
            samples = pool.setdefault(output_key, {})
            for index, sample in enumerate(values):
                samples[f"{path.name}{suffix}.out{index}"] = sample
    return pool


def _weights(challenges: dict) -> dict[str, float]:
    return {
        f"{task_id}_{index}": 1.0 / len(task["test"])
        for task_id, task in challenges.items()
        for index in range(len(task["test"]))
    }


def _summarize_pool(
    pool: dict[str, dict[str, dict]],
    challenges: dict,
    solutions: dict,
    threshold: float = 0.25,
) -> dict:
    weights = _weights(challenges)
    kgmon_selected = {
        key: _rank_grids(samples, _kgmon)[:2]
        for key, samples in pool.items()
    }
    consensus_selected, diagnostics = select_consensus(pool)
    p4_selected = {
        key: _p4_select(samples, threshold)
        for key, samples in pool.items()
    }
    structural_max_selected = {
        key: _structural_max_select(samples, threshold)
        for key, samples in pool.items()
    }
    consensus3_selected = {
        key: _consensus3_stacked_select(samples)
        for key, samples in pool.items()
    }
    kgmon_solved = _solved(kgmon_selected, challenges, solutions)
    consensus_solved = _solved(consensus_selected, challenges, solutions)
    p4_solved = _solved(p4_selected, challenges, solutions)
    structural_max_solved = _solved(
        structural_max_selected,
        challenges,
        solutions,
    )
    consensus3_solved = _solved(
        consensus3_selected,
        challenges,
        solutions,
    )
    candidate_selected, candidate_diagnostics = select_candidate(pool)
    candidate_solved = _solved(
        candidate_selected,
        challenges,
        solutions,
    )
    changed_vs_consensus = [
        key
        for key in p4_selected
        if _selected_hash(p4_selected[key])
        != _selected_hash(consensus_selected[key])
    ]
    return {
        "tasks": len(challenges),
        "outputs": len(pool),
        "samples": sum(len(samples) for samples in pool.values()),
        "kgmon": {
            "score": _score(kgmon_solved, challenges),
            "solved_outputs": sorted(kgmon_solved),
        },
        "consensus": {
            "score": _score(consensus_solved, challenges),
            "solved_outputs": sorted(consensus_solved),
            "gained_vs_kgmon": sorted(consensus_solved - kgmon_solved),
            "lost_vs_kgmon": sorted(kgmon_solved - consensus_solved),
            "source_counts": {
                source: sum(
                    value == source
                    for value in (
                        details.get("source")
                        for details in diagnostics.values()
                    )
                )
                for source in {
                    details.get("source")
                    for details in diagnostics.values()
                }
            },
        },
        "p4": {
            "score": _score(p4_solved, challenges),
            "solved_outputs": sorted(p4_solved),
            "gained_vs_kgmon": sorted(p4_solved - kgmon_solved),
            "lost_vs_kgmon": sorted(kgmon_solved - p4_solved),
            "gained_vs_consensus": sorted(p4_solved - consensus_solved),
            "lost_vs_consensus": sorted(consensus_solved - p4_solved),
            "changed_vs_consensus": len(changed_vs_consensus),
            "bootstrap_vs_kgmon": paired_bootstrap(
                p4_solved,
                kgmon_solved,
                weights,
                len(challenges),
                iterations=20_000,
            ),
        },
        "structural_max": {
            "score": _score(structural_max_solved, challenges),
            "solved_outputs": sorted(structural_max_solved),
            "gained_vs_kgmon": sorted(structural_max_solved - kgmon_solved),
            "lost_vs_kgmon": sorted(kgmon_solved - structural_max_solved),
            "gained_vs_consensus": sorted(
                structural_max_solved - consensus_solved
            ),
            "lost_vs_consensus": sorted(
                consensus_solved - structural_max_solved
            ),
            "changed_vs_consensus": sum(
                _selected_hash(structural_max_selected[key])
                != _selected_hash(consensus_selected[key])
                for key in structural_max_selected
            ),
            "bootstrap_vs_kgmon": paired_bootstrap(
                structural_max_solved,
                kgmon_solved,
                weights,
                len(challenges),
                iterations=20_000,
            ),
        },
        "consensus3_stacked": {
            "score": _score(consensus3_solved, challenges),
            "solved_outputs": sorted(consensus3_solved),
            "gained_vs_kgmon": sorted(consensus3_solved - kgmon_solved),
            "lost_vs_kgmon": sorted(kgmon_solved - consensus3_solved),
            "gained_vs_structural_max": sorted(
                consensus3_solved - structural_max_solved
            ),
            "lost_vs_structural_max": sorted(
                structural_max_solved - consensus3_solved
            ),
            "changed_vs_structural_max": sum(
                _selected_hash(consensus3_selected[key])
                != _selected_hash(structural_max_selected[key])
                for key in consensus3_selected
            ),
            "bootstrap_vs_kgmon": paired_bootstrap(
                consensus3_solved,
                kgmon_solved,
                weights,
                len(challenges),
                iterations=20_000,
            ),
        },
        "candidate_selector": {
            "score": _score(candidate_solved, challenges),
            "solved_outputs": sorted(candidate_solved),
            "equals_audited_stack": candidate_solved == consensus3_solved,
            "source_counts": {
                source: sum(
                    values.get("source") == source
                    for values in candidate_diagnostics.values()
                )
                for source in sorted(
                    {
                        values.get("source")
                        for values in candidate_diagnostics.values()
                    }
                )
            },
        },
    }


def audit() -> dict:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    pool = _load_pool()
    weights = _weights(challenges)

    kgmon_selected = {
        key: _rank_grids(samples, _kgmon)[:2]
        for key, samples in pool.items()
    }
    consensus_selected, diagnostics = select_consensus(pool)
    kgmon_solved = _solved(kgmon_selected, challenges, solutions)
    consensus_solved = _solved(consensus_selected, challenges, solutions)

    arms = []
    for threshold in (0.05, 0.1, 0.2, 0.25, 0.35, 0.5):
        selected = {
            key: _p4_select(samples, threshold)
            for key, samples in pool.items()
        }
        solved = _solved(selected, challenges, solutions)
        changed = [
            key
            for key in selected
            if _selected_hash(selected[key])
            != _selected_hash(consensus_selected[key])
        ]
        changed_from_kgmon = [
            key
            for key in selected
            if _selected_hash(selected[key])
            != _selected_hash(kgmon_selected[key])
        ]
        arms.append(
            {
                "threshold": threshold,
                "score": _score(solved, challenges),
                "solved_outputs": len(solved),
                "gained_vs_kgmon": sorted(solved - kgmon_solved),
                "lost_vs_kgmon": sorted(kgmon_solved - solved),
                "gained_vs_consensus": sorted(solved - consensus_solved),
                "lost_vs_consensus": sorted(consensus_solved - solved),
                "changed_vs_kgmon": len(changed_from_kgmon),
                "changed_vs_consensus": len(changed),
                "bootstrap_vs_kgmon": paired_bootstrap(
                    solved,
                    kgmon_solved,
                    weights,
                    len(challenges),
                    iterations=20_000,
                ),
            }
        )

    consensus_sources = {
        key: details.get("source")
        for key, details in diagnostics.items()
    }
    structural_max_selected = {
        key: _structural_max_select(samples)
        for key, samples in pool.items()
    }
    structural_max_solved = _solved(
        structural_max_selected,
        challenges,
        solutions,
    )
    candidate_selected, candidate_diagnostics = select_candidate(pool)
    candidate_solved = _solved(
        candidate_selected,
        challenges,
        solutions,
    )
    panels = {}
    stress_input = ROOT / "research" / "woguoat_pixel_stress_panel"
    panel_challenges = json.loads(
        (stress_input / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    panel_solutions = json.loads(
        (stress_input / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    for name, root in (
        ("stress_seed1", stress_input),
        ("stress_seed2", ROOT / "research" / "woguoat_pixel_stress_seed2"),
        ("stress_seed3", ROOT / "research" / "woguoat_lowrank_seed3"),
    ):
        panel_pool = _load_pool_dirs(
            [(root / "inference_outputs", "")]
        )
        panels[name] = _summarize_pool(
            panel_pool,
            panel_challenges,
            panel_solutions,
        )
    targeted = ROOT / "research" / "targeted_support_panel"
    targeted_challenges = json.loads(
        (targeted / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    targeted_solutions = json.loads(
        (targeted / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    targeted_pool = _load_pool_dirs(
        [
            (targeted / "run_x" / "inference_outputs", ".x"),
            (targeted / "run_y" / "inference_outputs", ".y"),
        ]
    )
    panels["targeted_two_seed"] = _summarize_pool(
        targeted_pool,
        targeted_challenges,
        targeted_solutions,
    )
    for name, root, run_dir in (
        (
            "transformed_support",
            ROOT / "research" / "transformed_support_panel",
            "run_x",
        ),
        (
            "rank_fusion_stress",
            ROOT / "research" / "rank_fusion_stress_panel",
            "run_x",
        ),
    ):
        extra_challenges = json.loads(
            (
                root / "input" / "arc-agi_evaluation_challenges.json"
            ).read_text()
        )
        extra_solutions = json.loads(
            (
                root / "input" / "arc-agi_evaluation_solutions.json"
            ).read_text()
        )
        extra_pool = _load_pool_dirs(
            [(root / run_dir / "inference_outputs", "")]
        )
        panels[name] = _summarize_pool(
            extra_pool,
            extra_challenges,
            extra_solutions,
        )

    local_ttt_root = ROOT / "research" / "local_ttt_consensus_panel"
    local_ttt_pool = _load_pool_dirs(
        [(local_ttt_root / "inference_outputs", "")]
    )
    local_task_ids = {
        key.rsplit("_", 1)[0] for key in local_ttt_pool
    }
    all_public_challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    all_public_solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    local_ttt_challenges = {
        task_id: all_public_challenges[task_id]
        for task_id in sorted(local_task_ids)
    }
    local_ttt_solutions = {
        task_id: all_public_solutions[task_id]
        for task_id in sorted(local_task_ids)
    }
    panels["local_ttt_consensus"] = _summarize_pool(
        local_ttt_pool,
        local_ttt_challenges,
        local_ttt_solutions,
    )
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_P4_STRUCTURAL_SELECTOR",
        "recorded_at_utc": "2026-11-02T12:10:00Z",
        "pool": str(POOL),
        "tasks": len(challenges),
        "outputs": len(pool),
        "kgmon": {
            "score": _score(kgmon_solved, challenges),
            "solved_outputs": sorted(kgmon_solved),
        },
        "consensus_reference": {
            "score": _score(consensus_solved, challenges),
            "solved_outputs": sorted(consensus_solved),
            "gained_vs_kgmon": sorted(consensus_solved - kgmon_solved),
            "lost_vs_kgmon": sorted(kgmon_solved - consensus_solved),
            "source_counts": {
                source: sum(value == source for value in consensus_sources.values())
                for source in sorted(set(consensus_sources.values()))
            },
        },
        "structural_max_reference": {
            "score": _score(structural_max_solved, challenges),
            "solved_outputs": sorted(structural_max_solved),
            "gained_vs_consensus": sorted(
                structural_max_solved - consensus_solved
            ),
            "lost_vs_consensus": sorted(
                consensus_solved - structural_max_solved
            ),
            "changed_vs_consensus": sum(
                _selected_hash(structural_max_selected[key])
                != _selected_hash(consensus_selected[key])
                for key in structural_max_selected
            ),
            "bootstrap_vs_kgmon": paired_bootstrap(
                structural_max_solved,
                kgmon_solved,
                weights,
                len(challenges),
                iterations=20_000,
            ),
        },
        "candidate_selector_reference": {
            "score": _score(candidate_solved, challenges),
            "solved_outputs": sorted(candidate_solved),
            "gained_vs_consensus": sorted(
                candidate_solved - consensus_solved
            ),
            "lost_vs_consensus": sorted(
                consensus_solved - candidate_solved
            ),
            "gained_vs_structural_max": sorted(
                candidate_solved - structural_max_solved
            ),
            "lost_vs_structural_max": sorted(
                structural_max_solved - candidate_solved
            ),
            "changed_vs_structural_max": sum(
                _selected_hash(candidate_selected[key])
                != _selected_hash(structural_max_selected[key])
                for key in candidate_selected
            ),
            "source_counts": {
                source: sum(
                    values.get("source") == source
                    for values in candidate_diagnostics.values()
                )
                for source in sorted(
                    {
                        values.get("source")
                        for values in candidate_diagnostics.values()
                    }
                )
            },
            "bootstrap_vs_kgmon": paired_bootstrap(
                candidate_solved,
                kgmon_solved,
                weights,
                len(challenges),
                iterations=20_000,
            ),
        },
        "arms": arms,
        "independent_panels": panels,
        "claim_boundary": (
            "Public-evaluation labels are used only after frozen candidate-pool "
            "selection. This is not a hidden-score estimate."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
