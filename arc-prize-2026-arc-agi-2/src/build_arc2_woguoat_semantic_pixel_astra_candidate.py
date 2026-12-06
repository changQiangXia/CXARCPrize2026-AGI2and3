"""Build the Woguoat control plus semantic, Astra, and guarded pixel overlays."""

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
    build_notebook as build_pixel_astra_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
HORIZONTAL_MODULE = ROOT / "src" / "arc2_horizontal_motion_expert.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_semantic_pixel_astra"
)
OUTPUT = OUTPUT_DIR / "source.ipynb"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _horizontal_cell() -> dict:
    body = HORIZONTAL_MODULE.read_text(encoding="utf-8")
    source = "%%writefile horizontal_motion_expert.py\n" + body
    compile(body, "<horizontal-motion-expert>", "exec")
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


def _patched_finalizer(base: str) -> str:
    semantic_block = '''horizontal_diagnostics = {}
horizontal_promoted_output_keys = set()
horizontal_status = "not_run"
try:
    from horizontal_motion_expert import (
        Abstain as HorizontalAbstain,
        predict_candidates as horizontal_predict_candidates,
    )
    for task_id, task in data.queries.items():
        try:
            predictions = horizontal_predict_candidates(task)
        except HorizontalAbstain as exc:
            horizontal_diagnostics[task_id] = {
                "status": "abstain",
                "reason": str(exc),
            }
            continue
        except Exception as exc:
            horizontal_diagnostics[task_id] = {
                "status": "error",
                "reason": f"{type(exc).__name__}:{exc}",
            }
            continue
        if task_id not in submission or len(predictions) != len(submission[task_id]):
            horizontal_diagnostics[task_id] = {
                "status": "abstain",
                "reason": "prediction count mismatch",
            }
            continue
        changed = []
        for index, prediction in enumerate(predictions):
            value = prediction.tolist()
            output = submission[task_id][index]
            if value in (output["attempt_1"], output["attempt_2"]):
                continue
            output["attempt_2"] = value
            changed.append(index)
            horizontal_promoted_output_keys.add(f"{task_id}:{index}")
        horizontal_diagnostics[task_id] = {
            "status": "promoted" if changed else "already_present",
            "changed_outputs": changed,
        }
    horizontal_status = f"ok:{len(horizontal_promoted_output_keys)}"
    with open("horizontal_motion_diagnostics.json", "w") as f:
        json.dump(horizontal_diagnostics, f, indent=2)
except Exception as horizontal_exc:
    horizontal_status = (
        f"fail_open:{type(horizontal_exc).__name__}:{horizontal_exc}"
    )
    print("*** horizontal motion expert fail-open:", horizontal_status)

'''
    marker = "expert_diagnostics = {}\nexpert_status = \"not_run\""
    if marker not in base:
        raise RuntimeError("Astra marker not found in base finalizer")
    result = base.replace(
        marker,
        semantic_block + marker,
        1,
    )
    result = result.replace(
        "submission, expert_diagnostics = run_expert(\n"
        "        expert_queries,\n"
        "        copy.deepcopy(control_submission),",
        "before_astra = copy.deepcopy(submission)\n"
        "    submission, expert_diagnostics = run_expert(\n"
        "        expert_queries,\n"
        "        copy.deepcopy(submission),",
        1,
    )
    result = result.replace(
        "submission = copy.deepcopy(control_submission)\n"
        "    expert_status = (",
        "submission = before_astra\n"
        "    expert_status = (",
        1,
    )
    result = result.replace(
        "for task_id in submission:\n"
        "        for index, output in enumerate(submission[task_id]):\n"
        "            key = f\"{task_id}:{index}\"\n"
        "            if key in promoted_output_keys:\n",
        "protected_output_keys = (\n"
        "        set(promoted_output_keys) | set(horizontal_promoted_output_keys)\n"
        "    )\n"
        "    for task_id in submission:\n"
        "        for index, output in enumerate(submission[task_id]):\n"
        "            key = f\"{task_id}:{index}\"\n"
        "            if key in protected_output_keys:\n",
        1,
    )
    result = result.replace(
        '    "expert status:", expert_status,\n'
        '    "pixel status:", pixel_status,',
        '    "horizontal status:", horizontal_status,\n'
        '    "expert status:", expert_status,\n'
        '    "pixel status:", pixel_status,',
        1,
    )
    required = (
        "horizontal_predict_candidates",
        "before_astra",
        "horizontal_promoted_output_keys",
        'horizontal_motion_diagnostics.json',
        "protected_output_keys",
    )
    missing = [token for token in required if token not in result]
    if missing:
        raise RuntimeError(f"finalizer patch missing: {missing}")
    return result


def build() -> dict:
    if _sha256(CONTROL) != CONTROL_SHA256:
        raise RuntimeError("control source hash changed")
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    astra = json.loads(ASTRA_SOURCE.read_text(encoding="utf-8"))
    candidate, base_checks = build_pixel_astra_notebook(control, astra)
    candidate = copy.deepcopy(candidate)
    finalizer = _source(candidate["cells"][12])
    candidate["cells"].insert(12, _horizontal_cell())
    candidate["cells"][13]["source"] = _patched_finalizer(
        finalizer
    ).splitlines(keepends=True)
    checks = {
        "base_pixel_astra_checks": all(base_checks.values()),
        "cell_count_15": len(candidate["cells"]) == 15,
        "horizontal_module_before_finalizer": (
            "%%writefile horizontal_motion_expert.py"
            in _source(candidate["cells"][12])
        ),
        "finalizer_after_horizontal": (
            _source(candidate["cells"][13]).index(
                "horizontal_predict_candidates"
            )
            < _source(candidate["cells"][13]).index(
                "from astra_bridge import run_expert"
            )
            < _source(candidate["cells"][13]).index(
                "decoder.run_pixel_supermajority_overlay()"
            )
        ),
        "diagnostics_exact": (
            _source(candidate["cells"][14])
            == _source(control["cells"][10])
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"semantic composite construction failed: {checks}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(candidate, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata = {
        "id": (
            "intoxicatinglips/"
            "arc2-woguoat-triple-pass-semantic-pixel-astra"
        ),
        "title": "ARC2 Woguoat Semantic Pixel Astra",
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
        "# ARC2 Woguoat Semantic Pixel Astra\n\n"
        "Private offline candidate over the verified `31.94` source.\n\n"
        "Execution order:\n"
        "1. exact global KGMon control;\n"
        "2. ID-blind demonstration-complete horizontal framed-object expert;\n"
        "3. fail-open Astra structural expert;\n"
        "4. hierarchical pixel guard only on outputs not protected by either "
        "expert.\n\n"
        "All experts keep `attempt_1` unchanged. The horizontal expert is "
        "protected from the pixel overlay. No remote authorization is created.\n",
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
            "public_paired_delta": 2.5,
            "public_gains": [
                "0934a4d8_0",
                "3dc255db_0",
                "b5ca7ac4_0",
            ],
            "public_losses": [],
            "semantic_expert_independent_seed_gains": 3,
            "semantic_expert_independent_seed_losses": 0,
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

