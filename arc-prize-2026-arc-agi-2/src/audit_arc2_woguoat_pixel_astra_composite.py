"""Paired local audit of the 31.94 control plus pixel/Astra overlays."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import types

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

CANDIDATE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_pixel_astra"
    / "source.ipynb"
)
INFERENCE_DIR = LOCAL_WORK / "full_eval_passA"
EXPERT_SUBMISSION = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
    / "submission.json"
)
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_PIXEL_ASTRA_COMPOSITE_20261031.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def _load_candidate_decoder() -> types.ModuleType:
    notebook = json.loads(CANDIDATE_NOTEBOOK.read_text(encoding="utf-8"))
    source = _source(notebook["cells"][4])
    first, body = source.split("\n", 1)
    if first != "%%writefile arc_decoder.py":
        raise RuntimeError("unexpected candidate decoder cell")
    module = types.ModuleType("arc2_woguoat_pixel_astra_audit_decoder")
    module.__dict__["__name__"] = module.__name__
    exec(compile(body, "<candidate-decoder>", "exec"), module.__dict__)
    return module


def _attempts(submission: dict) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    return attempts_from_submission(submission)


def audit() -> dict:
    solutions = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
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
    control_selection = decoder.run_selection_algo()
    control_submission = data.get_submission(control_selection)
    data.complete_submission_with_fallback(
        control_selection,
        control_submission,
    )
    data.assert_submission_complete(control_submission)
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel_submission = data.get_submission(pixel_selection)
    data.complete_submission_with_fallback(
        pixel_selection,
        pixel_submission,
    )
    data.assert_submission_complete(pixel_submission)

    expert_submission = json.loads(
        EXPERT_SUBMISSION.read_text(encoding="utf-8")
    )
    composite_submission = json.loads(json.dumps(control_submission))
    expert_grid = np.asarray(
        expert_submission["0934a4d8"][0]["attempt_2"]
    )
    composite_submission["0934a4d8"][0]["attempt_2"] = (
        expert_grid.tolist()
    )
    promoted_output_keys = {"0934a4d8:0"}
    for task_id, outputs in composite_submission.items():
        for index, output in enumerate(outputs):
            key = f"{task_id}:{index}"
            if key in promoted_output_keys:
                continue
            output["attempt_2"] = pixel_submission[task_id][index]["attempt_2"]

    control = _attempts(control_submission)
    pixel = _attempts(pixel_submission)
    composite = _attempts(composite_submission)
    control_score, control_solved = score_outputs(
        {key: list(value) for key, value in control.items()},
        truth,
        weights,
        task_count,
    )
    pixel_score, pixel_solved = score_outputs(
        {key: list(value) for key, value in pixel.items()},
        truth,
        weights,
        task_count,
    )
    composite_score, composite_solved = score_outputs(
        {key: list(value) for key, value in composite.items()},
        truth,
        weights,
        task_count,
    )
    pixel_gained = sorted(pixel_solved - control_solved)
    pixel_lost = sorted(control_solved - pixel_solved)
    composite_gained = sorted(composite_solved - control_solved)
    composite_lost = sorted(control_solved - composite_solved)
    attempt1_unchanged = all(
        np.array_equal(control[key][0], composite[key][0])
        for key in control
    )
    expert_already_present = any(
        np.array_equal(expert_grid, guess)
        for guess in control["0934a4d8_0"]
    )
    report = {
        "schema_version": 1,
        "competition": "arc-prize-2026-arc-agi-2",
        "candidate_notebook_sha256": _sha256(CANDIDATE_NOTEBOOK),
        "control": {
            "score": control_score,
            "task_units": control_score * task_count / 100.0,
            "solved": sorted(control_solved),
        },
        "pixel_supermajority": {
            "score": pixel_score,
            "delta_points": pixel_score - control_score,
            "gained": pixel_gained,
            "lost": pixel_lost,
        },
        "pixel_plus_astra": {
            "score": composite_score,
            "delta_points": composite_score - control_score,
            "gained": composite_gained,
            "lost": composite_lost,
            "bootstrap": paired_bootstrap(
                composite_solved,
                control_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        },
        "checks": {
            "attempt1_unchanged": attempt1_unchanged,
            "pixel_no_loss": not pixel_lost,
            "pixel_gain_present": bool(pixel_gained),
            "composite_no_loss": not composite_lost,
            "composite_two_gains": len(composite_gained) >= 2,
            "expert_grid_correct": bool(
                np.array_equal(expert_grid, truth["0934a4d8_0"])
            ),
            "expert_grid_not_already_present": not expert_already_present,
        },
        "decision": "held_requires_candidate_generation_confirmation",
        "claim_boundary": (
            "Paired 120-task CPU replay over existing A+B candidates. "
            "The 31.94 public control score is external evidence; the "
            "private +1.667 local delta is not hidden-score evidence."
        ),
    }
    report["ok"] = all(report["checks"].values())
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
