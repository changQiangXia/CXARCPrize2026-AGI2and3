"""Audit conditional-C against fixed-q0.4 on the complete ARC2 candidate pool.

The historical A+B archive contains the primary pass and an independent ``.p2``
tail pass.  This audit treats that existing tail as a synthetic C stream to ask
three answer-free questions:

* does the 32-task routing budget select the tail tasks it claims to select;
* does conditional whole-pass selection recover an output that fixed-q0.4 rank
  fusion does not recover under the same tail-task budget;
* are any apparent wins stable across a pre-registered support-cap and quantile
  grid?

Ground truth is used only after selection, for offline scoring and diagnostics.
No Kaggle API, remote kernel, model training, or competition submission is
involved.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
CONDITIONAL_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_conditional_c"
    / "candidate_arc2_koushik_v1_conditional_c.ipynb"
)
DEFAULT_INPUT_DIR = ROOT / "input"
DEFAULT_INFERENCE_DIR = LOCAL_WORK / "full_eval_passA"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_CONDITIONAL_C_FULL_POOL_AUDIT_20261030.json"
)

QUANTILES = (
    0.30,
    0.35,
    0.40,
    0.45,
    0.50,
    0.55,
    0.60,
    0.65,
    0.70,
    0.75,
    0.80,
    1.00,
)
SUPPORT_CAPS: tuple[int | None, ...] = (1, 2, 3, 4, 8, None)
MAX_TAIL_TASKS = 32
TARGETED_OUTPUTS = (
    "b5ca7ac4_0",
    "36a08778_1",
    "8e5c0c38_1",
    "a6f40cea_0",
    "7ed72f31_0",
)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluate_full_local_candidate import (  # noqa: E402
    paired_task_bootstrap,
    score_results,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def directory_manifest_sha256(path: Path) -> tuple[str, int, int]:
    digest = hashlib.sha256()
    file_count = 0
    total_bytes = 0
    for item in sorted(candidate for candidate in path.iterdir() if candidate.is_file()):
        file_hash = sha256_file(item)
        digest.update(item.name.encode())
        digest.update(b"\0")
        digest.update(file_hash.encode())
        digest.update(b"\n")
        file_count += 1
        total_bytes += item.stat().st_size
    return digest.hexdigest(), file_count, total_bytes


def _load_module_from_path(name: str, path: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_conditional_decoder(
    notebook_path: Path = CONDITIONAL_NOTEBOOK,
) -> types.ModuleType:
    notebook = json.loads(notebook_path.read_text())
    matching = [
        "".join(cell.get("source", ""))
        for cell in notebook["cells"]
        if "".join(cell.get("source", "")).startswith(
            "%%writefile arc_decoder.py\n"
        )
    ]
    if len(matching) != 1:
        raise RuntimeError(
            f"expected one arc_decoder cell in {notebook_path}, "
            f"found {len(matching)}"
        )
    source = matching[0].split("\n", 1)[1]
    module = types.ModuleType("arc2_conditional_c_audit_decoder")
    module.__file__ = f"{notebook_path}:decoder-cell"
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


def load_archive_decoder() -> types.ModuleType:
    return _load_module_from_path(
        "arc2_historical_archive_decoder",
        LOCAL_WORK / "arc_decoder.py",
    )


def task_for_output_key(output_key: str) -> str:
    return output_key.rsplit("_", 1)[0]


def split_passes(
    decoded_results: dict[str, dict[str, dict]],
    suffix: str,
) -> tuple[
    dict[str, dict[str, dict]],
    dict[str, dict[str, dict]],
]:
    primary: dict[str, dict[str, dict]] = {}
    tail: dict[str, dict[str, dict]] = {}
    for output_key, samples in decoded_results.items():
        primary_samples = {}
        tail_samples = {}
        for sample_id, sample in samples.items():
            stem = sample_id.split(".out", 1)[0]
            if suffix in stem:
                tail_samples[sample_id] = sample
            else:
                primary_samples[sample_id] = sample
        if primary_samples:
            primary[output_key] = primary_samples
        if tail_samples:
            tail[output_key] = tail_samples
    return primary, tail


def relabel_tail_suffix(
    decoded_results: dict[str, dict[str, dict]],
    old_suffix: str,
    new_suffix: str,
) -> dict[str, dict[str, dict]]:
    relabeled: dict[str, dict[str, dict]] = {}
    for output_key, samples in decoded_results.items():
        relabeled_samples = {}
        for sample_id, sample in samples.items():
            stem = sample_id.split(".out", 1)[0]
            new_id = (
                sample_id.replace(old_suffix, new_suffix, 1)
                if old_suffix in stem
                else sample_id
            )
            if new_id in relabeled_samples:
                raise RuntimeError(f"sample-id collision after relabel: {new_id}")
            relabeled_samples[new_id] = sample
        relabeled[output_key] = relabeled_samples
    return relabeled


def merge_selected_tail(
    primary: dict[str, dict[str, dict]],
    tail: dict[str, dict[str, dict]],
    selected_tasks: Iterable[str],
) -> dict[str, dict[str, dict]]:
    selected = set(selected_tasks)
    merged = {
        output_key: dict(samples)
        for output_key, samples in primary.items()
    }
    for output_key, samples in tail.items():
        if task_for_output_key(output_key) not in selected:
            continue
        merged.setdefault(output_key, {}).update(samples)
    return merged


def ranked_with_support(
    samples: dict[str, dict],
    module: types.ModuleType,
) -> list[tuple[float, int, np.ndarray]]:
    return [
        (float(score), int(support), grid)
        for score, support, grid in module.ranked_kgmon_with_support(samples)
    ]


def select_support_capped_tail_tasks(
    decoded_results: dict[str, dict[str, dict]],
    all_tasks: Iterable[str],
    *,
    quantile: float,
    max_support: int | None,
    max_tasks: int,
    module: types.ModuleType,
) -> dict[str, Any]:
    """Mirror the candidate's answer-free task routing with an adjustable cap."""
    primary, _ = split_passes(decoded_results, ".p3")
    ranked = {
        output_key: ranked_with_support(samples, module)
        for output_key, samples in primary.items()
    }
    confidences = [items[0][0] for items in ranked.values() if items]
    threshold = (
        float(np.quantile(confidences, quantile))
        if confidences
        else float("-inf")
    )
    support_limit = float("inf") if max_support is None else max_support

    covered_tasks = {task_for_output_key(key) for key in ranked}
    task_scores: dict[str, float] = {}
    eligible_outputs = []
    for output_key, items in ranked.items():
        if not items:
            continue
        score, support, _ = items[0]
        if support > support_limit:
            continue
        eligible_outputs.append(output_key)
        task = task_for_output_key(output_key)
        task_scores[task] = min(task_scores.get(task, float("inf")), score)

    uncovered_tasks = sorted(set(all_tasks) - covered_tasks)
    for task in uncovered_tasks:
        task_scores[task] = float("-inf")

    ranked_tasks = sorted(
        (
            (score, task)
            for task, score in task_scores.items()
            if score <= threshold
        ),
        key=lambda item: (item[0], item[1]),
    )
    selected_tasks = [task for _, task in ranked_tasks[:max_tasks]]
    omitted_tasks = [task for _, task in ranked_tasks[max_tasks:]]
    eligible_tasks = {task_for_output_key(key) for key in eligible_outputs}
    task_rankings = [
        {
            "rank": rank,
            "task": task,
            "score": score if np.isfinite(score) else None,
            "uncovered": task in uncovered_tasks,
        }
        for rank, (score, task) in enumerate(ranked_tasks, start=1)
    ]
    return {
        "quantile": quantile,
        "max_support": max_support,
        "max_tasks": max_tasks,
        "threshold": threshold,
        "eligible_output_count": len(eligible_outputs),
        "eligible_task_count": len(eligible_tasks),
        "eligible_tasks": sorted(eligible_tasks),
        "ranked_eligible_task_count": len(ranked_tasks),
        "selected_tasks": selected_tasks,
        "omitted_eligible_tasks": omitted_tasks,
        "cap_truncated": len(ranked_tasks) > max_tasks,
        "uncovered_tasks": uncovered_tasks,
        "uncovered_selected_tasks": [
            task for task in selected_tasks if task in uncovered_tasks
        ],
        "task_rankings": task_rankings,
    }


def _append_unique_grid(
    chosen: list[np.ndarray],
    solution: np.ndarray,
    limit: int,
) -> list[np.ndarray]:
    if any(np.array_equal(existing, solution) for existing in chosen):
        return chosen
    if len(chosen) < limit:
        return chosen + [solution]
    return chosen


def select_conditional_whole_pass(
    decoded_results: dict[str, dict[str, dict]],
    selected_tasks: Iterable[str],
    *,
    quantile: float,
    max_support: int | None,
    module: types.ModuleType,
    n_guesses: int = 2,
) -> tuple[dict[str, list[np.ndarray]], list[str]]:
    """Apply whole-pass switching with an explicit support cap and task budget."""
    selected_task_set = set(selected_tasks)
    primary, tail = split_passes(decoded_results, ".p3")
    primary_ranked = {
        output_key: ranked_with_support(samples, module)
        for output_key, samples in primary.items()
    }
    tail_ranked = {
        output_key: ranked_with_support(samples, module)
        for output_key, samples in tail.items()
        if task_for_output_key(output_key) in selected_task_set
    }
    confidences = [
        items[0][0]
        for items in primary_ranked.values()
        if items
    ]
    threshold = (
        float(np.quantile(confidences, quantile))
        if confidences
        else float("-inf")
    )
    support_limit = float("inf") if max_support is None else max_support

    selected: dict[str, list[np.ndarray]] = {}
    alternates = []
    for output_key in sorted(set(primary_ranked) | set(tail_ranked)):
        base = primary_ranked.get(output_key, [])
        alternate = tail_ranked.get(output_key, [])
        use_alternate = bool(
            alternate
            and (
                not base
                or (
                    base[0][0] <= threshold
                    and base[0][1] <= support_limit
                    and alternate[0][0] > base[0][0]
                )
            )
        )
        chosen_ranked = alternate if use_alternate else base
        fallback_ranked = base if use_alternate else alternate
        chosen = [
            grid
            for _, _, grid in chosen_ranked[:n_guesses]
        ]
        if len(chosen) < n_guesses:
            for _, _, grid in fallback_ranked:
                chosen = _append_unique_grid(chosen, grid, n_guesses)
                if len(chosen) == n_guesses:
                    break
        selected[output_key] = chosen
        if use_alternate:
            alternates.append(output_key)
    return selected, alternates


def selection_signature(
    selection: dict[str, list[np.ndarray]],
) -> dict[str, str]:
    result = {}
    for output_key, grids in selection.items():
        payload = [np.asarray(grid).tolist() for grid in grids]
        result[output_key] = hashlib.sha256(
            json.dumps(payload, separators=(",", ":")).encode()
        ).hexdigest()
    return result


def selection_differences(
    left: dict[str, list[np.ndarray]],
    right: dict[str, list[np.ndarray]],
) -> list[str]:
    left_signature = selection_signature(left)
    right_signature = selection_signature(right)
    return sorted(
        output_key
        for output_key in set(left_signature) | set(right_signature)
        if left_signature.get(output_key) != right_signature.get(output_key)
    )


def selected_grid_contains_truth(
    selected: dict[str, list[np.ndarray]],
    output_key: str,
    truth: np.ndarray,
) -> bool:
    return any(
        np.array_equal(grid, truth)
        for grid in selected.get(output_key, [])[:2]
    )


def truth_rank(
    ranked: list[tuple[float, int, np.ndarray]],
    truth: np.ndarray,
) -> dict[str, Any] | None:
    for rank, (score, support, grid) in enumerate(ranked, start=1):
        if np.array_equal(grid, truth):
            return {
                "rank": rank,
                "kgmon": score,
                "support": support,
            }
    return None


def summarize_selection(
    selection: dict[str, list[np.ndarray]],
    solutions: dict[str, list[list[list[int]]]],
) -> dict[str, Any]:
    result = score_results(selection, solutions)
    return {
        "percentage": result["percentage"],
        "task_units": result["task_units"],
        "solved_outputs": result["solved_outputs"],
        "solved_output_count": len(result["solved_outputs"]),
        "solved_tasks": result["solved_tasks"],
        "partially_solved_tasks": result["partially_solved_tasks"],
        "selected_output_count": len(selection),
        "_task_scores": result["task_scores"],
    }


def comparison_summary(
    treatment: dict[str, Any],
    control: dict[str, Any],
    *,
    bootstrap_iterations: int,
) -> dict[str, Any]:
    treatment_set = set(treatment["solved_outputs"])
    control_set = set(control["solved_outputs"])
    return {
        "delta_task_units": (
            treatment["task_units"] - control["task_units"]
        ),
        "delta_points": treatment["percentage"] - control["percentage"],
        "gained": sorted(treatment_set - control_set),
        "lost": sorted(control_set - treatment_set),
        "solved_output_sets_equal": treatment_set == control_set,
        "bootstrap": paired_task_bootstrap(
            control["_task_scores"],
            treatment["_task_scores"],
            iterations=bootstrap_iterations,
        ),
    }


def public_summary(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in summary.items()
        if not key.startswith("_")
    }


def _load_archive(
    decoder: types.ModuleType,
    inference_dir: Path,
) -> dict[str, dict[str, dict]]:
    instance = decoder.ArcDecoder(None, 2)
    instance.load_decoded_results(str(inference_dir))
    return instance.decoded_results


def _run_fixed_q04(
    module: types.ModuleType,
    decoded_results: dict[str, dict[str, dict]],
    selected_tasks: Iterable[str],
) -> dict[str, list[np.ndarray]]:
    primary, tail = split_passes(decoded_results, ".p2")
    decoder = module.ArcDecoder(None, 2)
    decoder.decoded_results = merge_selected_tail(
        primary,
        tail,
        selected_tasks,
    )
    return decoder.run_rank_fusion_selection_algo(quantile=0.4)


def _truth_by_output(
    solutions: dict[str, list[list[list[int]]]],
) -> dict[str, np.ndarray]:
    return {
        f"{task}_{index}": np.asarray(expected)
        for task, outputs in solutions.items()
        for index, expected in enumerate(outputs)
    }


def build_report(
    *,
    input_dir: Path,
    inference_dir: Path,
    notebook_path: Path,
    bootstrap_iterations: int,
) -> dict[str, Any]:
    challenges = json.loads(
        (input_dir / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text()
    )
    all_tasks = sorted(challenges)
    conditional_decoder = load_conditional_decoder(notebook_path)
    archive_decoder = load_archive_decoder()

    original_decoded = _load_archive(conditional_decoder, inference_dir)
    p3_decoded = relabel_tail_suffix(
        original_decoded,
        ".p2",
        ".p3",
    )
    primary_p3, tail_p3 = split_passes(p3_decoded, ".p3")
    primary_p2, tail_p2 = split_passes(original_decoded, ".p2")
    if set(primary_p3) != set(primary_p2):
        raise RuntimeError("primary output sets differ after suffix relabel")

    primary_selection = {
        output_key: conditional_decoder.score_kgmon(samples)
        for output_key, samples in primary_p3.items()
    }
    primary_summary = summarize_selection(primary_selection, solutions)

    production_routing = conditional_decoder.select_low_support_tail_tasks(
        p3_decoded,
        all_tasks,
        quantile=0.4,
        max_support=3,
        max_tasks=MAX_TAIL_TASKS,
    )
    routing = select_support_capped_tail_tasks(
        p3_decoded,
        all_tasks,
        quantile=0.4,
        max_support=3,
        max_tasks=MAX_TAIL_TASKS,
        module=conditional_decoder,
    )
    if routing["selected_tasks"] != production_routing["tasks"]:
        raise RuntimeError(
            "support-capped audit routing does not match candidate routing"
        )
    if not np.isclose(routing["threshold"], production_routing["threshold"]):
        raise RuntimeError(
            "support-capped audit threshold does not match candidate threshold"
        )

    selected_tasks = routing["selected_tasks"]
    conditional_selection, switched_outputs = select_conditional_whole_pass(
        p3_decoded,
        selected_tasks,
        quantile=0.4,
        max_support=3,
        module=conditional_decoder,
    )
    candidate_decoder = conditional_decoder.ArcDecoder(None, 2)
    candidate_decoder.decoded_results = merge_selected_tail(
        primary_p3,
        tail_p3,
        selected_tasks,
    )
    candidate_selection = (
        candidate_decoder.run_gated_pass_selection_algo(quantile=0.4)
    )
    if selection_differences(conditional_selection, candidate_selection):
        raise RuntimeError(
            "parameterized audit selector differs from candidate selector"
        )

    fixed_equal_budget = _run_fixed_q04(
        archive_decoder,
        original_decoded,
        selected_tasks,
    )
    fixed_all_available = _run_fixed_q04(
        archive_decoder,
        original_decoded,
        all_tasks,
    )
    conditional_summary = summarize_selection(
        conditional_selection,
        solutions,
    )
    fixed_equal_summary = summarize_selection(
        fixed_equal_budget,
        solutions,
    )
    fixed_all_summary = summarize_selection(
        fixed_all_available,
        solutions,
    )

    fixed_set = set(fixed_equal_summary["solved_outputs"])
    conditional_set = set(conditional_summary["solved_outputs"])
    default_decision = (
        "shadow_only_no_unique_gain"
        if fixed_set == conditional_set
        else (
            "candidate_unique_gain"
            if conditional_set - fixed_set and not fixed_set - conditional_set
            else "candidate_mixed_or_regressive"
        )
    )

    truth = _truth_by_output(solutions)
    primary_ranked = {
        output_key: ranked_with_support(samples, conditional_decoder)
        for output_key, samples in primary_p3.items()
    }
    tail_ranked = {
        output_key: ranked_with_support(samples, conditional_decoder)
        for output_key, samples in tail_p3.items()
    }
    changed_outputs = []
    changed_keys = sorted(
        set(selection_differences(primary_selection, conditional_selection))
        | set(selection_differences(fixed_equal_budget, conditional_selection))
        | set(selection_differences(primary_selection, fixed_equal_budget))
    )
    for output_key in changed_keys:
        primary_items = primary_ranked.get(output_key, [])
        tail_items = tail_ranked.get(output_key, [])
        changed_outputs.append(
            {
                "output_key": output_key,
                "task": task_for_output_key(output_key),
                "task_selected_for_tail": (
                    task_for_output_key(output_key) in selected_tasks
                ),
                "primary_top1": (
                    {
                        "kgmon": primary_items[0][0],
                        "support": primary_items[0][1],
                    }
                    if primary_items
                    else None
                ),
                "tail_top1": (
                    {
                        "kgmon": tail_items[0][0],
                        "support": tail_items[0][1],
                    }
                    if tail_items
                    else None
                ),
                "truth_rank_primary": truth_rank(
                    primary_items,
                    truth[output_key],
                ),
                "truth_rank_tail": truth_rank(
                    tail_items,
                    truth[output_key],
                ),
                "solved": {
                    "primary": selected_grid_contains_truth(
                        primary_selection,
                        output_key,
                        truth[output_key],
                    ),
                    "fixed_q0.4_equal_budget": selected_grid_contains_truth(
                        fixed_equal_budget,
                        output_key,
                        truth[output_key],
                    ),
                    "conditional_c": selected_grid_contains_truth(
                        conditional_selection,
                        output_key,
                        truth[output_key],
                    ),
                },
            }
        )

    pareto_rows = []
    primary_set = set(primary_summary["solved_outputs"])
    target_tasks = {
        task_for_output_key(output_key): output_key
        for output_key in TARGETED_OUTPUTS
    }
    for max_support in SUPPORT_CAPS:
        for quantile in QUANTILES:
            row_routing = select_support_capped_tail_tasks(
                p3_decoded,
                all_tasks,
                quantile=quantile,
                max_support=max_support,
                max_tasks=MAX_TAIL_TASKS,
                module=conditional_decoder,
            )
            selection, row_switches = select_conditional_whole_pass(
                p3_decoded,
                row_routing["selected_tasks"],
                quantile=quantile,
                max_support=max_support,
                module=conditional_decoder,
            )
            summary = summarize_selection(selection, solutions)
            solved_set = set(summary["solved_outputs"])
            pareto_rows.append(
                {
                    "quantile": quantile,
                    "max_support": max_support,
                    "threshold": row_routing["threshold"],
                    "selected_task_count": len(
                        row_routing["selected_tasks"]
                    ),
                    "selected_task_sha256": hashlib.sha256(
                        "\n".join(
                            row_routing["selected_tasks"]
                        ).encode()
                    ).hexdigest(),
                    "ranked_eligible_task_count": row_routing[
                        "ranked_eligible_task_count"
                    ],
                    "cap_truncated": row_routing["cap_truncated"],
                    "switched_output_count": len(row_switches),
                    "score": summary["percentage"],
                    "solved_output_count": summary["solved_output_count"],
                    "gained_vs_primary": sorted(solved_set - primary_set),
                    "lost_vs_primary": sorted(primary_set - solved_set),
                    "unique_vs_fixed_q0.4_equal_budget": sorted(
                        solved_set - fixed_set
                    ),
                    "missing_vs_fixed_q0.4_equal_budget": sorted(
                        fixed_set - solved_set
                    ),
                    "same_solved_set_as_fixed_q0.4": solved_set == fixed_set,
                    "targeted_outputs_selected": {
                        task: task in row_routing["selected_tasks"]
                        for task in target_tasks
                    },
                }
            )

    compact_pareto = []
    for row in pareto_rows:
        compact_pareto.append(
            {
                key: value
                for key, value in row.items()
                if key
                not in {
                    "gained_vs_primary",
                    "lost_vs_primary",
                    "unique_vs_fixed_q0.4_equal_budget",
                    "missing_vs_fixed_q0.4_equal_budget",
                }
            }
        )

    target_diagnostics = {}
    for output_key in TARGETED_OUTPUTS:
        task = task_for_output_key(output_key)
        rank_rows = [
            row for row in routing["task_rankings"] if row["task"] == task
        ]
        task_rank = rank_rows[0] if rank_rows else None
        primary_items = primary_ranked.get(output_key, [])
        tail_items = tail_ranked.get(output_key, [])
        target_diagnostics[output_key] = {
            "task": task,
            "task_selected_for_tail": task in selected_tasks,
            "task_rank": task_rank,
            "primary_confidence_margin_above_threshold": (
                primary_items[0][0] - routing["threshold"]
                if primary_items
                else None
            ),
            "primary_top1": (
                {
                    "kgmon": primary_items[0][0],
                    "support": primary_items[0][1],
                }
                if primary_items
                else None
            ),
            "tail_top1": (
                {
                    "kgmon": tail_items[0][0],
                    "support": tail_items[0][1],
                }
                if tail_items
                else None
            ),
            "truth_rank_primary": truth_rank(
                primary_items,
                truth[output_key],
            ),
            "truth_rank_tail": truth_rank(
                tail_items,
                truth[output_key],
            ),
            "solved": {
                "primary": selected_grid_contains_truth(
                    primary_selection,
                    output_key,
                    truth[output_key],
                ),
                "fixed_q0.4_equal_budget": selected_grid_contains_truth(
                    fixed_equal_budget,
                    output_key,
                    truth[output_key],
                ),
                "conditional_c": selected_grid_contains_truth(
                    conditional_selection,
                    output_key,
                    truth[output_key],
                ),
            },
        }

    notebook_sha = sha256_file(notebook_path)
    archive_sha, archive_file_count, archive_bytes = (
        directory_manifest_sha256(inference_dir)
    )
    reports = {
        "primary": primary_summary,
        "fixed_q0.4_equal_budget": fixed_equal_summary,
        "fixed_q0.4_all_available_tail": fixed_all_summary,
        "conditional_c_q0.4_cap3": conditional_summary,
    }
    public_reports = {
        name: public_summary(summary)
        for name, summary in reports.items()
    }
    comparisons = {
        "conditional_vs_primary": comparison_summary(
            conditional_summary,
            primary_summary,
            bootstrap_iterations=bootstrap_iterations,
        ),
        "fixed_equal_vs_primary": comparison_summary(
            fixed_equal_summary,
            primary_summary,
            bootstrap_iterations=bootstrap_iterations,
        ),
        "conditional_vs_fixed_equal": comparison_summary(
            conditional_summary,
            fixed_equal_summary,
            bootstrap_iterations=bootstrap_iterations,
        ),
        "fixed_all_vs_fixed_equal": comparison_summary(
            fixed_all_summary,
            fixed_equal_summary,
            bootstrap_iterations=bootstrap_iterations,
        ),
    }

    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "hypothesis_id": "H_CONDITIONAL_C_FULLPOOL",
        "method": {
            "description": (
                "Replay the historical independent .p2 tail as a synthetic "
                ".p3 C stream, enforce the same 32-task tail budget, and "
                "compare whole-pass switching with fixed-q0.4 rank fusion."
            ),
            "primary_confidence_quantile": 0.4,
            "support_cap": 3,
            "max_tail_tasks": MAX_TAIL_TASKS,
            "n_guesses": 2,
            "fixed_rank_fusion_quantile": 0.4,
            "quantile_grid": list(QUANTILES),
            "support_cap_grid": list(SUPPORT_CAPS),
            "labels_used_for_selection": False,
            "labels_used_only_for_offline_scoring": True,
            "bootstrap_iterations": bootstrap_iterations,
        },
        "inputs": {
            "inference_dir": str(inference_dir.resolve()),
            "archive_manifest_sha256": archive_sha,
            "archive_file_count": archive_file_count,
            "archive_bytes": archive_bytes,
            "conditional_notebook": str(notebook_path.resolve()),
            "conditional_notebook_sha256": notebook_sha,
            "challenges_sha256": sha256_file(
                input_dir / "arc-agi_evaluation_challenges.json"
            ),
            "solutions_sha256": sha256_file(
                input_dir / "arc-agi_evaluation_solutions.json"
            ),
        },
        "coverage": {
            "task_count": len(challenges),
            "test_output_count": sum(
                len(task["test"]) for task in challenges.values()
            ),
            "candidate_output_count": len(p3_decoded),
            "primary_output_count": len(primary_p3),
            "tail_output_count": len(tail_p3),
            "missing_candidate_outputs": sorted(
                {
                    f"{task}_{index}"
                    for task, task_data in challenges.items()
                    for index in range(len(task_data["test"]))
                }
                - set(p3_decoded)
            ),
        },
        "default_routing": routing,
        "default_results": public_reports,
        "comparisons": comparisons,
        "default_switched_outputs": switched_outputs,
        "targeted_output_diagnostics": target_diagnostics,
        "changed_output_diagnostics": changed_outputs,
        "cap_quantile_pareto": pareto_rows,
        "cap_quantile_pareto_compact": compact_pareto,
        "decision": {
            "status": default_decision,
            "fixed_equal_budget_score": fixed_equal_summary["percentage"],
            "conditional_score": conditional_summary["percentage"],
            "conditional_unique_gains": sorted(
                conditional_set - fixed_set
            ),
            "conditional_unique_losses": sorted(
                fixed_set - conditional_set
            ),
            "promotion_authorized": False,
            "remote_dev_authorized": False,
            "scoring_authorized": False,
            "interpretation": (
                "No remote action is authorized. A shadow-only result means "
                "the synthetic C replay has no solved-output advantage over "
                "fixed-q0.4 under the same 32-task tail budget."
                if default_decision == "shadow_only_no_unique_gain"
                else "Audit result requires review; no remote action is authorized."
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
    )
    parser.add_argument(
        "--inference-dir",
        type=Path,
        default=DEFAULT_INFERENCE_DIR,
    )
    parser.add_argument(
        "--notebook",
        type=Path,
        default=CONDITIONAL_NOTEBOOK,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
    )
    parser.add_argument(
        "--bootstrap-iterations",
        type=int,
        default=20_000,
    )
    args = parser.parse_args()

    report = build_report(
        input_dir=args.input_dir,
        inference_dir=args.inference_dir,
        notebook_path=args.notebook,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    conditional = report["default_results"]["conditional_c_q0.4_cap3"]
    fixed = report["default_results"]["fixed_q0.4_equal_budget"]
    print(
        f"primary={report['default_results']['primary']['percentage']:.4f}% "
        f"fixed={fixed['percentage']:.4f}% "
        f"conditional={conditional['percentage']:.4f}% "
        f"unique_gains={report['decision']['conditional_unique_gains']} "
        f"unique_losses={report['decision']['conditional_unique_losses']} "
        f"status={report['decision']['status']}"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
