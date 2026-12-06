"""Validate the triple-pass plus pixel/Astra composite candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_exact"
CONTROL = CONTROL_DIR / "source.ipynb"
ASTRA_SOURCE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
CANDIDATE = (
    ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_pixel_astra"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
REPORT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_TRIPLE_PASS_PIXEL_ASTRA_VALIDATION.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def validate() -> dict:
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    astra = json.loads(ASTRA_SOURCE.read_text(encoding="utf-8"))
    candidate = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    decoder = _source(candidate["cells"][4])
    finalizer = _source(candidate["cells"][12])
    all_source = "\n".join(
        _source(cell) for cell in candidate["cells"]
    )
    nbformat.validate(candidate)
    compiled = []
    for index in (3, 4, 5, 6, 7, 9, 10, 11):
        source = _source(candidate["cells"][index])
        first, body = source.split("\n", 1)
        if not first.startswith("%%writefile "):
            raise RuntimeError(f"cell {index} is not %%writefile")
        compile(body, f"<cell-{index}>", "exec")
        compiled.append(index)
    compile(finalizer, "<finalizer>", "exec")
    checks = {
        "control_cells_11": len(control["cells"]) == 11,
        "candidate_cells_14": len(candidate["cells"]) == 14,
        "nbformat_valid": True,
        "control_prefix_exact_except_decoder": all(
            _source(control["cells"][index])
            == _source(candidate["cells"][index])
            for index in range(9)
            if index != 4
        ),
        "astra_modules_exact": all(
            _source(candidate["cells"][9 + offset])
            == _source(astra["cells"][7 + offset])
            for offset in range(3)
        ),
        "diagnostics_exact": (
            _source(candidate["cells"][13])
            == _source(control["cells"][10])
        ),
        "pixel_helpers_present": (
            "def pixel_supermajority(" in decoder
            and "def run_pixel_supermajority_overlay(" in decoder
        ),
        "pixel_overlay_present": (
            "decoder.run_pixel_supermajority_overlay()" in finalizer
        ),
        "expert_runs_before_pixel_merge": (
            finalizer.find("from astra_bridge import run_expert")
            < finalizer.find("decoder.run_pixel_supermajority_overlay()")
        ),
        "dynamic_expert_protection": (
            "promoted_output_keys" in finalizer
            and "if key in promoted_output_keys:" in finalizer
        ),
        "pixel_guard_id_blind": (
            "protected_tasks" not in decoder
            and "0934a4d8" not in decoder
        ),
        "pixel_fail_open": "decoder.run_selection_algo()" in finalizer,
        "astra_fail_open": (
            "from astra_bridge import run_expert" in finalizer
            and "Astra expert fail-open" in finalizer
        ),
        "attempt1_preserved": 'after["attempt_1"] == before["attempt_1"]'
        in finalizer,
        "submission_written_after_expert": (
            finalizer.rfind('with open("submission.json", "w")')
            > finalizer.find("from astra_bridge import run_expert")
        ),
        "manifest_hash_matches": (
            _sha256(NOTEBOOK) == manifest["treatment_sha256"]
        ),
        "metadata_private": metadata.get("is_private") is True,
        "metadata_gpu": metadata.get("enable_gpu") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_l4": metadata.get("machine_shape") == "NvidiaL4",
        "competition_exact": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "model_exact": metadata.get("model_sources")
        == [
            "sorokin/qwen3_4b_grids15_sft139/"
            "Transformers/bfloat16/1"
        ],
        "no_embedded_credentials": "KAGGLE_API_TOKEN" not in all_source,
        "under_upload_limit": NOTEBOOK.stat().st_size < 1_000_000,
    }
    report = {
        "schema_version": 1,
        "control": str(CONTROL_DIR),
        "candidate": str(CANDIDATE),
        "control_sha256": _sha256(CONTROL),
        "treatment_sha256": _sha256(NOTEBOOK),
        "compiled_writefile_cells": compiled,
        "checks": checks,
        "failed": sorted(
            key for key, value in checks.items() if not value
        ),
        "ok": all(checks.values()),
        "claim_boundary": (
            "Static source, cell-diff, and execution-package validation. "
            "It does not prove hidden score or authorize dev."
        ),
    }
    return report


def main() -> None:
    report = validate()
    REPORT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
