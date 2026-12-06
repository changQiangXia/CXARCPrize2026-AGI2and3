"""Build the checked-plan soft-hint candidate with a sandbox helper."""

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
    / "arc3_agi_boys_tree_effect_safe_arbiter_checked_plan"
)
BASE_NOTEBOOK = (
    BASE_DIR / "arc3_agi_boys_tree_effect_safe_arbiter_checked_plan.ipynb"
)
BASE_NOTEBOOK_SHA256 = (
    "99d9c80d62b545d14831e3d759e205a7812c12b8f60dae36806658d43d302bc9"
)
HELPER_SOURCE = ROOT / "src" / "arc3_checked_plan_helper.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper"
)
NOTEBOOK_NAME = (
    "arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-safe-arbiter-checked-plan-helper"
)
KERNEL_TITLE = "ARC3 AGI Boys Checked Plan Helper"
OLD_TITLE = "ARC3 AGI Boys Safe Arbiter Checked Plan"
MODULE_CELL_INDEX = 40
ACTIVATION_CELL_INDEX = 41
ARBITER_START = (
    "        try:\n"
    '            _TREE_ADVISOR_STATUS["safe_arbiter"] = (\n'
)
OUTER_EXCEPT = "    except Exception as _system_exc:\n"
INSTALL_HELPER = r'''
        try:
            _TREE_ADVISOR_STATUS["checked_plan_helper"] = (
                _tree_advisor.install_checked_plan(_sys_agent)
            )
        except Exception as _checked_plan_exc:
            _TREE_ADVISOR_STATUS["checked_plan_helper"] = {
                "installed": False,
                "fail_open": True,
                "reason": repr(_checked_plan_exc),
            }
'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_module_source() -> str:
    base = _source(
        json.loads(
            BASE_NOTEBOOK.read_text(encoding="utf-8")
        )["cells"][MODULE_CELL_INDEX]
    )
    helper = HELPER_SOURCE.read_text(encoding="utf-8").replace(
        "from __future__ import annotations\n\n",
        "",
        1,
    ).rstrip()
    return (
        base.rstrip()
        + "\n\n\n# Persistent checked-plan helper\n"
        + helper
        + "\n"
    )


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("checked-plan base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])

    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one checked-plan title")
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
    start = activation.find(ARBITER_START)
    end = activation.find(OUTER_EXCEPT, start + len(ARBITER_START))
    if start < 0 or end < 0:
        raise RuntimeError("cannot locate safe-arbiter installation")
    activation = (
        activation[:end]
        + INSTALL_HELPER
        + activation[end:]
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
        "# ARC3 AGI Boys Checked Plan Helper\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`\n"
        "- Control notebook SHA-256: "
        f"`{BASE_NOTEBOOK_SHA256}`\n"
        "- Added: persistent `checked_plan(actions, expectations, observe, "
        "max_steps=64)` Python-sandbox helper\n"
        "- Helper executes one action at a time and stops on refusal, terminal "
        "transition, or prediction mismatch\n"
        "- Safe arbiter, tree model, model serving, scheduler, and game launch "
        "remain unchanged\n"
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
            "name": "persistent_checked_plan_sandbox_helper",
            "changed_cells": [0, MODULE_CELL_INDEX, ACTIVATION_CELL_INDEX],
            "helper_source_sha256": hashlib.sha256(
                HELPER_SOURCE.read_bytes()
            ).hexdigest(),
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "helper_signature": (
                "checked_plan(actions, expectations, observe, max_steps=64)"
            ),
            "channel": "persistent_python_sandbox",
            "plan": (
                "research/experiments/plans/"
                "arc3_checked_plan_helper_plan.json"
            ),
            "evidence_grade": (
                "public checked-plan source plus local CPU contract tests"
            ),
            "tests": (
                "719 passed, 6 subtests passed; checked-plan helper 5 passed"
            ),
            "combined_runtime_audit": (
                "research/"
                "ARC3_SAFE_ARBITER_CHECKED_PLAN_HELPER_COMBINED_RUNTIME.json"
            ),
        },
        "claim_boundary": (
            "Helper availability and failure behavior are locally verified. "
            "Model adoption, complete-game score, and hidden transfer are not."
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
        "helper_source_sha256": hashlib.sha256(
            HELPER_SOURCE.read_bytes()
        ).hexdigest(),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
