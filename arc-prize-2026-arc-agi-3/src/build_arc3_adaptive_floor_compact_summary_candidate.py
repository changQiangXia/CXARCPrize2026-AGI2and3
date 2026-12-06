"""Build H60 with a compact, field-complete summary prompt."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_semantic_replacement_candidate import (
    _semantic_replacement_activation_source,
)
from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    COMPACT_SUMMARY_PROMPT_PREFIX,
    _source_patch_cell_source,
)
from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_semantic_replacement"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_semantic_replacement.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_compact_summary"
NOTEBOOK_NAME = "arc3_adaptive_floor_compact_summary.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-adaptive-floor-compact-summary"
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Compact Summary"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _compact_summary_activation_source() -> str:
    text = _semantic_replacement_activation_source()
    text = _replace_once(
        text,
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n',
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n'
        '    "ARC3_SUMMARY_PROMPT_PREFIX": '
        + repr(COMPACT_SUMMARY_PROMPT_PREFIX)
        + ",\n",
    )
    text = _replace_once(
        text,
        'print(\n    "ARC3_SEMANTIC_REPLACEMENT_STATUS",',
        'print(\n    "ARC3_COMPACT_SUMMARY_STATUS",\n'
        '    {"installed": True, "char_cap": 900, "fields": 7},\n'
        "    flush=True,\n"
        ")\n"
        'print(\n    "ARC3_SEMANTIC_REPLACEMENT_STATUS",',
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "semantic-replacement control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Semantic Replacement",
        "# ARC3 Memory V3 Adaptive Floor Compact Summary",
    )
    title += (
        "\nThis treatment keeps H60's summary-replaces-history policy and adds "
        "one compact summary contract: 7-10 bullets, no repeated facts, no raw "
        "board dumps, all seven continuation field classes, and a hard 900-"
        "character target.\n"
    )
    cells[0]["source"] = lines(title)
    length_patch_index = next(
        index
        for index, cell in enumerate(cells)
        if "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in source(cell)
    )
    cells.insert(
        length_patch_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_source_patch_cell_source()),
        },
    )
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_SEMANTIC_REPLACEMENT_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _compact_summary_activation_source() + "\n"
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
    if len(notebook["cells"]) != len(control["cells"]) + 1:
        raise RuntimeError("compact summary must add exactly one cell")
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
        "# ARC3 Memory V3 Adaptive Floor Compact Summary\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: compact field-complete summary prompt\n"
        "- H60 summary-replaces-history policy remains exact\n"
        "- No model, scheduler, vision, guard, or gameplay-policy change\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Local Qwen3-1.7B surrogate: fact recall +10.56pp and field coverage\n"
        "+7.14pp versus the generic summary prompt, while mean summary length\n"
        "fell to 88.4% of generic. The model is a surrogate only.\n",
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
                "arc3-memory-v3-adaptive-floor-semantic-replacement"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "compact_structured_summary_prompt",
            "env": {
                "ARC3_SUMMARY_PROMPT_PREFIX": COMPACT_SUMMARY_PROMPT_PREFIX,
            },
            "char_target": 900,
            "required_fields": 7,
            "local_surrogate": {
                "model": "Qwen/Qwen3-1.7B",
                "cases": 4,
                "fact_recall_delta": 0.10555555555555562,
                "field_coverage_delta": 0.0714285714285714,
                "summary_length_ratio_vs_generic": 0.8844896476571014,
            },
        },
        "preserved": {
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
            "Local summary-prompt surrogate evidence only. No remote dev or "
            "score exists for the compact-summary candidate."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
