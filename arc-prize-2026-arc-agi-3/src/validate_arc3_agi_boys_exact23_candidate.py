"""Validate the exact 23-cell AGI Boys v83 reproduction control."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.audit_arc3_agi_boys_notebook import (
    _canonical_source_hash,
    _cell_sources,
    _setup_env_block,
)
from src.build_arc3_agi_boys_exact23_candidate import (
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    PUBLIC_CANONICAL_SHA256,
    PUBLIC_NOTEBOOK,
    PUBLIC_NOTEBOOK_SHA256,
    build,
    sha256,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_EXACT23_VALIDATION.json"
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
    public = json.loads(PUBLIC_NOTEBOOK.read_text(encoding="utf-8"))
    candidate = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    output_clear = all(
        not cell.get("outputs")
        and cell.get("execution_count") is None
        for cell in candidate["cells"]
        if cell.get("cell_type") == "code"
    )
    try:
        nbformat.validate(nbformat.from_dict(candidate))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False
    checks = {
        "public_hash_unchanged": sha256(PUBLIC_NOTEBOOK)
        == PUBLIC_NOTEBOOK_SHA256,
        "public_cell_count_23": len(public["cells"]) == 23,
        "candidate_cell_count_23": len(candidate["cells"]) == 23,
        "cell_sources_exact": _cell_sources(candidate)
        == _cell_sources(public),
        "canonical_source_hash_exact": _canonical_source_hash(candidate)
        == PUBLIC_CANONICAL_SHA256,
        "setup_env_exact": _setup_env_block(
            _cell_sources(candidate)[4]
        )
        == _setup_env_block(_cell_sources(public)[4]),
        "outputs_removed": output_clear,
        "candidate_matches_builder": candidate
        == json.loads(
            json.dumps(
                build.__globals__["_sanitized_notebook"](),
                ensure_ascii=False,
                separators=(",", ":"),
            )
        ),
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "notebook_under_upload_limit": notebook_path.stat().st_size
        < 1_000_000,
        "manifest_upstream_hash": manifest["upstream"]["source_sha256"]
        == PUBLIC_NOTEBOOK_SHA256,
        "manifest_canonical_hash": manifest["upstream"][
            "canonical_cell_source_sha256"
        ]
        == PUBLIC_CANONICAL_SHA256,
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
        "canonical_cell_source_sha256": _canonical_source_hash(candidate),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "promotion_status": manifest.get("promotion_status"),
        "claim_boundary": (
            "Static source and packaging validation only. It does not prove "
            "worker admission, cold-start success, or hidden score."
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
