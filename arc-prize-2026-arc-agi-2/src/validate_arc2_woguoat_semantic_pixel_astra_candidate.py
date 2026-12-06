"""Validate the semantic, Astra, and guarded-pixel ARC2 candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
CONTROL = (
    ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_exact" / "source.ipynb"
)
HORIZONTAL_MODULE = ROOT / "src" / "arc2_horizontal_motion_expert.py"
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_semantic_pixel_astra"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
REPORT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_SEMANTIC_PIXEL_ASTRA_VALIDATION.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def validate() -> dict:
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    candidate = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    decoder = _source(candidate["cells"][4])
    horizontal = _source(candidate["cells"][12])
    finalizer = _source(candidate["cells"][13])
    all_source = "\n".join(_source(cell) for cell in candidate["cells"])
    nbformat.validate(candidate)
    compiled = []
    for index in (3, 4, 5, 6, 7, 9, 10, 11, 12):
        source = _source(candidate["cells"][index])
        first, body = source.split("\n", 1)
        if not first.startswith("%%writefile "):
            raise RuntimeError(f"cell {index} is not %%writefile")
        compile(body, f"<cell-{index}>", "exec")
        compiled.append(index)
    compile(finalizer, "<finalizer>", "exec")
    horizontal_body = horizontal.split("\n", 1)[1].rstrip() + "\n"
    expected_horizontal = HORIZONTAL_MODULE.read_text(encoding="utf-8")
    checks = {
        "control_cells_11": len(control["cells"]) == 11,
        "candidate_cells_15": len(candidate["cells"]) == 15,
        "nbformat_valid": True,
        "control_prefix_exact_except_decoder": all(
            _source(control["cells"][index])
            == _source(candidate["cells"][index])
            for index in range(9)
            if index != 4
        ),
        "horizontal_module_exact": horizontal_body == expected_horizontal,
        "decoder_pixel_overlay_present": (
            "def run_pixel_supermajority_overlay(" in decoder
        ),
        "horizontal_before_astra": (
            finalizer.index("horizontal_predict_candidates")
            < finalizer.index("from astra_bridge import run_expert")
        ),
        "astra_before_pixel": (
            finalizer.index("from astra_bridge import run_expert")
            < finalizer.index("decoder.run_pixel_supermajority_overlay()")
        ),
        "horizontal_protected": (
            "horizontal_promoted_output_keys" in finalizer
            and "protected_output_keys" in finalizer
        ),
        "attempt1_preserved": 'after["attempt_1"] == before["attempt_1"]'
        in finalizer,
        "fail_open_present": (
            "horizontal motion expert fail-open" in finalizer
            and "Astra expert fail-open" in finalizer
            and "pixel overlay fail-open" in finalizer
        ),
        "no_task_ids_in_horizontal_expert": all(
            token not in horizontal
            for token in ("0934a4d8", "b5ca7ac4", "3dc255db")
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
        "authorization_closed": all(
            value is False
            for value in manifest["authorization"].values()
        ),
    }
    report = {
        "schema_version": 1,
        "control": str(CONTROL),
        "candidate": str(CANDIDATE),
        "control_sha256": _sha256(CONTROL),
        "treatment_sha256": _sha256(NOTEBOOK),
        "compiled_writefile_cells": compiled,
        "checks": checks,
        "failed": sorted(
            name for name, ok in checks.items() if not ok
        ),
        "ok": all(checks.values()),
        "claim_boundary": (
            "Static candidate validation only. Local replay is separate; no "
            "hidden-score claim or remote authorization."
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

