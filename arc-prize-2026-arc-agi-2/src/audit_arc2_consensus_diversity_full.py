"""Audit the attempt-2 consensus gate on the frozen 120-task NVARC-A pool."""

from __future__ import annotations

import bz2
import json
import pickle
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POOL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
if str(POOL) not in sys.path:
    sys.path.insert(0, str(POOL))

from arc_decoder import score_kgmon  # noqa: E402
from src.arc2_consensus_diversity_selector import select_all  # noqa: E402
from src.audit_nvarc_candidates import (  # noqa: E402
    output_weights,
    paired_bootstrap,
)


OUTPUT = ROOT / "research" / "ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json"


def _load_pool() -> dict[str, dict[str, dict]]:
    pool: dict[str, dict[str, dict]] = {}
    for subdir in ("full_eval_passA", "inference_outputs"):
        directory = POOL / subdir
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
                samples[f"{path.name}.out{index}"] = sample
    return pool


def _solved(
    selected: dict[str, list[np.ndarray]],
    challenges: dict,
    solutions: dict,
) -> set[str]:
    solved = set()
    for task_id, task in challenges.items():
        for index, expected in enumerate(solutions[task_id]):
            key = f"{task_id}_{index}"
            candidates = selected.get(key, [])
            if candidates and any(
                np.array_equal(
                    np.asarray(candidate),
                    np.asarray(expected),
                )
                for candidate in candidates[:2]
            ):
                solved.add(key)
    return solved


def _score(solved: set[str], challenges: dict) -> float:
    score = 0.0
    for key in solved:
        task_id, raw_index = key.rsplit("_", 1)
        score += 1.0 / len(challenges[task_id]["test"])
    return score


def audit() -> dict:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    pool = _load_pool()
    kgmon_selected = {
        key: score_kgmon(samples)
        for key, samples in pool.items()
    }
    consensus_selected, diagnostics = select_all(pool)
    kgmon_solved = _solved(kgmon_selected, challenges, solutions)
    consensus_solved = _solved(
        consensus_selected,
        challenges,
        solutions,
    )
    weights = output_weights(solutions)
    sources = Counter(
        info.get("source", "unknown")
        for info in diagnostics.values()
    )
    disagreements = sorted(
        key
        for key, info in diagnostics.items()
        if info.get("selector_agreement") is False
    )
    report = {
        "schema_version": 1,
        "experiment_id": "ARC2_CONSENSUS_DIVERSITY_FULL_120",
        "pool": str(POOL),
        "outputs_in_pool": len(pool),
        "samples_in_pool": sum(len(samples) for samples in pool.values()),
        "tasks": len(challenges),
        "kgmon": {
            "score": _score(kgmon_solved, challenges),
            "solved_outputs": sorted(kgmon_solved),
        },
        "consensus": {
            "score": _score(consensus_solved, challenges),
            "solved_outputs": sorted(consensus_solved),
            "gained": sorted(consensus_solved - kgmon_solved),
            "lost": sorted(kgmon_solved - consensus_solved),
            "sources": dict(sources),
            "disagreement_outputs": disagreements,
            "bootstrap": paired_bootstrap(
                consensus_solved,
                kgmon_solved,
                weights,
                len(challenges),
                iterations=20_000,
            ),
        },
        "claim_boundary": (
            "Public evaluation labels are used only after frozen pool "
            "selection. This is not a hidden-score estimate."
        ),
    }
    report["delta"] = (
        report["consensus"]["score"] - report["kgmon"]["score"]
    )
    report["ok"] = not report["consensus"]["lost"]
    return report


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
