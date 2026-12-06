"""Audit the KGMon/augmentation-NLL consensus selector on independent panels."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from arc_loader import ArcDataset  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    attempts_from_submission,
    output_weights,
    paired_bootstrap,
    score_outputs,
)
from src.arc2_metric_consensus_selector import (  # noqa: E402
    select_all as select_metric_all,
    select_output as select_metric_output,
)


OUTPUT = ROOT / "research" / "ARC2_METRIC_CONSENSUS_20261031.json"


def _decoder_module():
    spec = importlib.util.spec_from_file_location(
        "metric_consensus_decoder",
        WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _truth(solutions: dict) -> dict[str, np.ndarray]:
    return {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }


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


def _from_internal_passes(decoder, data, module):
    control_selection = decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    selected, diagnostics = select_metric_all(
        decoder.decoded_results,
        control_selection,
    )
    treated = data.get_submission(selected)
    for task_id in treated:
        for index, output in enumerate(treated[task_id]):
            output["attempt_1"] = control[task_id][index]["attempt_1"]
    return control, treated, diagnostics


def _from_external_pools(decoder_x, decoder_y, data, x_results, y_results):
    control_selection = decoder_x.run_selection_algo()
    control = data.get_submission(control_selection)
    treated = json.loads(json.dumps(control))
    diagnostics = {}
    for key, guesses in control_selection.items():
        task_id, index_text = key.rsplit("_", 1)
        index = int(index_text)
        selected, details = select_metric_output(
            pass_a=x_results.get(key, {}),
            pass_b=y_results.get(key, {}),
            attempt1=np.asarray(guesses[0]),
            attempt2=(
                np.asarray(guesses[1])
                if len(guesses) > 1
                else np.asarray(guesses[0])
            ),
        )
        treated[task_id][index]["attempt_1"] = selected[0].tolist()
        treated[task_id][index]["attempt_2"] = selected[1].tolist()
        diagnostics[key] = details
    return control, treated, diagnostics


def _summary(
    control: dict,
    treated: dict,
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    task_count: int,
    diagnostics: dict,
) -> dict:
    control_score, control_solved = _score(
        control,
        truth,
        weights,
        task_count,
    )
    treated_score, treated_solved = _score(
        treated,
        truth,
        weights,
        task_count,
    )
    gained = sorted(treated_solved - control_solved)
    lost = sorted(control_solved - treated_solved)
    changed = [
        key
        for key, details in diagnostics.items()
        if details.get("selected_changed_attempt2")
    ]
    return {
        "control_score": control_score,
        "treated_score": treated_score,
        "delta_points": treated_score - control_score,
        "gained": gained,
        "lost": lost,
        "changed_outputs": len(changed),
        "correct_changed_outputs": sum(
            key in gained for key in changed
        ),
        "bootstrap": paired_bootstrap(
            treated_solved,
            control_solved,
            weights,
            task_count,
            iterations=20_000,
        ),
    }


def audit() -> dict:
    module = _decoder_module()
    public_input = ROOT / "input"
    public_challenges = json.loads(
        (public_input / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    public_solutions = json.loads(
        (public_input / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    public_data = ArcDataset.from_file(
        public_input / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        public_input / "arc-agi_evaluation_solutions.json"
    )
    public_decoder = module.ArcDecoder(
        public_data.split_multi_replies(),
        2,
    )
    public_decoder.load_decoded_results(
        str(WORK / "full_eval_passA")
    )
    control, treated, diagnostics = _from_internal_passes(
        public_decoder,
        public_data,
        module,
    )
    public_truth = _truth(public_solutions)
    public_weights = output_weights(public_solutions)
    public = _summary(
        control,
        treated,
        public_truth,
        public_weights,
        len(public_solutions),
        diagnostics,
    )

    targeted = ROOT / "research" / "targeted_support_panel"
    targeted_challenges = json.loads(
        (
            targeted / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    targeted_solutions = json.loads(
        (
            targeted / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    targeted_data = ArcDataset.from_file(
        targeted / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        targeted / "input" / "arc-agi_evaluation_solutions.json"
    )
    x_decoder = module.ArcDecoder(
        targeted_data.split_multi_replies(),
        2,
    )
    x_decoder.load_decoded_results(
        str(targeted / "run_x" / "inference_outputs")
    )
    y_decoder = module.ArcDecoder(
        targeted_data.split_multi_replies(),
        2,
    )
    y_decoder.load_decoded_results(
        str(targeted / "run_y" / "inference_outputs")
    )
    targeted_control, targeted_treated, targeted_diagnostics = (
        _from_external_pools(
            x_decoder,
            y_decoder,
            targeted_data,
            x_decoder.decoded_results,
            y_decoder.decoded_results,
        )
    )
    targeted_truth = _truth(targeted_solutions)
    targeted_summary = _summary(
        targeted_control,
        targeted_treated,
        targeted_truth,
        output_weights(targeted_solutions),
        len(targeted_solutions),
        targeted_diagnostics,
    )

    stress_root = ROOT / "research" / "woguoat_pixel_stress_panel"
    stress_challenges = json.loads(
        (
            stress_root
            / "input"
            / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    stress_solutions = json.loads(
        (
            stress_root
            / "input"
            / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    stress_data = ArcDataset.from_file(
        stress_root / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        stress_root / "input" / "arc-agi_evaluation_solutions.json"
    )
    stress = {}
    for label, output_dir in (
        ("seed1", stress_root / "inference_outputs"),
        (
            "seed2",
            ROOT
            / "research"
            / "woguoat_pixel_stress_seed2"
            / "inference_outputs",
        ),
        (
            "seed3",
            ROOT
            / "research"
            / "woguoat_lowrank_seed3"
            / "inference_outputs",
        ),
    ):
        decoder = module.ArcDecoder(
            stress_data.split_multi_replies(),
            2,
        )
        decoder.load_decoded_results(str(output_dir))
        panel_control, panel_treated, panel_diagnostics = (
            _from_internal_passes(decoder, stress_data, module)
        )
        stress[label] = _summary(
            panel_control,
            panel_treated,
            _truth(stress_solutions),
            output_weights(stress_solutions),
            len(stress_solutions),
            panel_diagnostics,
        )

    checks = {
        "public_delta_positive": public["delta_points"] > 0,
        "public_zero_losses": not public["lost"],
        "targeted_positive": targeted_summary["delta_points"] > 0,
        "targeted_zero_losses": not targeted_summary["lost"],
        "all_stress_zero_losses": all(
            not row["lost"] for row in stress.values()
        ),
        "at_least_one_stress_gain": any(
            row["gained"] for row in stress.values()
        ),
    }
    return {
        "schema_version": 1,
        "created_at": "2026-10-31T15:12:00Z",
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_METRIC_CONSENSUS_SELECTOR",
        "rule": (
            "Use top-2 sets from KGMon and augmentation-NLL across both passes; "
            "rank candidates by appearance count, then Borda score, then best "
            "rank; preserve attempt 1."
        ),
        "public_evaluation": public,
        "targeted_seed_panel": targeted_summary,
        "transformed_stress": stress,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "held_component_needs_independent_task_panel"
            if all(checks.values())
            else "reject_metric_consensus_selector"
        ),
        "claim_boundary": (
            "Zero-parameter local CPU replay. Panels share source families, so "
            "the result is not sufficient for dev."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = audit()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

