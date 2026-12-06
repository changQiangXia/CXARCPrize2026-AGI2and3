"""Build AGI Boys v83 plus solved-level memory only."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import lines, source


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_public_control"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_agi_boys_public_control.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "2253c747fd68786077f400b1b889df9cc9917e16712686ced9e1494a22371140"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_solved_memory_v3"
NOTEBOOK_NAME = "arc3_agi_boys_solved_memory_v3.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-solved-memory-v3"
KERNEL_TITLE = "ARC3 AGI Boys Solved Memory v3"
PROFILE_ANCHOR = 'os.environ.get("ARC3_COMPOSITE_PROFILE", "agi_control")'
PROFILE_TREATMENT = 'os.environ.get("ARC3_COMPOSITE_PROFILE", "v3")'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError("AGI Boys public control hash changed")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    if len(cells) != 45:
        raise RuntimeError(f"unexpected control cell count: {len(cells)}")
    title = source(cells[0])
    marker = "# ARC3 AGI Boys Public Control"
    if title.count(marker) != 1:
        raise RuntimeError("expected control title marker")
    cells[0]["source"] = lines(
        title.replace(marker, f"# {KERNEL_TITLE}", 1)
        + (
            "\nThis candidate preserves the exact public AGI Boys v83 harness, "
            "runtime profile, scheduler, prompts, vision, guards, and optional-"
            "layer installation cells. It changes only the default composite "
            "profile to `v3`, which enables solved-level memory while leaving "
            "the solved-memory action prior and every other optional layer off."
        )
    )
    profile = source(cells[30])
    if profile.count(PROFILE_ANCHOR) != 1:
        raise RuntimeError("expected one profile default anchor")
    cells[30]["source"] = lines(
        profile.replace(PROFILE_ANCHOR, PROFILE_TREATMENT, 1)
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
    notebook = build_notebook()
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control["cells"], notebook["cells"])
        )
        if source(left) != source(right)
    ]
    if changed != [0, 30]:
        raise RuntimeError(f"unexpected changed cells: {changed}")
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
    readme = (
        f"# {KERNEL_TITLE}\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-agi-boys-public-control`\n"
        f"- Control notebook SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Public lineage: AGI Boys v83, historical public score `35.35`\n"
        "- Changed cells: `0` (identity) and `30` (default profile)\n"
        "- Default profile: `v3`\n"
        "- Enabled mechanism: solved-level memory only\n"
        "- Solved-memory action prior: off\n"
        "- Scheduler, model, prompts, vision, guards, concurrency: exact control\n\n"
        "Public solved-memory submissions have previously been observed in the "
        "`31.46-35.79` range, while the exact AGI Boys v83 source has a `35.35` "
        "public score. This candidate has no remote dev or scoring result. No "
        "push, dev, or competition submission is authorized.\n"
    )
    readme_path.write_text(readme, encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "created_at": "2026-10-31T07:10:00Z",
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "role": "treatment",
        "control": {
            "kernel": "intoxicatinglips/arc3-agi-boys-public-control",
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "public_lineage": {
            "kernel": "romantamrazov/the-agi-boys-i-am-better",
            "version": 83,
            "historical_public_score": 35.35,
        },
        "single_treatment": {
            "name": "solved_level_memory_only",
            "profile": "v3",
            "solved_level_memory": True,
            "solved_level_action_prior": False,
            "changed_cell_indices": [0, 30],
        },
        "preserved": {
            "public_harness_patch_exact": True,
            "public_runtime_profile_exact": True,
            "scheduler_exact": True,
            "model_exact": True,
            "prompts_exact": True,
            "vision_exact": True,
            "guards_exact": True,
            "concurrency_exact": True,
            "memory_module_exact": True,
        },
        "public_memory_family_evidence": {
            "source": "leoprovorov/arc-agi-3-book-of-ideas",
            "reported_scores": [31.46, 35.79, 33.94],
            "claim_boundary": (
                "Reported public-family scores are noisy and do not establish "
                "this exact combined candidate."
            ),
        },
        "promotion_status": "held_public_memory_family_within_noise",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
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
        "claim_boundary": (
            "Static single-treatment candidate on the AGI Boys v83 lineage. "
            "No remote dev, scoring, hidden-score gain, or production-model "
            "behavioral evidence exists."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output, force=args.force)
    print(
        json.dumps(
            {
                "candidate": manifest["candidate"],
                "kernel_id": manifest["kernel_id"],
                "notebook_sha256": manifest["files"]["notebook"]["sha256"],
                "changed_cells": manifest["single_treatment"][
                    "changed_cell_indices"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
