"""CPU simulation of metric consensus + Astra + observed gated extra views."""

from __future__ import annotations

import importlib.util
import json
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASE_WORK = (
    ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
)
if str(BASE_WORK) not in sys.path:
    sys.path.insert(0, str(BASE_WORK))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from arc_loader import ArcDataset  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    attempts_from_submission,
    output_weights,
    paired_bootstrap,
    score_outputs,
)
from src.arc2_metric_consensus_selector import select_output  # noqa: E402


EXTRA_RUNS = (
    ROOT / "research" / "woguoat_extra_views_failure_panel",
)
ASTRA_SUBMISSION = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
    / "submission.json"
)
OUTPUT = ROOT / "research" / "ARC2_COMBINED_SELECTOR_SIMULATION_20261031.json"
EXTRA_REPLICATION_REPORT = (
    ROOT
    / "research"
    / "ARC2_EXTRA_VIEW_SEED2_REPLICATION_RETRY_20261031.json"
)


def _decoder_module():
    spec = importlib.util.spec_from_file_location(
        "combined_candidate_decoder",
        BASE_WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _split_pool(samples: dict) -> tuple[dict, dict]:
    primary = {
        sample_id: sample
        for sample_id, sample in samples.items()
        if ".p2" not in sample_id.split(".out", 1)[0]
    }
    secondary = {
        sample_id: sample
        for sample_id, sample in samples.items()
        if ".p2" in sample_id.split(".out", 1)[0]
    }
    return primary, secondary


def _score(
    submission: dict,
    truth: dict,
    weights: dict,
    task_count: int,
) -> tuple[float, set[str]]:
    return score_outputs(
        {
            key: list(value)
            for key, value in attempts_from_submission(submission).items()
        },
        truth,
        weights,
        task_count,
    )


def simulate() -> dict:
    module = _decoder_module()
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
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    base_decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    base_decoder.load_decoded_results(
        str(BASE_WORK / "full_eval_passA")
    )
    control_selection = base_decoder.run_selection_algo()
    control = data.get_submission(control_selection)

    pools = {
        key: dict(samples)
        for key, samples in base_decoder.decoded_results.items()
    }
    extra_sources = defaultdict(list)
    loaded_runs = []
    for run_dir in EXTRA_RUNS:
        output_dir = run_dir / "inference_outputs"
        if not output_dir.is_dir():
            continue
        decoder = module.ArcDecoder(data.split_multi_replies(), 2)
        decoder.load_decoded_results(str(output_dir))
        if not decoder.decoded_results:
            continue
        loaded_runs.append(
            {
                "run": str(run_dir),
                "keys": len(decoder.decoded_results),
            }
        )
        for key, samples in decoder.decoded_results.items():
            extra_samples = {
                sample_id: sample
                for sample_id, sample in samples.items()
                if ".x" in sample_id.split(".out", 1)[0]
            }
            if not extra_samples:
                continue
            for sample_id, sample in extra_samples.items():
                unique_id = f"{run_dir.name}.{sample_id}"
                pools[key][unique_id] = sample
            extra_sources[key].append(run_dir.name)

    metric_selection = json.loads(json.dumps(control))
    metric_diagnostics = {}
    for key, base_guesses in control_selection.items():
        primary, secondary = _split_pool(pools.get(key, {}))
        attempt1 = np.asarray(base_guesses[0])
        attempt2 = (
            np.asarray(base_guesses[1])
            if len(base_guesses) > 1
            else attempt1.copy()
        )
        selected, details = select_output(
            pass_a=primary,
            pass_b=secondary,
            attempt1=attempt1,
            attempt2=attempt2,
        )
        task, index_text = key.rsplit("_", 1)
        metric_selection[task][int(index_text)]["attempt_1"] = (
            selected[0].tolist()
        )
        metric_selection[task][int(index_text)]["attempt_2"] = (
            selected[1].tolist()
        )
        metric_diagnostics[key] = details

    final = json.loads(json.dumps(metric_selection))
    astra = json.loads(ASTRA_SUBMISSION.read_text(encoding="utf-8"))
    astra_grid = np.asarray(astra["0934a4d8"][0]["attempt_2"])
    final["0934a4d8"][0]["attempt_2"] = astra_grid.tolist()

    control_score, control_solved = _score(
        control,
        truth,
        weights,
        len(solutions),
    )
    metric_score, metric_solved = _score(
        metric_selection,
        truth,
        weights,
        len(solutions),
    )
    final_score, final_solved = _score(
        final,
        truth,
        weights,
        len(solutions),
    )
    changed_metric = [
        key
        for key, details in metric_diagnostics.items()
        if details["selected_changed_attempt2"]
    ]
    replication = (
        json.loads(
            EXTRA_REPLICATION_REPORT.read_text(encoding="utf-8")
        )
        if EXTRA_REPLICATION_REPORT.is_file()
        else None
    )
    replication_passed = bool(
        replication
        and replication.get("decision")
        == "replicated_extra_view_gain"
    )
    checks = {
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(final[task][index]["attempt_1"]),
            )
            for task in control
            for index in range(len(control[task]))
        ),
        "final_no_losses": not (control_solved - final_solved),
        "final_gain_positive": bool(final_solved - control_solved),
        "astra_grid_correct": bool(
            np.array_equal(astra_grid, truth["0934a4d8_0"])
        ),
        "extra_view_seed2_replicated": replication_passed,
    }
    return {
        "schema_version": 1,
        "created_at": "2026-10-31T20:26:00Z",
        "competition": "arc-prize-2026-arc-agi-2",
        "simulation_id": "ARC2_COMBINED_SELECTOR_SIMULATION",
        "extra_runs": loaded_runs,
        "extra_candidate_merges": {
            key: source
            for key, source in sorted(extra_sources.items())
        },
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "metric_consensus": {
            "score": metric_score,
            "delta_points": metric_score - control_score,
            "gained": sorted(metric_solved - control_solved),
            "lost": sorted(control_solved - metric_solved),
            "changed_outputs": len(changed_metric),
        },
        "metric_consensus_plus_astra": {
            "score": final_score,
            "delta_points": final_score - control_score,
            "gained": sorted(final_solved - control_solved),
            "lost": sorted(control_solved - final_solved),
            "bootstrap": paired_bootstrap(
                final_solved,
                control_solved,
                weights,
                len(solutions),
                iterations=20_000,
            ),
        },
        "checks": checks,
        "extra_view_replication": {
            "report": (
                str(EXTRA_REPLICATION_REPORT)
                if replication is not None
                else None
            ),
            "decision": (
                replication.get("decision")
                if replication is not None
                else "missing"
            ),
        },
        "ok": all(checks.values()),
        "decision": (
            "invalidated_by_extra_view_seed2_failure"
            if not replication_passed
            else "advance_to_integration_build"
        ),
        "claim_boundary": (
            "CPU simulation using observed gated-extra candidates for a small "
            "failure subset and base candidates elsewhere. It is not a hidden "
            "score or runtime-feasibility proof."
        ),
    }


def main() -> None:
    report = simulate()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
