"""Build safe-arbiter plus trigger-scoped checked-plan guidance/helper."""

from __future__ import annotations

import copy
import hashlib
import inspect
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_checked_plan_dynamic_helper import (
    install_checked_plan_dynamic,
)
from src.arc3_checked_plan_helper import (
    CHECKED_PLAN_GUIDANCE,
    CHECKED_PLAN_SOURCE,
)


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
    / "arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan"
)
NOTEBOOK_NAME = (
    "arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-safe-arbiter-dynamic-checked-plan"
)
KERNEL_TITLE = "ARC3 AGI Boys Safe Arbiter Dynamic Checked Plan"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Safe Arbiter"
MODULE_CELL_INDEX = 40
ACTIVATION_CELL_INDEX = 41
ARBITER_BLOCK_END = (
    '            _TREE_ADVISOR_STATUS["safe_arbiter"] = {\n'
    '                "installed": False,\n'
    '                "fail_open": True,\n'
    '                "reason": repr(_safe_arbiter_exc),\n'
    "            }\n"
)
INSTALL_DYNAMIC = r'''
        try:
            _TREE_ADVISOR_STATUS["dynamic_checked_plan"] = (
                _tree_advisor.install_checked_plan_dynamic(_sys_agent)
            )
        except Exception as _dynamic_checked_plan_exc:
            _TREE_ADVISOR_STATUS["dynamic_checked_plan"] = {
                "installed": False,
                "fail_open": True,
                "reason": repr(_dynamic_checked_plan_exc),
            }
'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_dynamic_helper_source() -> str:
    function_source = inspect.getsource(install_checked_plan_dynamic)
    return "\n".join(
        [
            "# Trigger-scoped checked-plan helper",
            f"CHECKED_PLAN_SOURCE = {CHECKED_PLAN_SOURCE!r}",
            f"CHECKED_PLAN_GUIDANCE = {CHECKED_PLAN_GUIDANCE!r}",
            "_TREE_TRIGGER_MARKERS = (",
            '    "Highest immediate-effect candidates:",',
            '    "A read-only immediate-effect model predicts that",',
            ")",
            "",
            "def _tree_triggered(system_prompt):",
            "    return any(",
            "        marker in system_prompt",
            "        for marker in _TREE_TRIGGER_MARKERS",
            "    )",
            "",
            function_source.rstrip(),
            "",
        ]
    )


def build_module_source() -> str:
    base = _source(
        json.loads(
            BASE_NOTEBOOK.read_text(encoding="utf-8")
        )["cells"][MODULE_CELL_INDEX]
    )
    return base.rstrip() + "\n\n\n" + build_dynamic_helper_source()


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

    module_source = _source(cells[MODULE_CELL_INDEX])
    if not module_source.startswith(
        "%%writefile /kaggle/arc3_tree_direction_advisor.py"
    ):
        raise RuntimeError("unexpected tree module cell")
    cells[MODULE_CELL_INDEX]["source"] = _lines(
        build_module_source()
    )

    activation = _source(cells[ACTIVATION_CELL_INDEX])
    if activation.count(ARBITER_BLOCK_END) != 1:
        raise RuntimeError("cannot locate safe-arbiter fail-open block")
    activation = activation.replace(
        ARBITER_BLOCK_END,
        ARBITER_BLOCK_END + INSTALL_DYNAMIC,
        1,
    )
    cells[ACTIVATION_CELL_INDEX]["source"] = _lines(activation)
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
    module_source = build_module_source()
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
        "# ARC3 Safe Arbiter Dynamic Checked Plan\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_agi_boys_tree_effect_safe_arbiter`\n"
        "- Control notebook SHA-256: "
        f"`{BASE_NOTEBOOK_SHA256}`\n"
        "- Adds persistent `checked_plan(actions, expectations, observe, "
        "max_steps=64)` sandbox helper\n"
        "- Helper guidance is appended only on tree-trigger turns and removed "
        "from novel/non-trigger system prompts\n"
        "- No global `ARC3_STEP_VERIFICATION_HINT` change\n"
        "- Safe arbiter, tree model, model serving, scheduler, and launch "
        "remain unchanged\n"
        "- Status: next-dev challenger pending user approval\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "next_dev_challenger_pending_approval",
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
            "name": "trigger_scoped_checked_plan_helper",
            "changed_cells": [0, MODULE_CELL_INDEX, ACTIVATION_CELL_INDEX],
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "channel": "persistent_python_sandbox",
            "guidance_mode": "tree_trigger_only",
            "global_step_verification_hint": False,
            "cost_audit": (
                "research/"
                "ARC3_DYNAMIC_CHECKED_PLAN_COST_AUDIT_20261031.json"
            ),
            "observed_trigger_tokens_at_margin_0_04": {
                "advisor_v7": 994.0,
                "advisor_v8": 1562.0,
                "worst_case_ten_games": 4260.0
            },
            "plan": (
                "research/experiments/plans/"
                "arc3_dynamic_checked_plan_plan.json"
            ),
            "promotion_gate": {
                "minimum_paired_mean_rhae_delta": 1.0,
                "maximum_lost_full_wins": 0,
                "maximum_game_level_loss": 1,
                "requires_observed_helper_use": True
            },
            "evidence_grade": (
                "public checked-plan source plus executable local contract"
            ),
        },
        "claim_boundary": (
            "The helper and trigger-scoped prompt routing are locally "
            "verified. Model adoption and complete-game score are unmeasured."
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
        "module_sha256": hashlib.sha256(
            module_source.encode("utf-8")
        ).hexdigest(),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
