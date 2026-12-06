"""Build H65: H64 with adaptive context/image control disabled."""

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
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_handoff_current"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_handoff_current.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "d660e4d8f51252f57a550005ad42e3f945c7859398bc7ffc13737f49b9c23116"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_summary_current_safe"
NOTEBOOK_NAME = "arc3_summary_current_safe.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-summary-current-safe"
KERNEL_TITLE = "ARC3 Memory V3 Summary Current Safe"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _deadapt_activation_cell(text: str) -> str:
    text = _replace_once(
        text,
        '    "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",\n',
        '    "ARC3_ADAPTIVE_CONTEXT_BUDGET": "0",\n',
    )
    text = _replace_once(
        text,
        '    "ARC3_HANDOFF_SUMMARY_STATUS",\n'
        '    {"installed": True, "char_cap": 900, "fields": 7},\n',
        '    "ARC3_DEADAPTED_SUMMARY_STATUS",\n'
        '    {"installed": True, "char_cap": 900, "fields": 7, '
        '"adaptive_context": False},\n',
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "handoff-current control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Handoff Current",
        "# ARC3 Memory V3 Summary Current Safe",
    )
    title += (
        "\nThis rescue candidate keeps the H57/H58/H59/H60/H63/H64 summary "
        "stack but disables the adaptive context, dynamic drain, and dynamic "
        "image controller whose parent package scored 0.00 online. Startup "
        "hardening and the original memory-v3 gameplay policy remain.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "ARC3_ADAPTIVE_CONTEXT_BUDGET" in source(cell)
        and "ARC3_HANDOFF_SUMMARY_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _deadapt_activation_cell(source(cells[activation_index]))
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
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("de-adaptation must not add or remove cells")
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
        "# ARC3 Memory V3 Summary Current Safe\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control source: H64 handoff-current notebook\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single safety change: disable adaptive context/image/drain control\n"
        "- Summary replacement, handoff prompt, CURRENT repair, startup "
        "hardening, solved memory, scheduler, and gameplay policy remain\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Reason: adaptive-floor v1 submission `57746633` scored `0.00` online. "
        "This candidate removes that controller before any further promotion.\n",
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
                "arc3-memory-v3-adaptive-floor-handoff-current"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_safety_change": {
            "name": "disable_adaptive_context_image_drain",
            "env": {"ARC3_ADAPTIVE_CONTEXT_BUDGET": "0"},
            "reason": (
                "The adaptive-floor package scored 0.00 online despite a "
                "six-win ten-game matched dev run."
            ),
        },
        "preserved": {
            "summary_replacement": True,
            "summary_boundaries": True,
            "handoff_summary_prompt": True,
            "current_normalizer": True,
            "dead_reasoning_stub": True,
            "length_nudge": True,
            "startup_hardening": True,
            "solved_memory_exact": True,
            "embedded_harness_patch_exact": True,
            "gameplay_policy_spans_exact": True,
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
            "De-adapted rescue candidate only. No remote dev or score exists."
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
