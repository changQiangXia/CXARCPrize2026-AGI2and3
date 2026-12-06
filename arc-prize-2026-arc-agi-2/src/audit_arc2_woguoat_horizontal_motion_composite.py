"""CPU-only audit of a framed-object motion expert on the 31.94 control."""

from __future__ import annotations

import json
import sys
import types
from copy import deepcopy
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from arc_loader import ArcDataset  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    attempts_from_submission,
    output_weights,
    paired_bootstrap,
    score_outputs,
)
from src.arc2_horizontal_motion_expert import (  # noqa: E402
    Abstain,
    predict_candidates,
)


CANDIDATE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_pixel_astra"
    / "source.ipynb"
)
INFERENCE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)
ASTRA_SUBMISSION = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
    / "submission.json"
)
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_HORIZONTAL_MOTION_COMPOSITE_20261031.json"
)
STRESS_PANEL = ROOT / "research" / "woguoat_pixel_stress_panel"
STRESS_RUNS = {
    "seed1": STRESS_PANEL / "inference_outputs",
    "seed2": (
        ROOT
        / "research"
        / "woguoat_pixel_stress_seed2"
        / "inference_outputs"
    ),
    "seed3": (
        ROOT
        / "research"
        / "woguoat_lowrank_seed3"
        / "inference_outputs"
    ),
}


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def _load_candidate_decoder() -> types.ModuleType:
    notebook = json.loads(CANDIDATE_NOTEBOOK.read_text(encoding="utf-8"))
    source = _source(notebook["cells"][4])
    first, body = source.split("\n", 1)
    if first != "%%writefile arc_decoder.py":
        raise RuntimeError("unexpected candidate decoder cell")
    module = types.ModuleType("arc2_horizontal_motion_audit_decoder")
    module.__dict__["__name__"] = module.__name__
    exec(compile(body, "<candidate-decoder>", "exec"), module.__dict__)
    return module


def _score(
    submission: dict,
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    task_count: int,
) -> tuple[float, set[str]]:
    attempts = attempts_from_submission(submission)
    return score_outputs(
        {key: list(value) for key, value in attempts.items()},
        truth,
        weights,
        task_count,
    )


def _expert_overlay(
    control: dict,
    challenges: dict,
) -> tuple[dict, dict[str, dict]]:
    result = deepcopy(control)
    diagnostics: dict[str, dict] = {}
    for task_id, task in challenges.items():
        try:
            predictions = predict_candidates(task)
        except Abstain as exc:
            diagnostics[task_id] = {
                "status": "abstain",
                "reason": str(exc),
            }
            continue
        if len(predictions) != len(result[task_id]):
            diagnostics[task_id] = {
                "status": "abstain",
                "reason": "prediction count mismatch",
            }
            continue
        changed = []
        for index, prediction in enumerate(predictions):
            value = np.asarray(prediction)
            incumbent_1 = np.asarray(result[task_id][index]["attempt_1"])
            incumbent_2 = np.asarray(result[task_id][index]["attempt_2"])
            if np.array_equal(value, incumbent_1) or np.array_equal(
                value,
                incumbent_2,
            ):
                continue
            result[task_id][index]["attempt_2"] = value.tolist()
            changed.append(index)
        diagnostics[task_id] = {
            "status": "promoted" if changed else "already_present",
            "changed_outputs": changed,
        }
    return result, diagnostics


def _audit_stress_panels(
    module: types.ModuleType,
) -> dict[str, dict]:
    input_dir = STRESS_PANEL / "input"
    challenges = json.loads(
        (input_dir / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    task_count = len(solutions)
    panel_data = ArcDataset.from_file(
        input_dir / "arc-agi_evaluation_challenges.json"
    ).load_replies(input_dir / "arc-agi_evaluation_solutions.json")
    results = {}
    for label, run_dir in STRESS_RUNS.items():
        decoder = module.ArcDecoder(
            panel_data.split_multi_replies(),
            2,
        )
        decoder.load_decoded_results(str(run_dir))
        selection = decoder.run_selection_algo()
        control = panel_data.get_submission(selection)
        panel_data.complete_submission_with_fallback(selection, control)
        panel_data.assert_submission_complete(control)
        expert, diagnostics = _expert_overlay(control, challenges)
        control_score, control_solved = _score(
            control,
            truth,
            weights,
            task_count,
        )
        expert_score, expert_solved = _score(
            expert,
            truth,
            weights,
            task_count,
        )
        results[label] = {
            "control_score": control_score,
            "expert_score": expert_score,
            "delta_points": expert_score - control_score,
            "gained": sorted(expert_solved - control_solved),
            "lost": sorted(control_solved - expert_solved),
            "promoted_tasks": sorted(
                task_id
                for task_id, details in diagnostics.items()
                if details["status"] == "promoted"
            ),
        }
    return results


def audit() -> dict:
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    task_count = len(solutions)

    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    module = _load_candidate_decoder()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(INFERENCE_DIR))
    selection = decoder.run_selection_algo()
    control = data.get_submission(selection)
    data.complete_submission_with_fallback(selection, control)
    data.assert_submission_complete(control)

    expert, diagnostics = _expert_overlay(control, challenges)
    promoted = {
        task_id: details
        for task_id, details in diagnostics.items()
        if details["status"] == "promoted"
    }
    astra_control = json.loads(ASTRA_SUBMISSION.read_text(encoding="utf-8"))
    astra_plus_expert = deepcopy(expert)
    astra_grid = np.asarray(
        astra_control["0934a4d8"][0]["attempt_2"]
    )
    astra_plus_expert["0934a4d8"][0]["attempt_2"] = astra_grid.tolist()
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel = data.get_submission(pixel_selection)
    semantic_pixel_astra = deepcopy(astra_plus_expert)
    protected_task_ids = set(promoted)
    protected_task_ids.add("0934a4d8")
    for task_id in semantic_pixel_astra:
        if task_id in protected_task_ids:
            continue
        for index, output in enumerate(semantic_pixel_astra[task_id]):
            output["attempt_2"] = pixel[task_id][index]["attempt_2"]

    control_score, control_solved = _score(
        control,
        truth,
        weights,
        task_count,
    )
    expert_score, expert_solved = _score(
        expert,
        truth,
        weights,
        task_count,
    )
    combined_score, combined_solved = _score(
        astra_plus_expert,
        truth,
        weights,
        task_count,
    )
    final_score, final_solved = _score(
        semantic_pixel_astra,
        truth,
        weights,
        task_count,
    )
    expert_gained = sorted(expert_solved - control_solved)
    expert_lost = sorted(control_solved - expert_solved)
    combined_gained = sorted(combined_solved - control_solved)
    combined_lost = sorted(control_solved - combined_solved)
    final_gained = sorted(final_solved - control_solved)
    final_lost = sorted(control_solved - final_solved)
    stress = _audit_stress_panels(module)
    checks = {
        "expert_no_loss": not expert_lost,
        "expert_has_gain": bool(expert_gained),
        "combined_no_loss": not combined_lost,
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task_id][index]["attempt_1"]),
                np.asarray(expert[task_id][index]["attempt_1"]),
            )
            for task_id in challenges
            for index in range(len(control[task_id]))
        ),
        "astra_grid_correct": bool(
            np.array_equal(astra_grid, truth["0934a4d8_0"])
        ),
        "stress_seed1_gain": stress["seed1"]["delta_points"] > 0,
        "stress_seed2_gain": stress["seed2"]["delta_points"] > 0,
        "stress_seed3_gain": stress["seed3"]["delta_points"] > 0,
        "stress_total_no_loss": all(
            not row["lost"] for row in stress.values()
        ),
        "final_combined_no_loss": not final_lost,
        "final_combined_three_gains": len(final_gained) >= 3,
    }
    return {
        "schema_version": 1,
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_WOGUOAT_HORIZONTAL_MOTION_COMPOSITE",
        "control": {
            "score": control_score,
            "solved_outputs": len(control_solved),
        },
        "horizontal_motion": {
            "score": expert_score,
            "delta_points": expert_score - control_score,
            "gained": expert_gained,
            "lost": expert_lost,
            "promoted_tasks": sorted(promoted),
            "diagnostics": diagnostics,
        },
        "horizontal_motion_plus_astra": {
            "score": combined_score,
            "delta_points": combined_score - control_score,
            "gained": combined_gained,
            "lost": combined_lost,
            "bootstrap": paired_bootstrap(
                combined_solved,
                control_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        },
        "semantic_pixel_astra": {
            "score": final_score,
            "delta_points": final_score - control_score,
            "gained": final_gained,
            "lost": final_lost,
            "bootstrap": paired_bootstrap(
                final_solved,
                control_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        },
        "transformed_stress": stress,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "CPU-only public and transformed-task replay. The expert abstains "
            "unless it exactly reconstructs every demonstration. This does not "
            "authorize dev."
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
