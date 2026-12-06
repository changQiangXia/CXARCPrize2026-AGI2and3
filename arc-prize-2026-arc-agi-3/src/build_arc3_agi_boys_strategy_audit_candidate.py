"""Build the exact AGI Boys control plus a per-level strategy audit."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_public_control"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_agi_boys_public_control.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "2253c747fd68786077f400b1b889df9cc9917e16712686ced9e1494a22371140"
)
MODULE = ROOT / "src" / "arc3_strategy_audit.py"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_strategy_audit"
NOTEBOOK_NAME = "arc3_agi_boys_strategy_audit.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-strategy-audit"
KERNEL_TITLE = "ARC3 AGI Boys Strategy Audit"
INSERTION_INDEX = 39
AUDIT_FRACTION = 0.25


def _module_source() -> str:
    return MODULE.read_text(encoding="utf-8")


def _code_cell(content: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(content),
    }


def _activation_source() -> str:
    return f'''try:
    import inference.agent.tool_agent as _strategy_tool_agent
    import arc3_strategy_audit as _strategy_audit

    _STRATEGY_AUDIT_STATUS = _strategy_audit.install(
        _strategy_tool_agent.ToolAgent,
        fraction={AUDIT_FRACTION},
    )
except Exception as _strategy_exc:
    _STRATEGY_AUDIT_STATUS = {{
        "installed": False,
        "reason": f"activation_error: {{_strategy_exc!r}}",
        "fail_open": True,
    }}
print("ARC3_STRATEGY_AUDIT_STATUS", _STRATEGY_AUDIT_STATUS, flush=True)
'''


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"AGI Boys control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    marker = "# ARC3 AGI Boys Public Control"
    title = source(cells[0])
    if title.count(marker) != 1:
        raise RuntimeError("expected one AGI Boys control title marker")
    cells[0]["source"] = lines(
        title.replace(marker, KERNEL_TITLE, 1)
        + (
            "\nThis candidate preserves the complete AGI Boys v83 harness and "
            "the `agi_control` profile exactly. It adds one advisory strategy "
            "audit after a level has used 25% of the game's original runtime "
            "allowance. The prompt never selects or executes actions and every "
            "host/runtime failure leaves the original analyzer path intact.\n"
        )
    )
    insertion = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": lines(
                "## Per-level strategy audit\n"
                "A wall-clock trigger appends the Milestone 2 winner's strategy "
                "audit prompt once the current level has consumed 25% of the "
                "game's initial runtime allowance. It resets after a level "
                "change, does not expose hidden state, and never changes the "
                "action list.\n"
            ),
        },
        _code_cell(
            "%%writefile /kaggle/arc3_strategy_audit.py\n"
            + _module_source()
        ),
        _code_cell(_activation_source()),
    ]
    cells[INSERTION_INDEX:INSERTION_INDEX] = insertion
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
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]) + 3:
        raise RuntimeError("candidate must add exactly three cells")
    for index in range(INSERTION_INDEX):
        if index == 0:
            continue
        if source(notebook["cells"][index]) != source(control["cells"][index]):
            raise RuntimeError(f"control cell changed at {index}")
    for offset, index in enumerate(
        range(INSERTION_INDEX, len(control["cells"]))
    ):
        if source(notebook["cells"][INSERTION_INDEX + 3 + offset]) != source(
            control["cells"][index]
        ):
            raise RuntimeError(f"shifted control cell changed at {index}")
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(build_metadata(), indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC3 AGI Boys Strategy Audit\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{CONTROL_DIR.name}`\n"
        "- Public lineage: AGI Boys v83, public score `35.35`\n"
        "- Trigger: current level elapsed >= 25% of the game runtime allowance\n"
        "- Reset: on a detected level change\n"
        "- Effect: one advisory prompt only; no action override\n"
        "- Failure behavior: fail open\n"
        "- Promotion status: shadow only; Qwen prompt proxy inconclusive\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "candidate": CONTROL_DIR.name,
            "kernel": "intoxicatinglips/arc3-agi-boys-public-control",
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
            "source": "romantamrazov/the-agi-boys-i-am-better version 83",
            "public_score": 35.35,
        },
        "promotion_status": "shadow_only",
        "single_treatment": {
            "name": "per_level_strategy_audit",
            "module_sha256": hashlib.sha256(
                _module_source().encode("utf-8")
            ).hexdigest(),
            "source": (
                "Milestone 2 winner comparison discussion 744792; "
                "lordhansolo strategy-audit prompt"
            ),
            "fraction_of_initial_runtime": AUDIT_FRACTION,
            "trigger": "time_since_level_entry",
            "reset_on_level_change": True,
            "read_only": True,
            "fail_open": True,
            "prompt_proxy": {
                "game_macro_delta": -0.03440366972477066,
                "game_wins": 1,
                "game_ties": 4,
                "game_losses": 1,
                "decision": "inconclusive",
                "audit": "research/ARC3_STRATEGY_AUDIT_PROMPT_PROXY_QWEN_20261030.json",
            },
        },
        "control_policy": {
            "profile": "agi_control",
            "all_control_cells_preserved_except_title": True,
            "inserted_cells": [
                INSERTION_INDEX,
                INSERTION_INDEX + 1,
                INSERTION_INDEX + 2,
            ],
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest" and path.exists()
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
