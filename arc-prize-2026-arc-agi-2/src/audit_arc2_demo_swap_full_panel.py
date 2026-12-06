#!/usr/bin/env python3
"""Audit attempt-2-only demonstration-consistency selection on the public 172-output panel."""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Callable

import numpy as np
from scipy.stats import binomtest


DC_K = 6
ARC1_OVERLAP_TASKS = {
    "0934a4d8",
    "136b0064",
    "16b78196",
    "981571dc",
    "aa4ec2a5",
    "da515329",
    "db695cfb",
}


def grids_equal(left, right) -> bool:
    left = np.asarray(left)
    right = np.asarray(right)
    return left.shape == right.shape and np.array_equal(left, right)


def dc_value(candidate: dict, arm: str) -> float:
    values = candidate.get(f"dc_{arm}")
    if values is None:
        return math.nan
    array = np.asarray(values, dtype=float)
    return float(np.nanmean(array)) if np.isfinite(array).any() else math.nan


def dc_order(entry: dict, arm: str) -> list[int]:
    candidates = entry["candidates"]
    indices = list(range(min(DC_K, len(candidates))))
    return sorted(
        indices,
        key=lambda index: (
            not math.isfinite(dc_value(candidates[index], arm)),
            dc_value(candidates[index], arm)
            if math.isfinite(dc_value(candidates[index], arm))
            else 0.0,
            index,
        ),
    )


def fusion_order(entry: dict) -> list[int]:
    candidates = entry["candidates"]
    indices = list(range(min(DC_K, len(candidates))))
    orders = [dc_order(entry, "ttt"), dc_order(entry, "base")]
    mean_ranks = {
        index: float(np.mean([order.index(index) for order in orders]))
        for index in indices
    }
    return sorted(indices, key=lambda index: (mean_ranks[index], index))


def borda_order(entry: dict, arm: str) -> list[int]:
    candidates = entry["candidates"]
    if not entry.get("dc_scored") or len(candidates) < 3:
        return list(range(len(candidates)))
    top = list(range(min(DC_K, len(candidates))))
    dc_rank = {index: rank for rank, index in enumerate(dc_order(entry, arm))}
    return sorted(top, key=lambda index: (index + dc_rank[index], index)) + list(
        range(len(top), len(candidates))
    )


def fixed_borda_order(entry: dict, arm: str) -> list[int]:
    candidates = entry["candidates"]
    if len(candidates) < 2:
        return list(range(len(candidates)))
    order = borda_order(entry, arm)
    challenger = next(
        (
            index
            for index in order
            if index != 0
            and not grids_equal(candidates[index]["grid"], candidates[0]["grid"])
        ),
        1,
    )
    return [0, challenger]


def fixed_dc_order(entry: dict, order_fn: Callable[[dict], list[int]]) -> list[int]:
    candidates = entry["candidates"]
    if len(candidates) < 2:
        return list(range(len(candidates)))
    order = order_fn(entry)
    challenger = next(
        (
            index
            for index in order
            if index != 0
            and not grids_equal(candidates[index]["grid"], candidates[0]["grid"])
        ),
        1,
    )
    return [0, challenger]


POLICIES: dict[str, Callable[[dict], list[int]]] = {
    "S0": lambda entry: list(range(len(entry["candidates"]))),
    "S1_ttt": lambda entry: borda_order(entry, "ttt"),
    "S1_base": lambda entry: borda_order(entry, "base"),
    "DC_ttt_only": lambda entry: dc_order(entry, "ttt"),
    "DC_base_only": lambda entry: dc_order(entry, "base"),
    "fixed_S0_attempt1_DC_ttt_attempt2": lambda entry: fixed_dc_order(
        entry, lambda value: dc_order(value, "ttt")
    ),
    "fixed_S0_attempt1_DC_base_attempt2": lambda entry: fixed_dc_order(
        entry, lambda value: dc_order(value, "base")
    ),
    "fixed_S0_attempt1_DC_fusion_attempt2": lambda entry: fixed_dc_order(
        entry, fusion_order
    ),
    "fixed_S0_attempt1_Borda_ttt_attempt2": lambda entry: fixed_borda_order(
        entry, "ttt"
    ),
}


def load_outputs(root: Path) -> dict[str, dict]:
    outputs: dict[str, dict] = {}
    for path in sorted(root.glob("*.json")):
        payload = json.loads(path.read_text())
        for key, entry in payload["outputs"].items():
            if key in outputs:
                raise ValueError(f"duplicate output key: {key}")
            outputs[key] = entry
    return outputs


def evaluate_policy(
    outputs: dict[str, dict],
    solutions: dict[str, list],
    policy: Callable[[dict], list[int]],
    included_tasks: set[str],
    bootstrap_samples: int,
    seed: int,
) -> dict:
    hits: dict[str, bool] = {}
    choices: dict[str, list[int]] = {}
    for key, entry in outputs.items():
        task, output_index = key.rsplit("_", 1)
        truth = solutions[task][int(output_index)]
        order = policy(entry)
        chosen = order[:2]
        hits[key] = any(
            grids_equal(entry["candidates"][index]["grid"], truth) for index in chosen
        )
        choices[key] = chosen

    task_outputs = {task: len(values) for task, values in solutions.items()}
    tasks = sorted(included_tasks)

    def task_score(selector_hits: dict[str, bool], task: str) -> float:
        count = sum(
            selector_hits.get(f"{task}_{index}", False)
            for index in range(task_outputs[task])
        )
        return count / task_outputs[task]

    control_hits: dict[str, bool] = {}
    for key, entry in outputs.items():
        task, output_index = key.rsplit("_", 1)
        truth = solutions[task][int(output_index)]
        control_hits[key] = any(
            grids_equal(candidate["grid"], truth) for candidate in entry["candidates"][:2]
        )

    deltas = np.asarray(
        [task_score(hits, task) - task_score(control_hits, task) for task in tasks],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    bootstrap = (
        deltas[
            rng.integers(0, len(deltas), size=(bootstrap_samples, len(deltas)))
        ].mean(axis=1)
        * len(deltas)
    )

    included_keys = [
        key for key in sorted(outputs) if key.rsplit("_", 1)[0] in included_tasks
    ]
    wins = [key for key in included_keys if hits[key] and not control_hits[key]]
    losses = [key for key in included_keys if control_hits[key] and not hits[key]]
    changed_attempt2 = []
    changed_attempt1 = []
    correct_replacements = []
    for key in included_keys:
        entry = outputs[key]
        chosen = choices[key]
        baseline_second = 1 if len(entry["candidates"]) > 1 else None
        second = chosen[1] if len(chosen) > 1 else None
        if second != baseline_second:
            changed_attempt2.append(key)
            if hits[key] and not control_hits[key]:
                correct_replacements.append(key)
        if entry["candidates"] and chosen and chosen[0] != 0:
            changed_attempt1.append(key)

    discordant = len(wins) + len(losses)
    p_value = (
        float(
            binomtest(
                len(wins), discordant, p=0.5, alternative="greater"
            ).pvalue
        )
        if discordant
        else 1.0
    )
    control_score = sum(task_score(control_hits, task) for task in tasks)
    policy_score = sum(task_score(hits, task) for task in tasks)
    return {
        "tasks": len(tasks),
        "outputs": len(included_keys),
        "control_score": control_score,
        "score": policy_score,
        "delta_points": policy_score - control_score,
        "task_bootstrap_95pct": [
            float(np.quantile(bootstrap, 0.025)),
            float(np.quantile(bootstrap, 0.975)),
        ],
        "wins": wins,
        "losses": losses,
        "one_sided_exact_sign_p": p_value,
        "changed_attempt2": len(changed_attempt2),
        "changed_attempt1": len(changed_attempt1),
        "replacement_precision": (
            len(correct_replacements) / len(changed_attempt2)
            if changed_attempt2
            else 0.0
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--instrumented-root", required=True)
    parser.add_argument("--solutions", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--bootstrap-samples", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    outputs = load_outputs(Path(args.instrumented_root))
    solutions = json.loads(Path(args.solutions).read_text())
    all_tasks = {key.rsplit("_", 1)[0] for key in outputs}
    non_overlap_tasks = all_tasks - ARC1_OVERLAP_TASKS

    results = {}
    for name, policy in POLICIES.items():
        results[name] = {
            "all_tasks": evaluate_policy(
                outputs,
                solutions,
                policy,
                all_tasks,
                args.bootstrap_samples,
                args.seed,
            ),
            "arc1_overlap_excluded": evaluate_policy(
                outputs,
                solutions,
                policy,
                non_overlap_tasks,
                args.bootstrap_samples,
                args.seed,
            ),
        }

    primary = results["fixed_S0_attempt1_DC_ttt_attempt2"]["all_tasks"]
    primary_passes = (
        primary["delta_points"] >= 1.0
        and len(primary["wins"]) >= 1
        and not primary["losses"]
        and primary["one_sided_exact_sign_p"] < 0.5
        and primary["task_bootstrap_95pct"][0] >= 0
    )
    report = {
        "schema_version": 1,
        "experiment_id": "ARC2_DEMO_SWAP_ATTEMPT2_172",
        "instrumented_root": str(Path(args.instrumented_root).resolve()),
        "solutions": str(Path(args.solutions).resolve()),
        "primary_arm": "fixed_S0_attempt1_DC_ttt_attempt2",
        "decision": "promote" if primary_passes else "kill_demo_consistency",
        "results": results,
        "claim_boundary": "Public evaluation replay only; labels were used after selector definitions were frozen.",
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
