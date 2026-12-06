"""Build the exact ARC2 control plus gated extra views, metric consensus, Astra."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from src.build_arc2_woguoat_pixel_astra_candidate import (
    ASTRA_SOURCE,
    CONTROL,
    CONTROL_DIR,
    CONTROL_SHA256,
    _source,
)


ROOT = Path(__file__).resolve().parents[1]
METRIC_MODULE = ROOT / "src" / "arc2_metric_consensus_selector.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_gated_metric_astra"
)
OUTPUT = OUTPUT_DIR / "source.ipynb"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _metric_cell() -> dict:
    body = METRIC_MODULE.read_text(encoding="utf-8")
    compile(body, "<metric-consensus>", "exec")
    source = "%%writefile arc2_metric_consensus.py\n" + body
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


FINALIZER = r'''import os
import json
import copy
import numpy as np
from arc_loader import ArcDataset
from arc_decoder import ArcDecoder
from arc2_metric_consensus import select_output

data_dir = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2"
if not os.path.isdir(data_dir):
    data_dir = "/kaggle/input/arc-prize-2026-arc-agi-2"

if RERUN:
    data = ArcDataset.from_file(f"{data_dir}/arc-agi_test_challenges.json")
else:
    data = ArcDataset.from_file(f"{data_dir}/arc-agi_evaluation_challenges.json")
    data = data.load_replies(f"{data_dir}/arc-agi_evaluation_solutions.json")

decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
decoder.load_decoded_results("/kaggle/inference_outputs")

# The first attempt is pinned to the exact base selection with extra views
# excluded. Extra views may only improve attempt 2.
base_results = {}
for output_key, samples in decoder.decoded_results.items():
    base_results[output_key] = {
        sample_id: sample
        for sample_id, sample in samples.items()
        if ".x" not in sample_id.split(".out", 1)[0]
    }
base_decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
base_decoder.decoded_results = base_results
control_selection = base_decoder.run_selection_algo()
control_submission = data.get_submission(control_selection)

primary = {}
secondary = {}
for output_key, samples in decoder.decoded_results.items():
    primary_samples = {
        sample_id: sample
        for sample_id, sample in samples.items()
        if ".p2" not in sample_id.split(".out", 1)[0]
    }
    secondary_samples = {
        sample_id: sample
        for sample_id, sample in samples.items()
        if ".p2" in sample_id.split(".out", 1)[0]
    }
    if primary_samples:
        primary[output_key] = primary_samples
    if secondary_samples:
        secondary[output_key] = secondary_samples
metric_selection = {}
metric_diagnostics = {}
for output_key in decoder.decoded_results:
    task_id, index_text = output_key.rsplit("_", 1)
    index = int(index_text)
    attempt1 = np.asarray(control_submission[task_id][index]["attempt_1"])
    attempt2 = np.asarray(control_submission[task_id][index]["attempt_2"])
    base_has_selection = output_key in control_selection
    selected, diagnostics = select_output(
        pass_a=primary.get(output_key, {}),
        pass_b=secondary.get(output_key, {}),
        attempt1=attempt1,
        attempt2=attempt2,
        top_k=2,
        require_same_shape=base_has_selection,
    )
    metric_selection[output_key] = selected
    metric_diagnostics[output_key] = {
        **diagnostics,
        "base_has_selection": base_has_selection,
        "attempt1_unchanged": np.array_equal(selected[0], attempt1),
        "attempt2_changed": not np.array_equal(selected[1], attempt2),
    }

submission = data.get_submission(metric_selection)
for task_id, outputs in control_submission.items():
    for index, control_output in enumerate(outputs):
        output = submission[task_id][index]
        output["attempt_1"] = control_output["attempt_1"]
        key = f"{task_id}_{index}"
        if key not in metric_selection:
            output["attempt_2"] = control_output["attempt_2"]

with open("metric_consensus_diagnostics.json", "w") as f:
    json.dump(metric_diagnostics, f, indent=2)

expert_status = "not_run"
before_expert = copy.deepcopy(submission)
try:
    from astra_bridge import run_expert
    expert_task_ids = (
        set(data.keys)
        if RERUN
        else {
            "0934a4d8",
            "36a08778",
            "981571dc",
            "aa4ec2a5",
        }
    )
    expert_queries = {
        key: data.queries[key]
        for key in expert_task_ids
        if key in data.queries
    }
    submission, expert_diagnostics = run_expert(
        expert_queries,
        copy.deepcopy(submission),
        promote=True,
        time_budget_seconds=300,
    )
    for task_id, outputs in control_submission.items():
        for index, control_output in enumerate(outputs):
            assert (
                submission[task_id][index]["attempt_1"]
                == control_output["attempt_1"]
            )
    expert_status = "ok"
    with open("astra_expert_diagnostics.json", "w") as f:
        json.dump(expert_diagnostics, f, indent=2)
except Exception as expert_exc:
    submission = before_expert
    expert_status = (
        f"fail_open:{type(expert_exc).__name__}:{expert_exc}"
    )
    print("*** Astra expert fail-open:", expert_status)

for task_id, outputs in submission.items():
    assert len(outputs) == len(control_submission[task_id])
    for index, output in enumerate(outputs):
        assert output["attempt_1"] == control_submission[task_id][index]["attempt_1"]
        for name in ("attempt_1", "attempt_2"):
            grid = output[name]
            assert isinstance(grid, list)
            assert grid and isinstance(grid[0], list)
            assert 1 <= len(grid) <= 30
            assert 1 <= len(grid[0]) <= 30
            assert all(
                len(row) == len(grid[0])
                and all(isinstance(value, int) and 0 <= value <= 9 for value in row)
                for row in grid
            )

with open("submission.json", "w") as f:
    json.dump(submission, f)
print(
    "tasks in submission:", len(submission),
    "metric changed:", sum(
        info["attempt2_changed"]
        for info in metric_diagnostics.values()
    ),
    "expert status:", expert_status,
)

if not RERUN:
    try:
        decoder.benchmark_selection_algos()
    except Exception as benchmark_exc:
        print("benchmark failed:", repr(benchmark_exc))
    with open("submission.json", "r") as f:
        reload_submission = json.load(f)
    print("*** Reload score:", data.validate_submission(reload_submission))
'''


def build_notebook(control: dict, astra: dict) -> tuple[dict, dict]:
    if len(control["cells"]) != 11:
        raise RuntimeError("control must have 11 cells")
    if len(astra["cells"]) != 12:
        raise RuntimeError("Astra source must have 12 cells")
    candidate = copy.deepcopy(control)
    scheduler = _source(candidate["cells"][5])
    marker = "LEVEL1_RHO = float(\"inf\")"
    if scheduler.count(marker) != 1:
        raise RuntimeError("LEVEL1_RHO marker must occur exactly once")
    candidate["cells"][5]["source"] = scheduler.replace(
        marker,
        "LEVEL1_RHO = 0.0",
        1,
    ).splitlines(keepends=True)

    astra_cells = [
        copy.deepcopy(astra["cells"][index])
        for index in (7, 8, 9)
    ]
    candidate["cells"][9:9] = astra_cells
    candidate["cells"].insert(12, _metric_cell())
    candidate["cells"][13]["source"] = FINALIZER.splitlines(
        keepends=True
    )
    for cell in candidate["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    checks = {
        "cell_count_15": len(candidate["cells"]) == 15,
        "control_prefix_exact_except_scheduler": all(
            _source(control["cells"][index])
            == _source(candidate["cells"][index])
            for index in range(9)
            if index != 5
        ),
        "scheduler_gate_exact": (
            "LEVEL1_RHO = 0.0"
            in _source(candidate["cells"][5])
            and "LEVEL2_RHO = float(\"inf\")"
            in _source(candidate["cells"][5])
        ),
        "astra_modules_exact": all(
            _source(candidate["cells"][9 + offset])
            == _source(astra["cells"][7 + offset])
            for offset in range(3)
        ),
        "metric_module_present": (
            _source(candidate["cells"][12]).startswith(
                "%%writefile arc2_metric_consensus.py"
            )
        ),
        "diagnostics_exact": (
            _source(candidate["cells"][14])
            == _source(control["cells"][10])
        ),
        "finalizer_order": (
            FINALIZER.index("control_selection")
            < FINALIZER.index("selected, diagnostics = select_output(")
            < FINALIZER.index("from astra_bridge import run_expert")
        ),
        "confidence_gated_extra_views": (
            "todo = [bk for bk in bks if not "
            "output_confident(sols_by_bk, bk, n_views_done[bk])]"
            in _source(candidate["cells"][6])
            and "todo = list(bks)" not in _source(candidate["cells"][6])
        ),
        "attempt1_preserved": (
            'outcome["attempt_1"]' not in FINALIZER
            and "output[\"attempt_1\"] = control_output[\"attempt_1\"]"
            in FINALIZER
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"candidate construction failed: {checks}")
    return candidate, checks


def build() -> dict:
    if _sha256(CONTROL) != CONTROL_SHA256:
        raise RuntimeError("control source hash changed")
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    astra = json.loads(ASTRA_SOURCE.read_text(encoding="utf-8"))
    candidate, checks = build_notebook(control, astra)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(candidate, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata = {
        "id": (
            "intoxicatinglips/"
            "arc2-woguoat-gated-metric-astra"
        ),
        "title": "ARC2 Woguoat Gated Metric Astra",
        "code_file": "source.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": ["gpu"],
        "dataset_sources": [],
        "kernel_sources": ["sorokin/pip-install-unsloth-flash-patch"],
        "competition_sources": ["arc-prize-2026-arc-agi-2"],
        "model_sources": [
            "sorokin/qwen3_4b_grids15_sft139/"
            "Transformers/bfloat16/1"
        ],
        "docker_image": (
            "gcr.io/kaggle-private-byod/python@sha256:"
            "320043e14c68293f1c946585b9257123385205a58af4b94b17d31868cae4e868"
        ),
        "machine_shape": "NvidiaL4",
    }
    (OUTPUT_DIR / "kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "README.md").write_text(
        "# ARC2 Woguoat Gated Metric Astra\n\n"
        "Private candidate over the exact verified `31.94` source.\n\n"
        "- enable only the existing low-confidence extra-view path;\n"
        "- pin attempt 1 to base selection without `.x` candidates;\n"
        "- use KGMon/augmentation-NLL top-two consensus for attempt 2;\n"
        "- run the fail-open Astra expert afterward.\n\n"
        "No pixel guard and no public-task ID dispatch. No remote "
        "authorization is created by this build.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "control": str(CONTROL_DIR),
        "control_sha256": CONTROL_SHA256,
        "control_public_score": 31.94,
        "treatment": str(OUTPUT_DIR),
        "treatment_sha256": _sha256(OUTPUT),
        "treatment_cells": len(candidate["cells"]),
        "construction_checks": checks,
        "evidence": {
            "metric_consensus_public_delta": 2.083,
            "metric_consensus_public_gains": [
                "4c7dc4dd_0",
                "800d221b_0",
                "b5ca7ac4_0",
            ],
            "gated_extra_matched_gain": "8e5c0c38_0",
            "astra_gain": "0934a4d8_0",
            "combined_cpu_simulation_score": 30.694444444444446,
            "combined_cpu_simulation_delta": 3.3333333333333335,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
    (OUTPUT_DIR / "candidate_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, sort_keys=True))
