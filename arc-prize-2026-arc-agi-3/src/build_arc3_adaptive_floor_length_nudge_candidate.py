"""Build adaptive-floor v1 with the correct truncated-reasoning retry nudge."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_adaptive_floor_candidate import (
    _adaptive_activation_source,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_adaptive_floor"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_memory_v3_adaptive_floor.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_length_nudge"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_length_nudge.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge"
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Length Nudge"
PATCH_BEFORE = "                truncated_tool_call = False\n"
PATCH_AFTER = (
    "                truncated_tool_call = (\n"
    '                    str(result.finish_reason or "").strip() == "length"\n'
    "                )\n"
)


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _source_patch_cell_source() -> str:
    return (
        "# Mark pure reasoning truncation for the existing shorter retry nudge.\n"
        "from pathlib import Path as _length_nudge_pathlib\n"
        "_length_nudge_path = (\n"
        "    BUNDLE_DIR\n"
        '    / "src/ARC3-Inference/inference/agent/tool_agent.py"\n'
        ")\n"
        "_length_nudge_text = _length_nudge_pathlib(\n"
        "    _length_nudge_path\n"
        ").read_text(encoding=\"utf-8\")\n"
        "_length_nudge_before = "
        + repr(PATCH_BEFORE)
        + "\n"
        "_length_nudge_after = "
        + repr(PATCH_AFTER)
        + "\n"
        "if _length_nudge_text.count(_length_nudge_before) != 1:\n"
        "    raise RuntimeError(\n"
        '        "expected one truncated_tool_call initialization"\n'
        "    )\n"
        "_length_nudge_pathlib(_length_nudge_path).write_text(\n"
        "    _length_nudge_text.replace(\n"
        "        _length_nudge_before,\n"
        "        _length_nudge_after,\n"
        "        1,\n"
        "    ),\n"
        '    encoding="utf-8",\n'
        ")\n"
        'print("ARC3_LENGTH_NUDGE_PATCH_APPLIED", flush=True)\n'
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "adaptive-floor control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor",
        "# ARC3 Memory V3 Adaptive Floor Length Nudge",
    )
    title += (
        "\nThis treatment keeps the exact adaptive-floor controller and fixes "
        "one existing retry classification: any output-limit response, not only "
        "a malformed truncated tool call, receives the shorter-reasoning tool-"
        "call retry prompt. No model, scheduler, vision, or scoring policy is "
        "changed.\n"
    )
    cells[0]["source"] = lines(title)
    patch_application_index = next(
        index
        for index, cell in enumerate(cells)
        if "harness patch applied successfully" in source(cell)
    )
    cells.insert(
        patch_application_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_source_patch_cell_source()),
        },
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
        raise RuntimeError("length nudge must add exactly one cell")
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
        "# ARC3 Memory V3 Adaptive Floor Length Nudge\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Treatment: classify every `finish_reason=length` response for the "
        "existing shorter-reasoning retry prompt\n"
        "- No new model, prompt block, guard, scheduler, or image policy\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Motivation: adaptive v1 produced 5 length-truncated zero-tool "
        "responses, each consuming 12,288 completion tokens; two occurred at "
        "separate points in `re86`. The existing shorter-reasoning retry prompt "
        "was reachable only for malformed tool calls, so pure reasoning "
        "truncation received the weaker generic retry.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": "intoxicatinglips/arc3-memory-v3-adaptive-floor",
            "version": 1,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "truncated_reasoning_retry_nudge",
            "target": "ARC3-Inference/inference/agent/tool_agent.py",
            "before": PATCH_BEFORE,
            "after": PATCH_AFTER,
            "adaptive_length_no_tool_calls": 5,
            "adaptive_total_output_limit_completion_tokens": 61_440,
            "adaptive_re86_length_no_tool_calls": 2,
            "per_response_completion_tokens": 12_288,
        },
        "preserved": {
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
            "One retry-classification fix. No remote dev or score exists for "
            "the length-nudge candidate."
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
