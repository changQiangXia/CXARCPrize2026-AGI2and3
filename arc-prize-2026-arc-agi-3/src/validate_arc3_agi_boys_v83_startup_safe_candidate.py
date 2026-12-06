"""Validate exact23 plus startup-only reliability patches."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import source
from src.build_arc3_agi_boys_v83_startup_safe_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_notebook,
    sha256,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_V83_STARTUP_SAFE_VALIDATION.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control["cells"], notebook["cells"])
        )
        if source(left) != source(right)
    ]
    cells = [source(cell) for cell in notebook["cells"]]
    setup = cells[4]
    launcher = cells[12]
    benchmark = cells[20]
    all_source = "\n".join(cells)
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False
    checks = {
        "control_hash_unchanged": sha256(CONTROL_NOTEBOOK) == CONTROL_SHA256,
        "candidate_cell_count_23": len(cells) == 23,
        "only_startup_launcher_and_benchmark_changed": changed == [4, 12, 20],
        "candidate_matches_builder": notebook == build_notebook(),
        "startup_timeout_3300": (
            'ARC3_SERVER_STARTUP_TIMEOUT_S", "3300"' in setup
        ),
        "http_retry_3300": (
            "ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '3300'" in setup
        ),
        "serving_sitecustomize_isolated": (
            'env["PYTHONPATH"] = str(clean_py_dir)' in launcher
            and "sitecustomize.py" in launcher
        ),
        "serving_host_driver_replaced": (
            '"stub" not in str(path).lower()' in launcher
            and 'link_name in ("libcuda.so", "libcuda.so.1")' in launcher
        ),
        "serving_glvnd_paths": (
            "/usr/local/nvidia/lib64:/usr/lib/x86_64-linux-gnu:"
            in launcher
        ),
        "gateway_wait_3600": "timeout_s: float = 3600.0" in benchmark,
        "start_reset_retry_4": "GW_ATTEMPTS = 4" in benchmark,
        "game_list_retry_5": "for _gw_attempt in range(1, 6):" in benchmark,
        "deadline_guard": "_latest_end = NOTEBOOK_START_EPOCH" in benchmark,
        "harness_patch_unchanged": (
            source(control["cells"][2]) == cells[2]
        ),
        "model_setup_unchanged_except_timeouts": (
            "MODEL_DIR" in setup
            and "intel-qwen3.8-flash-next" in setup
            and "setup_env = {" in setup
        ),
        "no_new_cells": len(notebook["cells"]) == len(control["cells"]),
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "no_competition_submit_call": (
            "competitions submit" not in all_source
            and "competition_submit(" not in all_source
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_SHA256,
        "manifest_changed_cells": manifest["single_treatment"][
            "changed_cell_indices"
        ]
        == [4, 12, 20],
        "manifest_notebook_hash": manifest["files"]["notebook"]["sha256"]
        == sha256(notebook_path),
        "manifest_metadata_hash": manifest["files"]["metadata"]["sha256"]
        == sha256(metadata_path),
        "manifest_readme_hash": manifest["files"]["readme"]["sha256"]
        == sha256(readme_path),
        "artifact_does_not_grant_remote_actions": all(
            value is False
            for value in manifest["authorization"].values()
        ),
        "nbformat_valid": nbformat_valid,
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(candidate_dir),
        "notebook_sha256": sha256(notebook_path),
        "notebook_bytes": notebook_path.stat().st_size,
        "changed_cell_indices": changed,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "promotion_status": manifest.get("promotion_status"),
        "claim_boundary": (
            "Static startup patch contract only. Worker admission and "
            "cold-start behavior remain unmeasured."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
