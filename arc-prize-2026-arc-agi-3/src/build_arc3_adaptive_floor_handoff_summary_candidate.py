"""Build H63: H62 with a seven-line handoff summary contract."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    COMPACT_SUMMARY_PROMPT_PREFIX,
    HANDOFF_SUMMARY_PROMPT_PREFIX,
)
from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_compact_summary"
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_compact_summary.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "fe3edd8afaab98d79f9e578d801441c0929c395b2de2b5f5ca8f5e1f96a54f3d"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_handoff_summary"
NOTEBOOK_NAME = "arc3_adaptive_floor_handoff_summary.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-summary"
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Handoff Summary"
DEV_EVAL = ROOT / "research" / "ARC3_SUMMARY_PROMPT_LOCAL_EVAL_CHECKPOINTS_20261029.json"
HOLDOUT_EVAL = (
    ROOT / "research" / "ARC3_SUMMARY_PROMPT_TRANSCRIPT_HOLDOUT_20261029.json"
)


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _summary_evidence() -> dict[str, Any]:
    dev = json.loads(DEV_EVAL.read_text(encoding="utf-8"))
    holdout = json.loads(HOLDOUT_EVAL.read_text(encoding="utf-8"))
    return {
        "local_dev_checkpoints": {
            "cases": dev["cases"],
            "games": dev["games"],
            "handoff_minus_compact": dev["pairwise"]["handoff_minus_compact"],
        },
        "public_transcript_holdout": {
            "cases": holdout["cases"],
            "games": holdout["games"],
            "handoff_minus_compact": holdout["pairwise"][
                "handoff_minus_compact"
            ],
        },
    }


def _patch_activation_cell(text: str) -> str:
    text = _replace_once(
        text,
        repr(COMPACT_SUMMARY_PROMPT_PREFIX) + ",",
        repr(HANDOFF_SUMMARY_PROMPT_PREFIX) + ",",
    )
    text = _replace_once(
        text,
        '    "ARC3_COMPACT_SUMMARY_STATUS",\n'
        '    {"installed": True, "char_cap": 900, "fields": 7},\n',
        '    "ARC3_HANDOFF_SUMMARY_STATUS",\n'
        '    {"installed": True, "char_cap": 900, "fields": 7},\n',
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "compact-summary control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Compact Summary",
        "# ARC3 Memory V3 Adaptive Floor Handoff Summary",
    )
    title += (
        "\nThis treatment keeps H62's replacement and summary boundaries "
        "exactly while changing only the summary prompt to a fixed seven-field "
        "handoff card: CURRENT, VERIFIED, REFUTED, OPEN, PLAN, BUDGET, LIMITS.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "ARC3_COMPACT_SUMMARY_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _patch_activation_cell(source(cells[activation_index]))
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
        raise RuntimeError("handoff summary must not add notebook cells")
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
    evidence = _summary_evidence()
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
        "# ARC3 Memory V3 Adaptive Floor Handoff Summary\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-adaptive-floor-compact-summary`\n"
        f"- Control notebook SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: fixed seven-field handoff summary contract\n"
        "- H60 replacement, H59 summary boundaries, adaptive floor, and "
        "gameplay policy remain exact\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Local Qwen3-1.7B evidence against H62:\n\n"
        "- 40 recorded dev checkpoints, 10 game clusters: fact recall "
        "`+11.31pp`, field coverage `+32.14pp`, length ratio `0.784`;\n"
        "- 25 public transcript holdouts, one per game: fact recall "
        "`+12.27pp`, field coverage `+44.57pp`, length ratio `0.987`.\n\n"
        "Both game-cluster bootstrap intervals are positive. These are "
        "surrogate prompt-quality results, not score evidence.\n",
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
                "arc3-memory-v3-adaptive-floor-compact-summary"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "fixed_field_handoff_summary_prompt",
            "env": {
                "ARC3_SUMMARY_PROMPT_PREFIX": HANDOFF_SUMMARY_PROMPT_PREFIX,
            },
            "char_target": 900,
            "required_fields": 7,
            "local_surrogate": evidence,
        },
        "preserved": {
            "compact_summary_control_notebook": True,
            "semantic_replacement_treatment_exact": True,
            "dead_reasoning_treatment_exact": True,
            "length_nudge_source_patch_exact": True,
            "adaptive_floor_module_exact": True,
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
            "Local summary-prompt evidence only. No H62 or H63 remote dev "
            "exists, and no hidden-score improvement is claimed."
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
