"""Validate the stable-seed Koushik/V23 candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from src.build_arc2_koushik_v23_stable_seed_candidate import (
    NOTEBOOK_NAME,
    build_metadata,
    build_notebook,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(output_dir: Path) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    for path in (notebook_path, metadata_path, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_notebook, checks = build_notebook()
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)
    checks = {
        **checks,
        "notebook_matches_builder": (
            json.dumps(notebook, sort_keys=True)
            == json.dumps(expected_notebook, sort_keys=True)
        ),
        "metadata_matches_builder": metadata == build_metadata(),
        "kernel_id_exact": metadata.get("id")
        == "intoxicatinglips/arc2-koushik-v1-astra-structural-v23-stable-seed",
        "attempt1_guard_present": "attempt_1" in joined,
        "under_one_megabyte": notebook_path.stat().st_size < 1_000_000,
        "manifest_notebook_hash": (
            manifest["files"]["notebook"]["sha256"]
            == _sha(notebook_path)
        ),
        "manifest_metadata_hash": (
            manifest["files"]["metadata"]["sha256"]
            == _sha(metadata_path)
        ),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "kernel_id": metadata.get("id"),
        "notebook_sha256": _sha(notebook_path),
        "metadata_sha256": _sha(metadata_path),
        "manifest_sha256": _sha(manifest_path),
        "notebook_bytes": notebook_path.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = validate(args.output_dir)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
