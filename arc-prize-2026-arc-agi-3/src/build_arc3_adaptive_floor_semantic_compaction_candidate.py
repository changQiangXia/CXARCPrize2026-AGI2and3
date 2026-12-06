"""Build dead-reasoning H58 with rolling semantic-summary compaction."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_dead_reasoning_candidate import (
    _dead_reasoning_activation_source,
)
from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_dead_reasoning"
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_dead_reasoning.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_semantic_compaction"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_semantic_compaction.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction"
)
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Semantic Compaction"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _semantic_compaction_activation_source() -> str:
    text = _dead_reasoning_activation_source()
    marker = (
        '    "ARC3_STUB_DEAD_REASONING": "1",\n'
        "})\n"
    )
    replacement = (
        '    "ARC3_STUB_DEAD_REASONING": "1",\n'
        '    "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",\n'
        '    "ARC3_SUMMARY_TURN_CONTEXT": "1",\n'
        '    "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",\n'
        '    "ARC3_SUMMARY_REPLACES_HISTORY": "0",\n'
        '    "ARC3_SUMMARY_ENABLE_THINKING": "0",\n'
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n'
        "})\n"
    )
    text = _replace_once(text, marker, replacement)
    text = _replace_once(
        text,
        'print(\n    "ARC3_DEAD_REASONING_STATUS",',
        'print(\n'
        '    "ARC3_SEMANTIC_COMPACTION_STATUS",\n'
        '    {\n'
        '        "installed": True,\n'
        '        "summary_interval_tokens": 8192,\n'
        '        "summary_enable_thinking": False,\n'
        '        "summary_max_gen_tokens": 12288,\n'
        '        "drain_stop_at_summaries": True,\n'
        '        "replace_history": False,\n'
        "    },\n"
        "    flush=True,\n"
        ")\n"
        'print(\n    "ARC3_DEAD_REASONING_STATUS",',
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "dead-reasoning control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Dead Reasoning",
        "# ARC3 Memory V3 Adaptive Floor Semantic Compaction",
    )
    title += (
        "\nThis treatment preserves H58's length diagnosis and dead-reasoning "
        "stub, then enables the frozen harness's rolling summary mechanism. "
        "Every 8,192 newly appended context tokens the model records a semantic "
        "checkpoint. Normal draining may stop at that checkpoint instead of "
        "discarding an arbitrary span. Existing history is not replaced "
        "immediately; the summary is an eviction boundary, not a second policy.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_DEAD_REASONING_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _semantic_compaction_activation_source() + "\n"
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
        raise RuntimeError("semantic compaction must not add cells")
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
        "# ARC3 Memory V3 Adaptive Floor Semantic Compaction\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning`\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Treatment: 8,192-token rolling summary interval\n"
        "- Drain may stop at a summary checkpoint\n"
        "- Summary does not immediately replace all history\n"
        "- Summary thinking is disabled; output cap is frozen at 12,288 tokens\n"
        "- H58 dead-reasoning repair remains byte-exact\n"
        "- No model, scheduler, vision, guard, or gameplay-policy change\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Motivation: public discussion `752191` reports a 9.24 to 63.08 mean\n"
        "RHAE change when summary compaction replaced direct truncation on four\n"
        "public games. That evidence is single-run and uses another model, so\n"
        "this candidate treats summaries as a pre-registered experiment rather\n"
        "than a confirmed gain. The frozen harness already implements the\n"
        "mechanism and the adaptive context controller already emits the drain\n"
        "signals it uses.\n",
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
                "arc3-memory-v3-adaptive-floor-dead-reasoning"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "rolling_semantic_compaction",
            "env": {
                "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",
                "ARC3_SUMMARY_TURN_CONTEXT": "1",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
                "ARC3_SUMMARY_REPLACES_HISTORY": "0",
                "ARC3_SUMMARY_ENABLE_THINKING": "0",
                "ARC3_SUMMARY_MAX_GEN": "12288",
            },
            "public_evidence": (
                "https://www.kaggle.com/competitions/"
                "arc-prize-2026-arc-agi-3/discussion/752191"
            ),
            "public_source_mean_rhae": {
                "direct_truncation": 9.24,
                "summary_compaction": 63.08,
            },
            "summary_trigger_exposure_proxy_at_8192": {
                "adaptive_floor_10_games": 267,
                "startup_control_10_games": 294,
                "combined_20_game_runs": 561,
                "method": (
                    "sum of positive consecutive prompt-token growth divided "
                    "by summary interval; not an exact trajectory replay"
                ),
            },
        },
        "preserved": {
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
            "Static and package validation only. The public effect comes from a "
            "different model and one run per configuration. No matched remote "
            "dev or score exists."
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
