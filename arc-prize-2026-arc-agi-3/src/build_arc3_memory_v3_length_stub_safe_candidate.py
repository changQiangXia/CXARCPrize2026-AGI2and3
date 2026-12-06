"""Build H70: memory-v3 with only length retry and dead-reasoning stub."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_pure_summary_current"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_pure_summary_current.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "e8f0ec74774fda40750ee5d64d2804712fda9444f0bf97ac9c3270c86fa95763"
)
BASE_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_startup_hardened"
BASE_NOTEBOOK = BASE_DIR / "arc3_memory_v3_startup_hardened.ipynb"
BASE_NOTEBOOK_SHA256 = (
    "fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_length_stub_safe"
NOTEBOOK_NAME = "arc3_length_stub_safe.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-length-stub-safe"
KERNEL_TITLE = "ARC3 Memory V3 Length Stub Safe"


def _activation_source() -> str:
    return (
        "# Activate only the dead-reasoning context stub.\n"
        "import os as _length_stub_os\n"
        '_length_stub_os.environ["ARC3_STUB_DEAD_REASONING"] = "1"\n'
        'print("ARC3_LENGTH_STUB_STATUS", {"enabled": True}, flush=True)\n'
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "pure-summary control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    if sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError(
            "startup-hardened base hash changed: "
            f"{sha256(BASE_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    summary_patch_indexes = [
        index
        for index, cell in enumerate(cells)
        if (
            "ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED" in source(cell)
            or "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED" in source(cell)
        )
    ]
    if summary_patch_indexes != [8, 9]:
        raise RuntimeError(
            f"unexpected summary patch indexes: {summary_patch_indexes}"
        )
    for index in reversed(summary_patch_indexes):
        cells.pop(index)
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_PURE_SUMMARY_STATUS" in source(cell)
    ]
    if len(activation_matches) != 1:
        raise RuntimeError("expected one summary activation cell")
    cells[activation_matches[0]]["source"] = lines(_activation_source())
    title = source(cells[0])
    marker = "# ARC3 Memory V3 Pure Summary Current"
    if title.count(marker) != 1:
        raise RuntimeError("expected one pure-summary title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Memory V3 Length Stub Safe", 1)
        + (
            "\nThis low-risk branch preserves startup-hardened memory-v3 and "
            "adds only the length-response retry patch and dead-reasoning stub. "
            "Summary, handoff, CURRENT repair, and adaptive control are off.\n"
        )
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "docker_image": RTX_DOCKER_IMAGE,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    readme_path = output_dir / "README.md"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path, readme_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]) - 2:
        raise RuntimeError("length-stub branch must remove two summary patches")
    if _memory_source(notebook) != _memory_source(base):
        raise RuntimeError("solved-memory module changed")
    if _policy_spans(notebook) != _policy_spans(base):
        raise RuntimeError("gameplay policy spans changed")
    if _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    ) != _extract_uncompressed_writefile_hash(
        base,
        "/kaggle/harness-changes.patch",
    ):
        raise RuntimeError("embedded harness patch changed")
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC3 Memory V3 Length Stub Safe\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Policy base: `intoxicatinglips/arc3-memory-v3-startup-hardened`\n"
        f"- Base SHA-256: `{BASE_NOTEBOOK_SHA256}`\n"
        "- Added: length retry patch and dead-reasoning stub only\n"
        "- Summary replacement, summary prompt, CURRENT repair, and adaptive "
        "control are absent\n"
        "- No push, remote dev, or competition submission is authorized\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "source_control": {
            "kernel": "intoxicatinglips/arc3-memory-v3-pure-summary-current",
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "policy_base": {
            "kernel": "intoxicatinglips/arc3-memory-v3-startup-hardened",
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
        },
        "change": {
            "name": "length_retry_and_dead_reasoning_stub",
            "length_patch": True,
            "dead_reasoning_stub": True,
            "summary_enabled": False,
            "adaptive_enabled": False,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "readme": {
                "path": str(readme_path),
                "sha256": sha256(readme_path),
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Low-risk length/stub branch only. No remote dev or score exists."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output_dir, force=args.force)
    print(
        json.dumps(
            {
                "candidate": manifest["candidate"],
                "notebook_sha256": manifest["files"]["notebook"]["sha256"],
                "notebook_bytes": manifest["upload"]["notebook_bytes"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
