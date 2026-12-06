"""Validate the local same-source v3 control artifact."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    sha256,
    source,
)
from src.build_arc3_nonregressive_candidate import (
    build_notebook as build_treatment_notebook,
)
from src.build_arc3_nonregressive_v3_control import (
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_notebook as build_control_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_NONREGRESSIVE_V3_CONTROL_READINESS.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    expected_notebook = compress_writefile_cells(build_control_notebook())
    control = build_control_notebook()
    treatment = build_treatment_notebook()
    control_cells = [source(cell) for cell in control["cells"]]
    treatment_cells = [source(cell) for cell in treatment["cells"]]
    differing = [
        index
        for index, (left, right) in enumerate(
            zip(control_cells, treatment_cells)
        )
        if left != right
    ]
    text = "\n".join(control_cells)
    checks = {
        "kernel_id_matches": metadata.get("id") == KERNEL_ID,
        "kernel_title_matches": metadata.get("title") == KERNEL_TITLE,
        "metadata_private": bool(metadata.get("is_private")),
        "default_profile_is_v3": (
            '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "v3")'
            in text
        ),
        "default_profile_is_not_safe": (
            '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "safe")'
            not in text
        ),
        "exactly_two_cells_differ_from_treatment": (
            len(control_cells) == len(treatment_cells)
            and len(differing) == 2
        ),
        "manifest_difference_contract_matches": (
            manifest["difference_contract"]["differing_cell_indices"]
            == differing
        ),
        "notebook_matches_generator": notebook == expected_notebook,
        "notebook_hash_matches_manifest": (
            manifest["files"]["notebook"]["sha256"]
            == sha256(notebook_path)
        ),
        "metadata_hash_matches_manifest": (
            manifest["files"]["metadata"]["sha256"]
            == sha256(metadata_path)
        ),
        "below_upload_limit": (
            notebook_path.stat().st_size < 1_000_000
            and manifest["upload"]["below_limit"] is True
        ),
        "no_push_or_run_authorized": not any(
            manifest["authorization"].values()
        ),
    }
    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "notebook_sha256": sha256(notebook_path),
        "notebook_bytes": notebook_path.stat().st_size,
        "differing_cell_indices": differing,
        "authorization": manifest["authorization"],
        "claim_boundary": (
            "Local same-source control readiness only. No kernel push, remote "
            "dev run, score, or competition submission occurred."
        ),
    }
    destination = output or DEFAULT_OUTPUT
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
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
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
