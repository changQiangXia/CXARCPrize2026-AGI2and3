"""Build a safe-arbiter challenger with the existing step-check prompt."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_safe_arbiter"
)
BASE_NOTEBOOK = (
    BASE_DIR / "arc3_agi_boys_tree_effect_safe_arbiter.ipynb"
)
BASE_NOTEBOOK_SHA256 = (
    "6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_safe_arbiter_checked_plan"
)
NOTEBOOK_NAME = (
    "arc3_agi_boys_tree_effect_safe_arbiter_checked_plan.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-tree-effect-safe-arbiter-checked-plan"
)
KERNEL_TITLE = "ARC3 AGI Boys Safe Arbiter Checked Plan"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Safe Arbiter"
SETUP_CELL_INDEX = 5
SETUP_ANCHOR = "    'ARC3_FRAME_DIFF_HINT': '1',\n"
SETUP_INSERT = "    'ARC3_STEP_VERIFICATION_HINT': '1',\n"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("safe-arbiter base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])

    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one safe-arbiter title")
    cells[0]["source"] = _lines(
        title.replace(OLD_TITLE, KERNEL_TITLE, 1)
    )

    setup = _source(cells[SETUP_CELL_INDEX])
    if setup.count(SETUP_ANCHOR) != 1:
        raise RuntimeError("cannot locate prompt-switch setup anchor")
    setup = setup.replace(
        SETUP_ANCHOR,
        SETUP_ANCHOR + SETUP_INSERT,
        1,
    )
    cells[SETUP_CELL_INDEX]["source"] = _lines(setup)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (BASE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")

    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC3 AGI Boys Safe Arbiter Checked Plan\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_agi_boys_tree_effect_safe_arbiter`\n"
        "- Control notebook SHA-256: "
        f"`{BASE_NOTEBOOK_SHA256}`\n"
        "- Single treatment: enable the existing frozen-harness switch "
        "`ARC3_STEP_VERIFICATION_HINT=1`\n"
        "- Guidance: compare predicted and observed state during multi-action "
        "plans; stop the remaining batch when a prediction mismatch invalidates "
        "the plan\n"
        "- No model, scheduler, memory, tree model, arbiter, or action executor "
        "changes\n"
        "- Status: shadow challenger, not preferred over safe-arbiter\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "shadow_challenger_pending_dev",
        "validation": "validation.json",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "control": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "existing_soft_step_verification_addendum",
            "environment_variable": "ARC3_STEP_VERIFICATION_HINT",
            "value": "1",
            "changed_cells": [0, SETUP_CELL_INDEX],
            "behavior": (
                "Ask the model to compare predicted and observed state while "
                "executing multi-action plans and stop when a mismatch "
                "invalidates the remaining plan."
            ),
            "plan": (
                "research/experiments/plans/"
                "arc3_safe_arbiter_checked_plan_plan.json"
            ),
            "evidence": [
                (
                    "https://github.com/pbshgthm/arc-skill at "
                    "aebfe39f4bcae4a5c9216fa422c3d26ee8ee31cf"
                ),
                (
                    "https://www.kaggle.com/code/evgendvorkin/"
                    "arc-3-checkedplan-sc25-47-6-tu93-22-2"
                ),
            ],
            "evidence_grade": "public self-report plus existing harness test",
        },
        "claim_boundary": (
            "Shadow challenger only. The public checked-plan notebook does not "
            "provide a scored leaderboard result or an isolated matched "
            "comparison on the AGI Boys lineage."
        ),
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "output_dir": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(paths["notebook"]),
        "metadata_sha256": _sha256(paths["metadata"]),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
