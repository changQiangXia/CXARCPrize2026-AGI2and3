"""Build the verified triple-pass control plus two audited CPU overlays."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_exact"
CONTROL = CONTROL_DIR / "source.ipynb"
ASTRA_SOURCE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_pixel_astra"
)
OUTPUT = OUTPUT_DIR / "source.ipynb"
CONTROL_SHA256 = (
    "97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb"
)

PIXEL_MODULE_HELPERS = '''

def ranked_kgmon(guesses):
    grouped = {}
    for guess in guesses.values():
        key = hashable(guess["solution"])
        grouped.setdefault(
            key, {"solution": guess["solution"], "guesses": []}
        )["guesses"].append(guess)
    ranked = [
        (getter_kgmon(group["guesses"]), group["solution"])
        for group in grouped.values()
    ]
    ranked.sort(
        key=lambda item: (
            -float(item[0]),
            tuple(map(tuple, item[1])),
        )
    )
    return ranked


def pixel_supermajority(candidates, attempt2, required_votes=3):
    incumbent = np.asarray(attempt2)
    grids = [
        np.asarray(candidate)
        for candidate in candidates
        if np.asarray(candidate).shape == incumbent.shape
    ]
    if len(grids) < required_votes:
        return incumbent.copy()
    result = incumbent.copy()
    for row in range(result.shape[0]):
        for column in range(result.shape[1]):
            counts = Counter(
                int(grid[row, column]) for grid in grids
            )
            current = int(incumbent[row, column])
            maximum = max(counts.values())
            alternatives = [
                color
                for color, count in counts.items()
                if color != current and count == maximum
            ]
            if alternatives and maximum >= required_votes:
                result[row, column] = min(alternatives)
    return result
'''

PIXEL_METHOD = '''
    @staticmethod
    def split_passes(decoded_results):
        primary = {}
        secondary = {}
        for output_key, samples in decoded_results.items():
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
        return primary, secondary

    def run_pixel_supermajority_overlay(self):
        """Keep global KGMon attempt 1 and guard attempt 2 by A/B votes."""
        primary, secondary = self.split_passes(self.decoded_results)
        primary_ranked = {
            key: ranked_kgmon(samples)
            for key, samples in primary.items()
        }
        secondary_ranked = {
            key: ranked_kgmon(samples)
            for key, samples in secondary.items()
        }
        selected = self.run_selection_algo()
        result = {}
        for output_key, guesses in selected.items():
            attempt1 = np.asarray(guesses[0])
            attempt2 = (
                np.asarray(guesses[1])
                if len(guesses) > 1
                else attempt1.copy()
            )
            candidates = [
                solution
                for _, solution in (
                    primary_ranked.get(output_key, [])[:2]
                    + secondary_ranked.get(output_key, [])[:2]
                )
            ]
            strong_candidates = [
                solution
                for _, solution in (
                    primary_ranked.get(output_key, [])[:6]
                    + secondary_ranked.get(output_key, [])[:6]
                )
            ]
            guarded = pixel_supermajority(candidates, attempt2, 3)
            high_quorum = pixel_supermajority(
                strong_candidates, attempt2, 10
            )
            replacement = (
                high_quorum
                if not np.array_equal(high_quorum, attempt2)
                else guarded
            )
            primary_items = primary_ranked.get(output_key, [])
            secondary_items = secondary_ranked.get(output_key, [])
            if (
                (
                    np.array_equal(replacement, attempt1)
                    or np.array_equal(replacement, attempt2)
                )
                and len(primary_items) > 1
                and secondary_items
                and np.array_equal(
                    np.asarray(primary_items[0][1]),
                    np.asarray(secondary_items[0][1]),
                )
            ):
                replacement = np.asarray(primary_items[1][1])
            if (
                np.array_equal(replacement, attempt1)
                or np.array_equal(replacement, attempt2)
            ):
                result[output_key] = [attempt1, attempt2]
            else:
                result[output_key] = [attempt1, replacement]
        return result
'''

FINALIZER = '''import os
import json
from arc_loader import ArcDataset
from arc_decoder import ArcDecoder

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

control_selection = decoder.run_selection_algo()
submission = data.get_submission(control_selection)

import copy
control_submission = copy.deepcopy(submission)
expert_diagnostics = {}
expert_status = "not_run"
promoted_output_keys = set()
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
        copy.deepcopy(control_submission),
        promote=True,
        time_budget_seconds=300,
    )
    promoted_output_keys = {
        key
        for key, info in expert_diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    }
    assert set(submission) == set(control_submission)
    for task_id in control_submission:
        assert len(submission[task_id]) == len(control_submission[task_id])
        for after, before in zip(
            submission[task_id], control_submission[task_id]
        ):
            assert after["attempt_1"] == before["attempt_1"]
    expert_status = f"ok:{len(promoted_output_keys)}"
    with open("astra_expert_diagnostics.json", "w") as f:
        json.dump(expert_diagnostics, f, indent=2)
except Exception as expert_exc:
    submission = copy.deepcopy(control_submission)
    expert_status = (
        f"fail_open:{type(expert_exc).__name__}:{expert_exc}"
    )
    print("*** Astra expert fail-open:", expert_status)

pixel_status = "not_run"
try:
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel_submission = data.get_submission(pixel_selection)
    for task_id in submission:
        for index, output in enumerate(submission[task_id]):
            key = f"{task_id}:{index}"
            if key in promoted_output_keys:
                continue
            source = pixel_submission[task_id][index]
            assert source["attempt_1"] == control_submission[task_id][index]["attempt_1"]
            output["attempt_2"] = source["attempt_2"]
    pixel_status = f"ok:{len(submission)}"
except Exception as pixel_exc:
    pixel_status = f"fail_open:{type(pixel_exc).__name__}:{pixel_exc}"
    print("*** pixel overlay fail-open:", pixel_status)

for task_id in submission:
    assert len(submission[task_id]) == len(control_submission[task_id])
    for after, before in zip(submission[task_id], control_submission[task_id]):
        assert after["attempt_1"] == before["attempt_1"]
        for name in ("attempt_1", "attempt_2"):
            grid = after[name]
            assert isinstance(grid, list)
            assert grid and isinstance(grid[0], list)
            assert 1 <= len(grid) <= 30
            assert 1 <= len(grid[0]) <= 30
            assert all(
                len(row) == len(grid[0])
                and all(isinstance(v, int) and 0 <= v <= 9 for v in row)
                for row in grid
            )

with open("submission.json", "w") as f:
    json.dump(submission, f)
print(
    "tasks in submission:", len(submission),
    "expert status:", expert_status,
    "pixel status:", pixel_status,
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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def build_notebook(control: dict, astra: dict) -> tuple[dict, dict]:
    if len(control["cells"]) != 11:
        raise RuntimeError("control must have 11 cells")
    if len(astra["cells"]) != 12:
        raise RuntimeError("Astra source must have 12 cells")
    treatment = copy.deepcopy(control)
    decoder = treatment["cells"][4]
    source = _source(decoder)
    source = source.replace(
        "import pickle\nimport numpy as np",
        "import pickle\nfrom collections import Counter\nimport numpy as np",
        1,
    )
    helper_marker = "\nselection_algorithms = ["
    source = source.replace(
        helper_marker,
        PIXEL_MODULE_HELPERS.rstrip() + helper_marker,
        1,
    )
    method_marker = "\n    def benchmark_selection_algos(self):"
    source = source.replace(
        method_marker,
        PIXEL_METHOD.rstrip() + method_marker,
        1,
    )
    decoder["source"] = source.splitlines(keepends=True)

    astra_cells = [
        copy.deepcopy(astra["cells"][index])
        for index in (7, 8, 9)
    ]
    treatment["cells"][9:9] = astra_cells
    finalizer_index = 12
    treatment["cells"][finalizer_index]["source"] = (
        FINALIZER.splitlines(keepends=True)
    )
    for cell in treatment["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    checks = {
        "cell_count_14": len(treatment["cells"]) == 14,
        "control_prefix_9_exact": all(
            _source(control["cells"][i]) == _source(treatment["cells"][i])
            for i in range(9)
            if i != 4
        ),
        "astra_modules_exact": all(
            _source(astra_cells[i]) == _source(astra["cells"][7 + i])
            for i in range(3)
        ),
        "diagnostics_exact": (
            _source(treatment["cells"][13]) == _source(control["cells"][10])
        ),
        "decoder_pixel_overlay": (
            "run_pixel_supermajority_overlay" in _source(treatment["cells"][4])
        ),
        "finalizer_pixel_and_astra": (
            "run_pixel_supermajority_overlay" in FINALIZER
            and "from astra_bridge import run_expert" in FINALIZER
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"composite construction failed: {checks}")
    return treatment, checks


def build() -> dict:
    if _sha256(CONTROL) != CONTROL_SHA256:
        raise RuntimeError("control source hash changed")
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    astra = json.loads(ASTRA_SOURCE.read_text(encoding="utf-8"))
    treatment, checks = build_notebook(control, astra)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(treatment, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata = {
        "id": "intoxicatinglips/arc2-woguoat-triple-pass-pixel-astra",
        "title": "ARC2 Woguoat Triple Pass Pixel Astra",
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
        "# ARC2 Woguoat Triple Pass Pixel Astra\n\n"
        "Private composite over the exact verified `31.94` control.\n\n"
        "Preserved exactly:\n"
        "- model, TTT, DFS, scheduler, pass allocation and starter;\n"
        "- diagnostics and submission writer behavior.\n\n"
        "Treatments:\n"
        "- global KGMon selection plus hierarchical 10/12 then A/B top-two "
        "3/4 pixel guard, with A/B top-1-agreement rank-2 fallback;\n"
        "- fail-open Astra structural expert first, followed by pixel merge "
        "only on non-promoted outputs.\n\n"
        "Existing paired CPU evidence:\n"
        "- pixel overlay: `+1.667`, gains `3dc255db_0`, `b5ca7ac4_0`, "
        "zero losses;\n"
        "- Astra expert: `+0.833`, gain `0934a4d8_0`, zero losses;\n"
        "- disjoint composite: `+2.500`, three gains, zero losses.\n\n"
        "No push, dev, or scoring authorization is created by this build.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "control": str(CONTROL_DIR),
        "control_sha256": CONTROL_SHA256,
        "control_public_score": 31.94,
        "treatment": str(OUTPUT_DIR),
        "treatment_sha256": _sha256(OUTPUT),
        "treatment_cells": len(treatment["cells"]),
        "construction_checks": checks,
        "private_delta": {
            "pixel_guard_gains": [
                "3dc255db_0",
                "b5ca7ac4_0",
            ],
            "astra_gain": "0934a4d8_0",
            "combined_delta_points": 2.5,
            "combined_losses": [],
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
