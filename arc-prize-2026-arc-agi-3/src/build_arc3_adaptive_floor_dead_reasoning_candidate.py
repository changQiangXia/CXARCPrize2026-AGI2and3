"""Build the length-nudge candidate with dead reasoning stubbed in context."""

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
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_length_nudge"
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_length_nudge.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "c66660ef590e14c1c7169b649fda511b1fd2fd4f45e4b53e636de2b39965706a"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_dead_reasoning"
NOTEBOOK_NAME = "arc3_adaptive_floor_dead_reasoning.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning"
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Dead Reasoning"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _dead_reasoning_activation_source() -> str:
    text = _adaptive_activation_source()
    marker = (
        '    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",\n'
        "})\n"
    )
    assignment = (
        '    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",\n'
        '    "ARC3_STUB_DEAD_REASONING": "1",\n'
        "})\n"
    )
    text = _replace_once(text, marker, assignment)
    text = _replace_once(
        text,
        'print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)\n',
        'print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)\n'
        "print(\n"
        '    "ARC3_DEAD_REASONING_STATUS",\n'
        '    {"installed": True, "enabled": "1"},\n'
        "    flush=True,\n"
        ")\n",
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "length-nudge control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Length Nudge",
        "# ARC3 Memory V3 Adaptive Floor Dead Reasoning",
    )
    title += (
        "\nThis treatment preserves the exact length-nudge retry classifier "
        "and adds one existing harness switch, ARC3_STUB_DEAD_REASONING. "
        "Reasoning-only replies that execute no tool are replaced with a short "
        "context stub while the full text remains in diagnostics. This prevents "
        "a 12,288-token truncated thought from being replayed into the retry "
        "context.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_ADAPTIVE_CONTEXT_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _dead_reasoning_activation_source() + "\n"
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
        raise RuntimeError("dead-reasoning treatment must not add cells")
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
        "# ARC3 Memory V3 Adaptive Floor Dead Reasoning\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge`\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single additive treatment: `ARC3_STUB_DEAD_REASONING=1`\n"
        "- H57's `finish_reason=length` classifier and shorter retry prompt remain exact\n"
        "- No model, scheduler, vision, guard, or gameplay policy change\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Motivation: adaptive-floor v1 had five length-truncated zero-tool "
        "responses costing 61,440 completion tokens. The next prompt retained "
        "about 12.9k additional tokens in two observed recoveries. Public "
        "discussion `743319` reports that retaining a no-action reply can make "
        "the model replay and imitate the same dead turn. The existing stub "
        "switch keeps diagnostics but removes that dead text from retry context. "
        "A matched request-log audit found 14 no-action responses across 1,720 "
        "responses, with median immediate prompt growth of 12,943 tokens.\n",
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
                "arc3-memory-v3-adaptive-floor-length-nudge"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "dead_reasoning_context_stub",
            "env": "ARC3_STUB_DEAD_REASONING",
            "value": "1",
            "adaptive_length_no_tool_calls": 5,
            "adaptive_length_completion_tokens": 61_440,
            "control_length_no_tool_calls": 7,
            "control_stop_no_tool_calls": 2,
            "public_full_p0_length_no_tool_calls": 1,
            "public_full_p0_stop_no_tool_calls": 7,
            "combined_dev_no_action_responses": 14,
            "combined_dev_length_no_action_responses": 12,
            "combined_dev_stop_no_action_responses": 2,
            "combined_dev_median_prompt_token_growth": 12_943,
            "combined_dev_max_prompt_token_growth": 13_363,
            "observed_retry_prompt_token_increases": [12_927, 12_959],
            "public_evidence": (
                "https://www.kaggle.com/competitions/"
                "arc-prize-2026-arc-agi-3/discussion/743319"
            ),
        },
        "preserved": {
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
            "Static and package validation only. No matched remote dev or score "
            "exists for the dead-reasoning candidate."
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
