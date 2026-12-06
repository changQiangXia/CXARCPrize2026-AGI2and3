"""Build adaptive-floor v1 plus a competition scoring and pacing prompt."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_prompt_addenda import COMPETITION_SCORING_AND_PACING_PROMPT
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
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_scoring_prompt"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_scoring_prompt.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-memory-v3-adaptive-floor-scoring-prompt"
)
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Scoring Prompt"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _scoring_activation_source() -> str:
    text = _adaptive_activation_source()
    marker = (
        '    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",\n'
        "})\n"
    )
    assignment = (
        marker
        + '_floor_os.environ["ARC3_SYSTEM_PROMPT_PREFIX"] = '
        + repr(COMPETITION_SCORING_AND_PACING_PROMPT)
        + "\n"
    )
    text = _replace_once(text, marker, assignment)
    text = _replace_once(
        text,
        'print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)\n',
        'print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)\n'
        "print(\n"
        '    "ARC3_SCORING_PROMPT_STATUS",\n'
        '    {"installed": True, "env": "ARC3_SYSTEM_PROMPT_PREFIX"},\n'
        "    flush=True,\n"
        ")\n",
    )
    return text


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
        "# ARC3 Memory V3 Adaptive Floor Scoring Prompt",
    )
    title += (
        "\nThis treatment keeps the exact adaptive-floor controller and adds "
        "one source-attributed system-prompt prefix describing the quadratic "
        "action-efficiency score, RESET cost, wall-clock pacing, and hypothesis-"
        "class switching after repeated failures.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_ADAPTIVE_CONTEXT_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _scoring_activation_source() + "\n"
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
        raise RuntimeError("scoring prompt must not add cells")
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
        raise RuntimeError("harness patch changed")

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
        "# ARC3 Memory V3 Adaptive Floor Scoring Prompt\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: `ARC3_SYSTEM_PROMPT_PREFIX` scoring/pacing addendum\n"
        "- No source, model, scheduler, memory, or image-scale changes\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Evidence: public ARC-AGI-3 write-up 743060 reports a bundled scoring-"
        "formula and budget-pacing prompt moved one hidden run from 1.12 to "
        "1.43. This is source-claimed single-run evidence, not a guarantee.\n",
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
            "name": "competition_scoring_and_pacing_prompt",
            "env": "ARC3_SYSTEM_PROMPT_PREFIX",
            "prompt_chars": len(COMPETITION_SCORING_AND_PACING_PROMPT),
            "prompt_sha256": hashlib.sha256(
                COMPETITION_SCORING_AND_PACING_PROMPT.encode("utf-8")
            ).hexdigest(),
            "source": (
                "Kaggle ARC3 discussion 743060, evidence class: source-claimed "
                "single hidden run"
            ),
            "source_model_mismatch": (
                "The public result used Qwen3.8-27B FP8; this candidate uses "
                "Flash-Next W4A16."
            ),
        },
        "preserved": {
            "adaptive_floor_module_exact": True,
            "solved_memory_exact": True,
            "harness_patch_exact": True,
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
            "Prompt-level hypothesis only. No remote dev or score exists for "
            "this scoring-prompt candidate."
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
