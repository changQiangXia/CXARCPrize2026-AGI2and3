"""Validate the private exact control for the verified 31.94 triplet."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_exact"
NOTEBOOK = CANDIDATE / "source.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
REPORT = ROOT / "research" / "ARC2_WOGUOAT_TRIPLE_PASS_EXACT_VALIDATION.json"
EXPECTED_SHA256 = (
    "97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb"
)


def validate() -> dict:
    notebook_bytes = NOTEBOOK.read_bytes()
    notebook_sha256 = hashlib.sha256(notebook_bytes).hexdigest()
    notebook = json.loads(notebook_bytes)
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    source = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    )
    checks = {
        "source_sha256_exact": notebook_sha256 == EXPECTED_SHA256,
        "cell_count_11": len(notebook["cells"]) == 11,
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
        "patch_kernel_exact": metadata.get("kernel_sources")
        == ["sorokin/pip-install-unsloth-flash-patch"],
        "no_embedded_credentials": "KAGGLE_API_TOKEN" not in source,
        "twelve_hour_rerun_limit": "12 * 3600" in source,
        "commit_limit": "32 * 60" in source,
        "four_worker_default": 'ARC_N_WORKERS", "4"' in source,
        "triple_pass_scheduler": "tail_done" in source
        and "second TTT run" in source,
        "selection_present": "run_selection_algo" in source,
        "submission_writer_present": '"submission.json"' in source,
    }
    report = {
        "schema_version": 1,
        "candidate": str(CANDIDATE),
        "notebook_sha256": notebook_sha256,
        "notebook_bytes": len(notebook_bytes),
        "public_score": 31.94,
        "checks": checks,
        "failed": sorted(
            key for key, value in checks.items() if not value
        ),
        "ok": all(checks.values()),
        "claim_boundary": (
            "Exact source and packaging validation only. It does not prove "
            "worker admission, hidden execution, or score uplift."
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
