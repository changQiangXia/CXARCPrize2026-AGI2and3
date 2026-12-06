"""Replay the Base-A + Base-B + Adapter-C selector on the eight-task pilot."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402
from arc2_confident_diversity_selector import select_all  # noqa: E402
from audit_arc2_cross_architecture_pool import attempts_from_submission  # noqa: E402
from audit_nvarc_candidates import score_outputs, output_weights  # noqa: E402


CONTROL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)
ADAPTER = ROOT / "research" / "arc2_nabidnur_sft_panel" / "inference_outputs"
OUTPUT = ROOT / "research" / "ARC2_ADAPTER_DIVERSITY_COMPOSITE_20261101.json"


def _decoded(root: Path, data, tasks: list[str]) -> dict[str, dict]:
    module = panel._decoder_module()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(root))
    keys = set(data.split_multi_replies().keys)
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in keys
    }
    return decoder.decoded_results


def audit() -> dict:
    from arc_loader import ArcDataset

    panel.WORK = ROOT / "research" / "arc2_nabidnur_sft_panel" / "work"
    tasks = list(panel.TASKS)
    panel.TASKS = tuple(tasks)
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).change_keys(tasks, keep_flags=True)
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
    control = _decoded(CONTROL, data, tasks)
    adapter = _decoded(ADAPTER, data, tasks)
    combined = {}
    for output_key in sorted(set(control) | set(adapter)):
        samples = {
            f"control:{sample_id}": sample
            for sample_id, sample in control.get(output_key, {}).items()
        }
        for sample_id, sample in adapter.get(output_key, {}).items():
            source = sample_id.split(".out", 1)[0]
            if ".p2" in source:
                continue
            renamed = (
                "adapter:"
                + sample_id[:-4]
                + ".p3"
                + sample_id[-4:]
            )
            samples[renamed] = sample
        combined[output_key] = samples
    selected, diagnostics = select_all(combined)
    treatment = data.get_submission(
        {key: values[:2] for key, values in selected.items()}
    )

    control_decoder = panel._decoder_module().ArcDecoder(
        data.split_multi_replies(),
        2,
    )
    control_decoder.decoded_results = control
    control_selection = control_decoder.run_selection_algo()
    control_submission = data.get_submission(control_selection)
    weights = output_weights(solutions)
    control_score, control_solved = score_outputs(
        {
            key: list(value)
            for key, value in attempts_from_submission(
                control_submission
            ).items()
        },
        truth,
        weights,
        len(tasks),
    )
    treatment_score, treatment_solved = score_outputs(
        {
            key: list(value)
            for key, value in attempts_from_submission(treatment).items()
        },
        truth,
        weights,
        len(tasks),
    )
    changed = {
        key: info
        for key, info in diagnostics.items()
        if info.get("alternate_filled")
    }
    checks = {
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(treatment[task][index]["attempt_1"]),
                np.asarray(control_submission[task][index]["attempt_1"]),
            )
            for task in tasks
            for index in range(len(solutions[task]))
        ),
        "zero_losses": not (control_solved - treatment_solved),
        "net_new_output": bool(treatment_solved - control_solved),
        "diversity_only_changes": set(changed) == {
            "31f7f899_0",
        },
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_ADAPTER_DIVERSITY_COMPOSITE",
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
        "diversity_changes": changed,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "eligible_for_independent_confirmation"
            if all(checks.values())
            else "reject"
        ),
        "claim_boundary": (
            "Eight-task composite replay using frozen base A/B candidates "
            "and adapter A as C. It is still screening evidence."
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
