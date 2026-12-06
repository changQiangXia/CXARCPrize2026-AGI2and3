"""Validate the exact triple-pass control plus frozen q=0.4 selection."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_exact"
CONTROL = CONTROL_DIR / "source.ipynb"
CONTROL_SHA256 = (
    "97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb"
)
CANDIDATE = (
    ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_rank_fused"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
REPORT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_TRIPLE_PASS_RANK_FUSED_VALIDATION.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def _compile_written_cells(notebook: dict) -> list[int]:
    compiled = []
    for index in (3, 4, 5, 6, 7):
        source = _source(notebook["cells"][index])
        first, body = source.split("\n", 1)
        if not first.startswith("%%writefile "):
            raise RuntimeError(f"cell {index} is not %%writefile")
        compile(body, f"<cell-{index}>", "exec")
        compiled.append(index)
    return compiled


def validate() -> dict:
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    candidate = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    changed = [
        index
        for index, (before, after) in enumerate(
            zip(control["cells"], candidate["cells"], strict=True)
        )
        if _source(before) != _source(after)
    ]
    decoder = _source(candidate["cells"][4])
    finalizer = _source(candidate["cells"][9])
    source_all = "\n".join(
        _source(cell) for cell in candidate["cells"]
    )
    checks = {
        "control_sha256_exact": _sha256(CONTROL) == CONTROL_SHA256,
        "control_cells_11": len(control["cells"]) == 11,
        "candidate_cells_11": len(candidate["cells"]) == 11,
        "only_cells_4_9_changed": changed == [4, 9],
        "treatment_hash_matches_manifest": (
            _sha256(NOTEBOOK) == manifest["treatment_sha256"]
        ),
        "ranked_kgmon_once": decoder.count("def ranked_kgmon(") == 1,
        "split_passes_once": decoder.count("def split_passes(") == 1,
        "rank_fusion_once": (
            decoder.count("def run_rank_fusion_selection_algo(") == 1
        ),
        "finalizer_uses_rank_fusion": (
            "run_rank_fusion_selection_algo(quantile=0.4)" in finalizer
        ),
        "old_final_selection_absent": (
            "decoder.run_selection_algo()" not in finalizer
        ),
        "scheduler_exact": _source(control["cells"][5])
        == _source(candidate["cells"][5]),
        "solver_exact": _source(control["cells"][6])
        == _source(candidate["cells"][6]),
        "starter_exact": _source(control["cells"][7])
        == _source(candidate["cells"][7]),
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
        "no_embedded_credentials": "KAGGLE_API_TOKEN" not in source_all,
        "under_upload_limit": NOTEBOOK.stat().st_size < 1_000_000,
    }
    compiled = _compile_written_cells(candidate)
    report = {
        "schema_version": 1,
        "control": str(CONTROL_DIR),
        "candidate": str(CANDIDATE),
        "control_sha256": CONTROL_SHA256,
        "treatment_sha256": _sha256(NOTEBOOK),
        "changed_cells": changed,
        "compiled_writefile_cells": compiled,
        "public_control_score": 31.94,
        "checks": checks,
        "failed": sorted(
            key for key, value in checks.items() if not value
        ),
        "ok": all(checks.values()),
        "claim_boundary": (
            "Static exact-cell and execution-package validation only. "
            "It does not estimate hidden gain or authorize dev."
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
