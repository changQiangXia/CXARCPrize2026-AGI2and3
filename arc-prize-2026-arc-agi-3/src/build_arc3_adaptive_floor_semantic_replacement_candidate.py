"""Build the public-parity replacement arm from conservative H59."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_semantic_compaction_candidate import (
    _semantic_compaction_activation_source,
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
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_semantic_compaction"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_semantic_compaction.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_semantic_replacement"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_semantic_replacement.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement"
)
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Semantic Replacement"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _semantic_replacement_activation_source() -> str:
    text = _semantic_compaction_activation_source()
    text = _replace_once(
        text,
        '    "ARC3_SUMMARY_REPLACES_HISTORY": "0",\n',
        '    "ARC3_SUMMARY_REPLACES_HISTORY": "1",\n',
    )
    text = _replace_once(
        text,
        '        "replace_history": False,\n',
        '        "replace_history": True,\n',
    )
    text = _replace_once(
        text,
        'print(\n    "ARC3_SEMANTIC_COMPACTION_STATUS",',
        'print(\n    "ARC3_SEMANTIC_REPLACEMENT_STATUS",',
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "semantic-compaction control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Semantic Compaction",
        "# ARC3 Memory V3 Adaptive Floor Semantic Replacement",
    )
    title += (
        "\nThis public-parity treatment keeps H59's 8,192-token summary "
        "schedule and changes only one policy: after a usable summary, the "
        "summarized history is replaced by the summary request/reply. This "
        "matches the reference study's harness_summary loss policy more closely "
        "than H59's summary-boundary drain.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_SEMANTIC_COMPACTION_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _semantic_replacement_activation_source() + "\n"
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
        raise RuntimeError("semantic replacement must not add cells")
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
        "# ARC3 Memory V3 Adaptive Floor Semantic Replacement\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction`\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single additive treatment: `ARC3_SUMMARY_REPLACES_HISTORY=1`\n"
        "- 8,192-token summary schedule and all H59 settings remain exact\n"
        "- Public study control: 175k trigger / 1,048,576-token context, summary replacement\n"
        "- No model, scheduler, vision, guard, or gameplay-policy change\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "The reference implementation replaces the summarized transcript with a\n"
        "summary bridge. H59 is the conservative append-plus-drain version. H60\n"
        "changes only the loss policy so the comparison can distinguish whether\n"
        "summary replacement itself is responsible for the public effect.\n",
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
                "arc3-memory-v3-adaptive-floor-semantic-compaction"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "summary_replaces_history",
            "env": {
                "ARC3_SUMMARY_REPLACES_HISTORY": "1",
            },
            "public_reference": {
                "repository": "https://github.com/raimondasl/persistgym",
                "commit": "a1d0e6195b64003b6554bffd68f3c88cb0ac9143",
                "trigger_tokens": 175_000,
                "context_tokens": 1_048_576,
                "context_ratio": 0.16689300537109375,
                "s1_compactions": 120,
                "s1_steps": 758,
                "s1_steps_per_compaction": 6.316666666666666,
                "counted_s1_s2_summary_caps": {
                    "8192": 3,
                    "65536": 5,
                },
                "s4_max_summary_output_tokens": 3073,
            },
            "local_summary_trigger_proxy_at_8192": {
                "adaptive_floor_10_games": 267,
                "startup_control_10_games": 294,
            },
        },
        "preserved": {
            "semantic_compaction_treatment_exact": True,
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
            "Static and package validation only. Public replacement evidence "
            "uses another model and one run per configuration."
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
