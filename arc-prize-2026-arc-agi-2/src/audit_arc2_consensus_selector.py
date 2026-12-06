"""Audit the zero-compute consensus selector on both public seed archives."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_ROOT = ROOT / "research" / "vendor" / "nvarc-harness" / "runs"
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

import arc_decoder as D  # noqa: E402
from astra_bridge import run_expert  # noqa: E402
from src.audit_nvarc_candidates import (  # noqa: E402
    grouped_candidates,
    load_candidates,
    output_weights,
    paired_bootstrap,
    score_outputs,
)
from src.score_consensus_probmul import (  # noqa: E402
    score_consensus_probmul,
    selector_decision,
)


OUTPUT = ROOT / "research" / "ARC2_CONSENSUS_SELECTOR_AUDIT_20261030.json"
LOCAL_DEV_TASKS = {
    "0934a4d8",
    "36a08778",
    "981571dc",
    "aa4ec2a5",
}


def _unique_two(grids: list[np.ndarray]) -> list[np.ndarray]:
    selected = []
    seen = set()
    for grid in grids:
        key = D.hashable(grid)
        if key in seen:
            continue
        seen.add(key)
        selected.append(grid)
        if len(selected) == 2:
            break
    return selected


def _select(samples, selector) -> list[np.ndarray]:
    return _unique_two(
        selector(
            samples,
            score_kgmon=D.score_kgmon,
            score_full_probmul_3=D.score_full_probmul_3,
        )
    )


def _submission_from_selected(
    queries: dict[str, Any],
    selected: dict[str, list[np.ndarray]],
) -> dict[str, list[dict[str, list[list[int]]]]]:
    submission = {
        task: [
            {"attempt_1": [[0]], "attempt_2": [[0]]}
            for _ in task_data["test"]
        ]
        for task, task_data in queries.items()
    }
    for output_key, grids in selected.items():
        task, raw_index = output_key.rsplit("_", 1)
        index = int(raw_index)
        values = [np.asarray(grid).tolist() for grid in grids[:2]]
        while len(values) < 2:
            values.append(values[-1] if values else [[0]])
        submission[task][index] = {
            "attempt_1": values[0],
            "attempt_2": values[1],
        }
    return submission


def _selected_from_submission(
    submission: dict[str, list[dict[str, list[list[int]]]]],
) -> dict[str, list[np.ndarray]]:
    return {
        f"{task}_{index}": [
            np.asarray(output["attempt_1"]),
            np.asarray(output["attempt_2"]),
        ]
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def _ranking_changed(
    left: list[np.ndarray],
    right: list[np.ndarray],
) -> bool:
    return [D.hashable(grid) for grid in left] != [
        D.hashable(grid) for grid in right
    ]


def audit_seed(
    seed: int,
    *,
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    queries: dict[str, Any],
    task_count: int,
) -> dict[str, Any]:
    archive = ARCHIVE_ROOT / f"s{seed}" / f"cands_seed{seed}.tar"
    candidates = load_candidates(archive, f"run{seed}")
    kgmon_selected = {
        key: _unique_two(D.score_kgmon(samples))
        for key, samples in candidates.items()
    }
    probmul_selected = {
        key: _unique_two(D.score_full_probmul_3(samples))
        for key, samples in candidates.items()
    }
    consensus_selected = {
        key: _select(samples, score_consensus_probmul)
        for key, samples in candidates.items()
    }
    decisions = {
        key: selector_decision(
            samples,
            score_kgmon=D.score_kgmon,
            score_full_probmul_3=D.score_full_probmul_3,
        )
        for key, samples in candidates.items()
    }
    kgmon_score, kgmon_solved = score_outputs(
        kgmon_selected,
        truth,
        weights,
        task_count,
    )
    probmul_score, probmul_solved = score_outputs(
        probmul_selected,
        truth,
        weights,
        task_count,
    )
    consensus_score, consensus_solved = score_outputs(
        consensus_selected,
        truth,
        weights,
        task_count,
    )

    kgmon_submission = _submission_from_selected(
        queries,
        kgmon_selected,
    )
    consensus_submission = _submission_from_selected(
        queries,
        consensus_selected,
    )
    kgmon_astra, kgmon_diagnostics = run_expert(
        queries,
        kgmon_submission,
        promote=True,
        time_budget_seconds=300,
    )
    consensus_astra, consensus_diagnostics = run_expert(
        queries,
        consensus_submission,
        promote=True,
        time_budget_seconds=300,
    )
    kgmon_astra_score, kgmon_astra_solved = score_outputs(
        _selected_from_submission(kgmon_astra),
        truth,
        weights,
        task_count,
    )
    consensus_astra_score, consensus_astra_solved = score_outputs(
        _selected_from_submission(consensus_astra),
        truth,
        weights,
        task_count,
    )
    changed = sorted(
        key
        for key in candidates
        if _ranking_changed(
            kgmon_selected[key],
            consensus_selected[key],
        )
    )
    disagreement = sorted(
        key
        for key, decision in decisions.items()
        if not decision["top1_agree"]
    )
    promoted_kgmon = sorted(
        key
        for key, info in kgmon_diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    )
    promoted_consensus = sorted(
        key
        for key, info in consensus_diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    )
    return {
        "seed": seed,
        "archive": str(archive),
        "candidate_groups": sum(
            len(grouped_candidates(samples))
            for samples in candidates.values()
        ),
        "outputs": len(candidates),
        "top1_disagreements": len(disagreement),
        "top1_disagreement_outputs": disagreement,
        "changed_outputs": changed,
        "kgmon": {
            "score": kgmon_score,
            "solved_outputs": sorted(kgmon_solved),
        },
        "probmul": {
            "score": probmul_score,
            "delta": probmul_score - kgmon_score,
            "gained": sorted(probmul_solved - kgmon_solved),
            "lost": sorted(kgmon_solved - probmul_solved),
        },
        "consensus": {
            "score": consensus_score,
            "delta": consensus_score - kgmon_score,
            "gained": sorted(consensus_solved - kgmon_solved),
            "lost": sorted(kgmon_solved - consensus_solved),
            "bootstrap": paired_bootstrap(
                consensus_solved,
                kgmon_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        },
        "astra_stack": {
            "kgmon_score": kgmon_astra_score,
            "consensus_score": consensus_astra_score,
            "delta": consensus_astra_score - kgmon_astra_score,
            "gained": sorted(consensus_astra_solved - kgmon_astra_solved),
            "lost": sorted(kgmon_astra_solved - consensus_astra_solved),
            "kgmon_promoted": promoted_kgmon,
            "consensus_promoted": promoted_consensus,
        },
    }


def audit_local_dev4(
    *,
    truth: dict[str, np.ndarray],
    queries: dict[str, Any],
) -> dict[str, Any]:
    decoder = D.ArcDecoder(None, 2)
    decoder.load_decoded_results(str(LOCAL_WORK / "inference_outputs"))
    expected_keys = {
        f"{task}_{index}"
        for task in LOCAL_DEV_TASKS
        for index in range(len(queries[task]["test"]))
    }
    if set(decoder.decoded_results) != expected_keys:
        raise RuntimeError(
            "local dev decoded-output set changed: "
            f"{sorted(decoder.decoded_results)} != {sorted(expected_keys)}"
        )
    kgmon_selected = {
        key: _unique_two(D.score_kgmon(samples))
        for key, samples in decoder.decoded_results.items()
    }
    consensus_selected = {
        key: _select(samples, score_consensus_probmul)
        for key, samples in decoder.decoded_results.items()
    }
    dev_queries = {
        task: queries[task]
        for task in sorted(LOCAL_DEV_TASKS)
    }
    kgmon_submission = _submission_from_selected(
        dev_queries,
        kgmon_selected,
    )
    consensus_submission = _submission_from_selected(
        dev_queries,
        consensus_selected,
    )
    kgmon_astra, kgmon_diagnostics = run_expert(
        dev_queries,
        kgmon_submission,
        promote=True,
        time_budget_seconds=300,
    )
    consensus_astra, consensus_diagnostics = run_expert(
        dev_queries,
        consensus_submission,
        promote=True,
        time_budget_seconds=300,
    )

    def solved_keys(submission) -> list[str]:
        selected = _selected_from_submission(submission)
        return sorted(
            key
            for key, grids in selected.items()
            if any(np.array_equal(grid, truth[key]) for grid in grids[:2])
        )

    kgmon_solved = sorted(
        key
        for key, grids in kgmon_selected.items()
        if any(np.array_equal(grid, truth[key]) for grid in grids[:2])
    )
    consensus_solved = sorted(
        key
        for key, grids in consensus_selected.items()
        if any(np.array_equal(grid, truth[key]) for grid in grids[:2])
    )
    return {
        "tasks": sorted(LOCAL_DEV_TASKS),
        "outputs": len(expected_keys),
        "kgmon_solved": kgmon_solved,
        "consensus_solved": consensus_solved,
        "selector_gained": sorted(set(consensus_solved) - set(kgmon_solved)),
        "selector_lost": sorted(set(kgmon_solved) - set(consensus_solved)),
        "kgmon_astra_solved": solved_keys(kgmon_astra),
        "consensus_astra_solved": solved_keys(consensus_astra),
        "kgmon_promoted": sorted(
            key
            for key, info in kgmon_diagnostics.items()
            if info.get("status") == "promoted_to_attempt_2"
        ),
        "consensus_promoted": sorted(
            key
            for key, info in consensus_diagnostics.items()
            if info.get("status") == "promoted_to_attempt_2"
        ),
    }


def audit() -> dict[str, Any]:
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    queries = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    seeds = {
        str(seed): audit_seed(
            seed,
            truth=truth,
            weights=weights,
            queries=queries,
            task_count=len(solutions),
        )
        for seed in (0, 1)
    }
    local_dev4 = audit_local_dev4(truth=truth, queries=queries)
    checks = {
        "two_seed_archives": len(seeds) == 2,
        "sufficient_candidate_coverage": all(
            row["outputs"] >= 150
            for row in seeds.values()
        ),
        "baseline_seed0_reproduced": bool(
            np.isclose(
                seeds["0"]["kgmon"]["score"],
                28.47222222222222,
            )
        ),
        "baseline_seed1_reproduced": bool(
            np.isclose(
                seeds["1"]["kgmon"]["score"],
                26.527777777777775,
            )
        ),
        "no_seed_score_loss": all(
            row["consensus"]["delta"] >= -1e-9
            for row in seeds.values()
        ),
        "no_seed_output_loss": all(
            not row["consensus"]["lost"]
            for row in seeds.values()
        ),
        "at_least_one_seed_gain": any(
            row["consensus"]["delta"] > 0
            for row in seeds.values()
        ),
        "astra_stack_no_score_loss": all(
            row["astra_stack"]["delta"] >= -1e-9
            for row in seeds.values()
        ),
        "astra_stack_no_output_loss": all(
            not row["astra_stack"]["lost"]
            for row in seeds.values()
        ),
        "local_dev4_no_selector_loss": not local_dev4["selector_lost"],
        "local_dev4_astra_covers_all": len(
            local_dev4["consensus_astra_solved"]
        )
        == local_dev4["outputs"],
    }
    mean_delta = float(
        np.mean(
            [row["consensus"]["delta"] for row in seeds.values()]
        )
    )
    mean_astra_delta = float(
        np.mean(
            [row["astra_stack"]["delta"] for row in seeds.values()]
        )
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "selector": "consensus_probmul",
        "rule": (
            "Use kgmon ordering when both rankers agree on top-1; otherwise "
            "use the full-probmul ordering. Both rankings come from the same "
            "decoded candidates."
        ),
        "seeds": seeds,
        "local_dev4": local_dev4,
        "summary": {
            "mean_delta_without_astra": mean_delta,
            "mean_delta_with_astra": mean_astra_delta,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Retrospective public-evaluation audit over two independent seed "
            "archives. The gate is zero-parameter but was chosen after "
            "observing selector disagreement; hidden transfer remains "
            "unproven."
        ),
    }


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
