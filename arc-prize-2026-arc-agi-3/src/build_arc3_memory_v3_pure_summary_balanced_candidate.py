"""Build H69: H68 with a 12,288-token summary interval."""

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
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_pure_summary_current_bounded"
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_pure_summary_current_bounded.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "2af8ddac66135d6924cc9ea4031cad2a90927703eb95e67e8ef8747a4e4badc6"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_pure_summary_current_balanced"
NOTEBOOK_NAME = "arc3_pure_summary_current_balanced.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-pure-summary-current-balanced"
KERNEL_TITLE = "ARC3 Memory V3 Pure Summary Current Balanced"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "bounded-summary control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Pure Summary Current Bounded",
        "# ARC3 Memory V3 Pure Summary Current Balanced",
    )
    title += (
        "\nThis branch keeps H68's 4,096-token summary cap and changes only "
        "the rolling-summary interval from 8,192 to 12,288 tokens.\n"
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
        '    "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",\n',
        '    "ARC3_SUMMARY_INTERVAL_TOKENS": "12288",\n',
    )
    activation = _replace_once(
        activation,
        '        "summary_interval_tokens": 8192,\n',
        '        "summary_interval_tokens": 12288,\n',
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
        raise RuntimeError("balanced branch must not change cell count")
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
        "# ARC3 Memory V3 Pure Summary Current Balanced\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: summary interval `8192 -> 12288`\n"
        "- Summary output cap remains `4096`\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Recorded startup-base proxy: 10-game summary exposure falls from 234 "
        "to 168 estimated triggers while retaining frequent compaction.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": (
                "intoxicatinglips/"
                "arc3-memory-v3-pure-summary-current-bounded"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "balanced_summary_interval",
            "env": {"ARC3_SUMMARY_INTERVAL_TOKENS": "12288"},
            "exposure_proxy": {
                "startup_10_games_8192": 234,
                "startup_10_games_12288": 168,
                "ratio": 168 / 234,
                "max_per_game_8192": 30,
                "max_per_game_12288": 21,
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
            "Balanced summary interval branch only. No remote dev or score "
            "exists."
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
