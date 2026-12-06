"""Build an AGI Boys tree candidate that places advice in the system prompt."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_tree_direction_advisor_candidate import (
    ADVISOR_DATASET,
    MIN_MARGIN,
    MODEL_FILENAME,
    _activation_source,
    _code_cell,
)


ROOT = Path(__file__).resolve().parents[1]
MODALITY_ADVISOR_MODULE = (
    ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
)
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_public_control"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_agi_boys_public_control.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "2253c747fd68786077f400b1b889df9cc9917e16712686ced9e1494a22371140"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_agi_boys_tree_system_prior"
)
NOTEBOOK_NAME = "arc3_agi_boys_tree_system_prior.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-tree-system-prior"
KERNEL_TITLE = "ARC3 AGI Boys Tree System Prior"
INSERTION_INDEX = 39
SKIP_MOUSE_REPEAT = True
PREFER_NON_SPACE_SECOND = True

SYSTEM_BRIDGE_SOURCE = r'''
_SYSTEM_PRIOR_USER_RE = _sys_re.compile(
    r"Local counterfactual direction prior[^\n]*",
    _sys_re.IGNORECASE,
)
_SYSTEM_PRIOR_RE = _sys_re.compile(
    r"A private runtime prior[^\n]*",
    _sys_re.IGNORECASE,
)
_SYSTEM_PRIOR_ORDER_RE = _sys_re.compile(
    r"prefer ([^.\n]+)\.",
    _sys_re.IGNORECASE,
)
_system_previous_prompt = _sys_agent.ToolAgent._build_user_prompt


@_sys_functools.wraps(_system_previous_prompt)
def _system_prompt_with_prior(self, action_num, **kwargs):
    prompt = _system_previous_prompt(
        self,
        action_num,
        **kwargs,
    )
    user_prior = _SYSTEM_PRIOR_USER_RE.search(prompt)
    prompt = _SYSTEM_PRIOR_USER_RE.sub("", prompt).rstrip()
    current_system = str(getattr(self, "_system_prompt", "") or "")
    current_system = _SYSTEM_PRIOR_RE.sub("", current_system).rstrip()
    if user_prior is not None:
        order_match = _SYSTEM_PRIOR_ORDER_RE.search(user_prior.group(0))
        if order_match is not None:
            ordered = order_match.group(1)
            current_system += (
                "\n\nA private runtime prior ranks "
                f"{ordered}. Default to one of those two unless direct "
                "observed evidence proves both ineffective."
            )
    self._system_prompt = current_system
    return prompt


_system_previous_init = _sys_agent.ToolAgent.__init__


@_sys_functools.wraps(_system_previous_init)
def _system_init_with_prior(self, *args, **kwargs):
    _system_previous_init(self, *args, **kwargs)
    self._build_user_prompt = _system_prompt_with_prior.__get__(
        self,
        type(self),
    )


_sys_agent.ToolAgent._build_user_prompt = _system_prompt_with_prior
_sys_agent.ToolAgent.__init__ = _system_init_with_prior
_sys_agent._arc3_tree_system_prior_installed = True
'''


def _module_source() -> str:
    return MODALITY_ADVISOR_MODULE.read_text(encoding="utf-8")


def _activation_with_system_bridge() -> str:
    activation = _activation_source()
    margin_anchor = "min_margin=0.04,\n"
    if activation.count(margin_anchor) != 1:
        raise RuntimeError("cannot locate tree activation margin option")
    activation = activation.replace(
        margin_anchor,
        margin_anchor
        + f"        skip_mouse_repeat={SKIP_MOUSE_REPEAT},\n"
        + f"        prefer_non_space_second={PREFER_NON_SPACE_SECOND},\n",
        1,
    )
    print_anchor = (
        'print(\n'
        '    "ARC3_TREE_DIRECTION_ADVISOR_STATUS",\n'
        '    _TREE_ADVISOR_STATUS,\n'
        '    flush=True,\n'
        ')\n'
    )
    if activation.count(print_anchor) != 1:
        raise RuntimeError("cannot locate tree activation status print")
    bridge = (
        "\n"
        "if _TREE_ADVISOR_STATUS.get(\"installed\"):\n"
        "    try:\n"
        "        import functools as _sys_functools\n"
        "        import re as _sys_re\n"
        "        import inference.agent.tool_agent as _sys_agent\n"
        + "".join(
            "        " + line if line.strip() else line
            for line in SYSTEM_BRIDGE_SOURCE.lstrip("\n").splitlines(
                keepends=True
            )
        )
        + "        _TREE_ADVISOR_STATUS[\"prompt_channel\"] = \"system\"\n"
        "    except Exception as _system_exc:\n"
        "        _tree_advisor_agent = __import__(\n"
        "            \"inference.agent.tool_agent\",\n"
        "            fromlist=[\"_arc3_tree_advisor\"],\n"
        "        )\n"
        "        _tree_advisor_instance = getattr(\n"
        "            _tree_advisor_agent,\n"
        "            \"_arc3_tree_advisor\",\n"
        "            None,\n"
        "        )\n"
        "        if _tree_advisor_instance is not None:\n"
        "            _tree_advisor_instance.min_margin = 2.0\n"
        "        _TREE_ADVISOR_STATUS[\"prompt_channel\"] = \"fail_open\"\n"
        "        _TREE_ADVISOR_STATUS[\"system_bridge_error\"] = repr(\n"
        "            _system_exc\n"
        "        )\n"
    )
    return activation.replace(
        print_anchor,
        bridge + "\n" + print_anchor,
        1,
    )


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
            "\nThis candidate preserves the complete public AGI Boys v83 "
            "harness. It adds a bounded, read-only tree prior through the "
            "system-message channel only after observed stalls, and fails "
            "open.\n"
        )
    )
    insertion = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": lines(
                "## Counterfactual direction advisor\n"
                "A pure-NumPy top-two action prior runs only after observed "
                "no-op or repeated visible state. Its advisory text is moved "
                "from the user prompt to the system message, removed again on "
                "non-triggered turns, and never executes an action.\n"
            ),
        },
        _code_cell(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py\n"
            + _module_source()
        ),
        _code_cell(_activation_with_system_bridge()),
    ]
    cells[INSERTION_INDEX:INSERTION_INDEX] = insertion
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    datasets = [
        item
        for item in metadata.get("dataset_sources") or []
        if item != ADVISOR_DATASET
    ]
    datasets.append(ADVISOR_DATASET)
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "dataset_sources": datasets,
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
    expected_cells = len(control["cells"]) + 3
    if len(notebook["cells"]) != expected_cells:
        raise RuntimeError(
            f"expected {expected_cells} cells, got {len(notebook['cells'])}"
        )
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
        "# ARC3 AGI Boys Tree System Prior\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{CONTROL_DIR.name}`\n"
        "- Public lineage: AGI Boys v83, public score `35.35`\n"
        f"- Tree dataset: `{ADVISOR_DATASET}`\n"
        f"- Tree model: `{MODEL_FILENAME}`\n"
        "- Prompt channel: system message\n"
        f"- Tree margin: `{MIN_MARGIN:.2f}`\n"
        "- Mouse-last-repeat modality gate: enabled\n"
        "- Non-SPACE second-choice reorder: enabled\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    module_source = _module_source()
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
        "single_treatment": {
            "name": "counterfactual_top2_system_prior",
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "bridge_sha256": hashlib.sha256(
                SYSTEM_BRIDGE_SOURCE.encode("utf-8")
            ).hexdigest(),
            "tree_dataset": ADVISOR_DATASET,
            "tree_model": MODEL_FILENAME,
            "runtime": "numpy",
            "trigger": "observed_noop_or_visible_state_repeat",
            "prompt_channel": "system",
            "read_only": True,
            "fail_open": True,
            "min_margin": MIN_MARGIN,
            "skip_mouse_repeat": SKIP_MOUSE_REPEAT,
            "prefer_non_space_second": PREFER_NON_SPACE_SECOND,
            "top_k": 2,
            "max_calls_per_game": 6,
            "max_calls_per_level": 2,
            "min_interval_seconds": 12.0,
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
