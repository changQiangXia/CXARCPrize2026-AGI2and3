"""Build H68: H66 with a 4096-token rolling-summary output cap."""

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
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_pure_summary_current_bounded"
NOTEBOOK_NAME = "arc3_pure_summary_current_bounded.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded"
KERNEL_TITLE = "ARC3 Memory V3 Pure Summary Current Bounded"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "pure-summary control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Pure Summary Current",
        "# ARC3 Memory V3 Pure Summary Current Bounded",
    )
    title += (
        "\nThis branch keeps H66 exact except for the rolling-summary output "
        "cap, reduced from 12,288 to 4,096 tokens.\n"
    )
    cells[0]["source"] = lines(title)
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_PURE_SUMMARY_STATUS" in source(cell)
    ]
    if len(activation_matches) != 1:
        raise RuntimeError("expected one pure-summary activation cell")
    activation_index = activation_matches[0]
    activation = source(cells[activation_index])
    activation = _replace_once(
        activation,
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n',
        '    "ARC3_SUMMARY_MAX_GEN": "4096",\n',
    )
    activation = _replace_once(
        activation,
        '        "summary_interval_tokens": 8192,\n',
        '        "summary_interval_tokens": 8192,\n'
        '        "summary_max_gen_tokens": 4096,\n',
    )
    cells[activation_index]["source"] = lines(activation)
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
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("bounded branch must not change cell count")
    if _memory_source(notebook) != _memory_source(control):
        raise RuntimeError("solved-memory module changed")
    if _policy_spans(notebook) != _policy_spans(control):
        raise RuntimeError("gameplay policy spans changed")
    if _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    ) != _extract_uncompressed_writefile_hash(
        control,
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
        "# ARC3 Memory V3 Pure Summary Current Bounded\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-pure-summary-current`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: `ARC3_SUMMARY_MAX_GEN=4096`\n"
        "- H66 replacement policy remains active; only the output cap changes\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Observed H63 summary completions were at most 384 tokens under the "
        "local Qwen proxy; a 4096-token cap retains a large safety margin while "
        "reducing the worst-case summary wall-clock from 12,288 tokens.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": "intoxicatinglips/arc3-memory-v3-pure-summary-current",
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "bounded_summary_output",
            "env": {"ARC3_SUMMARY_MAX_GEN": "4096"},
            "local_proxy": {
                "handoff_dev_max_completion_tokens": 384,
                "handoff_holdout_max_completion_tokens": 384,
            },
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
            "Summary output cap branch only. No remote dev or score exists."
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
