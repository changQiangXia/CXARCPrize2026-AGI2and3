"""Build H85: H84 plus a deterministic current-state action-effect table."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_candidate import _public_sources
from src.build_arc3_adaptive_toolkit_click_guard_candidate import (
    KERNEL_ID as H84_KERNEL_ID,
    NOTEBOOK_NAME as H84_NOTEBOOK_NAME,
    OUTPUT_DIR as H84_OUTPUT_DIR,
    _activation_source as _h84_activation_source,
    patched_runtime_source as _h84_runtime_source,
)
from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    ORIGINAL_CANDIDATE,
    ORIGINAL_NOTEBOOK_SHA256,
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = H84_OUTPUT_DIR
CONTROL_NOTEBOOK = CONTROL_DIR / H84_NOTEBOOK_NAME
CONTROL_NOTEBOOK_SHA256 = (
    "4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_effect_table"
NOTEBOOK_NAME = "arc3_adaptive_toolkit_effect_table.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-adaptive-toolkit-effect-table"
KERNEL_TITLE = "ARC3 Adaptive Toolkit Effect Table"


def effect_table_source() -> str:
    return r'''

def _effect_table_get(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _effect_table_rows(frame):
    text = _effect_table_get(frame, "ascii", None)
    if not isinstance(text, str) or not text:
        return ()
    return tuple(tuple(line) for line in text.splitlines())


def _effect_table_action(value):
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        row, col = value.get("row"), value.get("col")
        if name == "MOUSE" and row is not None and col is not None:
            return f"MOUSE({int(row)},{int(col)})"
        return name
    return " ".join(str(value or "").split()).upper()


def _effect_table_effect(before, after, result, action):
    result = result or {}
    for flag in ("run_complete", "done", "level_completed", "game_over"):
        if _effect_table_get(result, flag, False):
            return flag
    if action == "RESET":
        return "reset"
    if not before or not after or len(before) != len(after):
        return "unknown"
    if len(before[0]) != len(after[0]):
        return "shape_changed"
    changed = [
        (row, col)
        for row, left in enumerate(before)
        for col, value in enumerate(left)
        if value != after[row][col]
    ]
    if not changed:
        return "noop"
    height, width = len(before), len(before[0])
    if all(
        row in (0, height - 1) or col in (0, width - 1)
        for row, col in changed
    ):
        return "border_only"
    return "gameplay_change"


def effect_table(history=None, valid_actions=None, current_frame=None, window=96):
    """Summarize visible action effects for the current exact board.

    Evidence is provisional when a hidden timer, counter, or inventory could
    differ behind an identical visible board. Untried actions include valid
    actions absent from this matching history window.
    """
    rows = history if history is not None else globals().get("history")
    rows = list(rows or [])
    valid = valid_actions if valid_actions is not None else globals().get("valid_actions")
    valid = [_effect_table_action(value) for value in (valid or []) if value]
    frame = current_frame if current_frame is not None else globals().get("current_frame")
    current_rows = _effect_table_rows(frame)
    current_level = _effect_table_get(frame, "level", None)
    cap = min(256, max(2, int(window or 96)))
    rows = rows[-cap:]
    matching = []
    for index in range(1, len(rows)):
        before_frame = _effect_table_get(rows[index - 1], "frame", None)
        after_frame = _effect_table_get(rows[index], "frame", None)
        before = _effect_table_rows(before_frame)
        after = _effect_table_rows(after_frame)
        if not before or not after:
            continue
        level = _effect_table_get(after_frame, "level", None)
        if current_level is not None and level is not None and level != current_level:
            continue
        if current_rows and before != current_rows:
            continue
        action = _effect_table_action(_effect_table_get(rows[index], "action", ""))
        if not action:
            continue
        result = _effect_table_get(rows[index], "result", None)
        matching.append(
            {
                "action": action,
                "effect": _effect_table_effect(before, after, result, action),
            }
        )
    grouped = {}
    for item in matching:
        entry = grouped.setdefault(item["action"], {"count": 0, "effects": []})
        entry["count"] += 1
        if item["effect"] not in entry["effects"]:
            entry["effects"].append(item["effect"])
    observed = set(grouped)
    return {
        "status": "repeat" if matching else "novel",
        "window_rows": len(rows),
        "same_level_observations": len(matching),
        "observed_actions": grouped,
        "untried_valid_actions": [name for name in valid if name not in observed],
        "note": (
            "Exact visible-state evidence from this level's trimmed history. "
            "Treat as provisional when hidden state may differ."
        ),
    }
'''


def extended_tools_source() -> str:
    tool_source, _ = _public_sources()
    return tool_source.rstrip() + "\n" + effect_table_source()


def extended_runtime_source() -> str:
    runtime_source = _h84_runtime_source()
    guidance = (
        "\nEFFECT_TABLE_GUIDANCE = '''\n"
        "Before choosing a long plan from a repeated visible state, call "
        "effect_table(). It lists actions already observed from the current "
        "exact board, their visible effects, and valid actions not seen in "
        "the same-level history window. Treat hidden-state-dependent effects "
        "as provisional.\n'''\n"
    )
    marker = "CLICK_GUARD_GUIDANCE = '''"
    start = runtime_source.index(marker)
    end = runtime_source.index("'''", start + len(marker)) + 3
    runtime_source = (
        runtime_source[:end]
        + guidance
        + runtime_source[end:]
    )
    before = (
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE\n"
    )
    after = (
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE "
        "+ EFFECT_TABLE_GUIDANCE\n"
    )
    if runtime_source.count(before) != 1:
        raise RuntimeError("cannot locate H84 prompt-return marker")
    runtime_source = runtime_source.replace(before, after, 1)
    action_marker = 'runtime_globals["action"] = _guarded_click_action'
    if runtime_source.count(action_marker) != 1:
        raise RuntimeError("cannot locate H84 guarded-action marker")
    effect_binding = '''
_effect_table_pure = effect_table

def _bound_effect_table(
    history=None, valid_actions=None, current_frame=None, window=96
):
    return _effect_table_pure(
        runtime_globals.get("history") if history is None else history,
        runtime_globals.get("valid_actions") if valid_actions is None else valid_actions,
        runtime_globals.get("current_frame") if current_frame is None else current_frame,
        window,
    )

runtime_globals["effect_table"] = _bound_effect_table'''
    return runtime_source.replace(
        action_marker,
        action_marker + effect_binding,
        1,
    )


def extended_tools_sha256() -> str:
    return hashlib.sha256(
        extended_tools_source().encode("utf-8")
    ).hexdigest()


def extended_runtime_sha256() -> str:
    return hashlib.sha256(
        extended_runtime_source().encode("utf-8")
    ).hexdigest()


def _activation_source() -> str:
    return (
        _h84_activation_source()
        + 'print(\n'
        + '    "ARC3_EFFECT_TABLE_STATUS",\n'
        + "    {\n"
        + '        "enabled": True,\n'
        + '        "scope": "trimmed_same_level_history",\n'
        + '        "read_only": True,\n'
        + "    },\n"
        + "    flush=True,\n"
        + ")\n"
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H84 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    tools_source = extended_tools_source()
    runtime_source = extended_runtime_source()
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_CLICK_COORDINATE_GUARD_STATUS" in source(cell)
    ]
    if activation_matches != [24]:
        raise RuntimeError(
            f"unexpected H84 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Adaptive Toolkit Click Guard"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H84 title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Adaptive Toolkit Effect Table", 1)
        + (
            "\nThis treatment preserves H84 and adds a read-only exact-state "
            "effect table. On demand it summarizes actions already observed "
            "from the current visible board, their no-op/change/terminal "
            "effects, and valid actions absent from the same-level history. "
            "It does not choose or execute actions.\n"
        )
    )
    cells[22]["source"] = lines(
        "%%writefile /kaggle/arc3_adaptive_tools.py\n" + tools_source
    )
    cells[23]["source"] = lines(
        "%%writefile /kaggle/arc3_adaptive_runtime.py\n" + runtime_source
    )
    cells[24]["source"] = lines(_activation_source())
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
    original = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("H85 must not add or remove cells")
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
        "# ARC3 Adaptive Toolkit Effect Table\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{H84_KERNEL_ID}`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Added: read-only `effect_table()` helper\n"
        "- Inputs: trimmed same-level history, current frame, valid actions\n"
        "- Output: observed action effects and untried valid actions\n"
        "- Evidence is explicitly marked provisional for hidden state\n"
        "- Preserved: H84 planning toolkit and all loop guards\n"
        "- No push, remote dev, or competition submission is authorized\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": H84_KERNEL_ID,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "current_state_action_effect_table",
            "helper": "effect_table",
            "read_only": True,
            "history_window": 96,
            "tools_source_sha256": extended_tools_sha256(),
            "runtime_source_sha256": extended_runtime_sha256(),
            "activation_cell": 24,
        },
        "preserved": {
            "adaptive_planning_toolkit": True,
            "level1_noop_cyclebreaker": True,
            "repeat_state_guard": True,
            "click_coordinate_guard": True,
            "scoring_and_pacing_prompt": True,
            "length_retry_patch": True,
            "dead_reasoning_stub": True,
            "startup_hardening": True,
            "scored_memory_byte_exact": (
                _memory_source(notebook) == _memory_source(original)
            ),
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
            "Composite package and deterministic helper tests only. No remote "
            "dev or hidden-score evidence exists for H85."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output_dir, force=args.force)
    print(
        json.dumps(
            {
                "candidate": manifest["candidate"],
                "notebook_sha256": manifest["files"]["notebook"]["sha256"],
                "notebook_bytes": manifest["upload"]["notebook_bytes"],
                "tools_source_sha256": manifest["single_treatment"][
                    "tools_source_sha256"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
