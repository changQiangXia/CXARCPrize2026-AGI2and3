"""Audit confident-slot diversity from the eight-task global-SFT pilot."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(
    0,
    str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"),
)

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402
from src.run_arc2_holdout_sft_panel import (  # noqa: E402
    _diversity_merge,
    _score,
)


RUN_ROOT = ROOT / "research" / "arc2_nabidnur_sft_panel"
OUTPUT = ROOT / "research" / "ARC2_NABIDNUR_SFT_NOVELTY_PANEL_20261101.json"


def _decode(root: Path, tasks: list[str]):
    from arc_loader import ArcDataset

    panel.WORK = RUN_ROOT / "work"
    panel.TASKS = tuple(tasks)
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    )
    data.load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(tasks, keep_flags=True)
    module = panel._decoder_module()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(root))
    keys = set(data.split_multi_replies().keys)
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in keys
    }
    selected = decoder.run_selection_algo()
    return data, module, decoder, selected, data.get_submission(selected)


def audit() -> dict[str, Any]:
    tasks = list(panel.TASKS)
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = {task: solutions[task] for task in tasks}
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, grids in solutions.items()
        for index, grid in enumerate(grids)
    }
    _, _, control_decoder, _, control = _decode(
        ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work" / "full_eval_passA",
        tasks,
    )
    _, _, treatment_decoder, _, treatment = _decode(
        RUN_ROOT / "inference_outputs",
        tasks,
    )
    diversity, changes = _diversity_merge(
        control,
        control_decoder,
        treatment_decoder,
    )
    control_score, control_solved = _score(control, truth, solutions)
    treatment_score, treatment_solved = _score(treatment, truth, solutions)
    diversity_score, diversity_solved = _score(diversity, truth, solutions)
    oracle = {}
    for key, target in truth.items():
        control_pool = control_decoder.decoded_results.get(key, {})
        treatment_pool = treatment_decoder.decoded_results.get(key, {})
        control_has = any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in control_pool.values()
        )
        treatment_has = any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in treatment_pool.values()
        )
        oracle[key] = {
            "control": control_has,
            "treatment": treatment_has,
            "newly_covered": treatment_has and not control_has,
            "lost": control_has and not treatment_has,
        }
    checks = {
        "zero_losses": not (control_solved - diversity_solved),
        "net_new_output": bool(diversity_solved - control_solved),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(diversity[task][index]["attempt_1"]),
            )
            for task in tasks
            for index in range(len(control[task]))
        ),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_NABIDNUR_SFT_NOVELTY_PANEL",
        "tasks": tasks,
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "treatment": {
            "score": treatment_score,
            "delta_points": treatment_score - control_score,
            "gained": sorted(treatment_solved - control_solved),
            "lost": sorted(control_solved - treatment_solved),
        },
        "confident_novelty_diversity": {
            "score": diversity_score,
            "delta_points": diversity_score - control_score,
            "gained": sorted(diversity_solved - control_solved),
            "lost": sorted(control_solved - diversity_solved),
            "changes": changes,
            "rule": (
                "control top-1 must appear in at least 75% of view files; "
                "attempt_2 receives the highest-ranked adapter grid absent "
                "from the entire control pool with a compatible shape"
            ),
        },
        "oracle": oracle,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "eligible_for_independent_confirmation"
            if all(checks.values())
            else "reject_or_shadow_only"
        ),
        "claim_boundary": (
            "Exploratory eight-task post-hoc selector audit. Labels score "
            "frozen outputs only; this result cannot confirm hidden transfer."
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
