"""Build H86: H85 plus automatic repeated-state action evidence."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_effect_table_candidate import (
    KERNEL_ID as H85_KERNEL_ID,
    NOTEBOOK_NAME as H85_NOTEBOOK_NAME,
    OUTPUT_DIR as H85_OUTPUT_DIR,
    _activation_source as _h85_activation_source,
    extended_runtime_source as _h85_runtime_source,
    extended_tools_source,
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
CONTROL_DIR = H85_OUTPUT_DIR
CONTROL_NOTEBOOK = CONTROL_DIR / H85_NOTEBOOK_NAME
CONTROL_NOTEBOOK_SHA256 = (
    "aa068fd83b590aa23a0474baf52f8bbf2de402b508ff677e3abee9cc8602b11a"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_auto_evidence"
NOTEBOOK_NAME = "arc3_adaptive_toolkit_auto_evidence.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-adaptive-toolkit-auto-evidence"
KERNEL_TITLE = "ARC3 Adaptive Toolkit Auto Evidence"


def _auto_evidence_source() -> str:
    return r'''

def _auto_effect_rows(frame):
    text = getattr(frame, "ascii", None)
    if not isinstance(text, str) or not text:
        return ()
    return tuple(tuple(line) for line in text.splitlines())


def _auto_effect_result(result, flag):
    if isinstance(result, dict):
        return bool(result.get(flag))
    return bool(getattr(result, flag, False))


def _auto_effect_class(before, after, result, action):
    for flag in ("run_complete", "done", "level_completed", "game_over"):
        if _auto_effect_result(result, flag):
            return flag
    if str(action or "").strip().upper() == "RESET":
        return "reset"
    if not before or not after or len(before) != len(after):
        return "unknown"
    if len(before[0]) != len(after[0]):
        return "shape_changed"
    changed = [
        (row, col)
        for row, values in enumerate(before)
        for col, value in enumerate(values)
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


def auto_effect_evidence(
    current_frame, history_entries, valid_actions, window=96
):
    """Render one compact line only when the exact visible state repeated."""
    if current_frame is None:
        return ""
    current_rows = _auto_effect_rows(current_frame)
    if not current_rows:
        return ""
    current_level = getattr(current_frame, "level", None)
    entries = list(history_entries or [])[-min(96, max(2, int(window or 96))):]
    grouped = {}
    for index in range(1, len(entries)):
        before_frame = getattr(entries[index - 1], "frame", None)
        after_frame = getattr(entries[index], "frame", None)
        before = _auto_effect_rows(before_frame)
        after = _auto_effect_rows(after_frame)
        if not before or not after or before != current_rows:
            continue
        level = getattr(after_frame, "level", None)
        if current_level is not None and level is not None and level != current_level:
            continue
        action = " ".join(str(getattr(entries[index], "action", "") or "").split()).upper()
        if not action:
            continue
        effect = _auto_effect_class(
            before,
            after,
            getattr(entries[index], "result", None),
            action,
        )
        grouped.setdefault(action, {}).setdefault(effect, 0)
        grouped[action][effect] += 1
    if not grouped:
        return ""
    observed = "; ".join(
        f"{action}=" + "/".join(
            f"{effect}x{count}" for effect, count in effects.items()
        )
        for action, effects in list(grouped.items())[:5]
    )
    normalized_valid = [
        " ".join(str(value or "").split()).upper()
        for value in (valid_actions or [])
        if str(value or "").strip()
    ]
    untried = [value for value in normalized_valid if value not in grouped]
    suffix = ", ".join(untried[:8]) + ("..." if len(untried) > 8 else "")
    return (
        "Exact visible-state action evidence (provisional if hidden state differs): "
        f"{observed}. Untried valid actions: {suffix or 'none'}."
    )
'''


def extended_runtime_source() -> str:
    runtime_source = _h85_runtime_source()
    runtime_source = runtime_source.replace(
        "def install(tool_source):",
        _auto_evidence_source() + "\n\ndef install(tool_source):",
        1,
    )
    guidance = (
        "\nAUTO_EFFECT_GUIDANCE = '''\n"
        "When the current exact visible state has appeared before, the user "
        "message automatically includes its observed action effects and "
        "untried valid actions. Treat hidden-state-dependent evidence as "
        "provisional, but use it to avoid retesting known no-ops blindly.\n'''\n"
    )
    marker = "EFFECT_TABLE_GUIDANCE = '''"
    start = runtime_source.index(marker)
    end = runtime_source.index("'''", start + len(marker)) + 3
    runtime_source = runtime_source[:end] + guidance + runtime_source[end:]
    old_return = (
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE "
        "+ EFFECT_TABLE_GUIDANCE\n"
    )
    new_return = (
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE "
        "+ EFFECT_TABLE_GUIDANCE + AUTO_EFFECT_GUIDANCE\n"
    )
    if runtime_source.count(old_return) != 1:
        raise RuntimeError("cannot locate H85 system-prompt return marker")
    runtime_source = runtime_source.replace(old_return, new_return, 1)
    marker = "    original_prompt = agent._build_system_prompt\n"
    if runtime_source.count(marker) != 1:
        raise RuntimeError("cannot locate H85 prompt capture marker")
    runtime_source = runtime_source.replace(
        marker,
        marker + "    original_user_prompt = agent.ToolAgent._build_user_prompt\n",
        1,
    )
    marker = (
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE "
        "+ EFFECT_TABLE_GUIDANCE + AUTO_EFFECT_GUIDANCE\n\n"
        "    compile(bootstrap, '<adaptive sandbox bootstrap>', 'exec')"
    )
    wrapper = (
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE "
        "+ EFFECT_TABLE_GUIDANCE + AUTO_EFFECT_GUIDANCE\n\n"
        "    @functools.wraps(original_user_prompt)\n"
        "    def user_prompt_with_evidence(\n"
        "        self,\n"
        "        action_num,\n"
        "        *,\n"
        "        valid_actions=None,\n"
        "        current_frame=None,\n"
        "        history_entries=None,\n"
        "        previous_step_summary=None,\n"
        "    ):\n"
        "        prompt = original_user_prompt(\n"
        "            self,\n"
        "            action_num,\n"
        "            valid_actions=valid_actions,\n"
        "            current_frame=current_frame,\n"
        "            history_entries=history_entries,\n"
        "            previous_step_summary=previous_step_summary,\n"
        "        )\n"
        "        evidence = auto_effect_evidence(\n"
        "            current_frame, history_entries, valid_actions\n"
        "        )\n"
        "        if not evidence:\n"
        "            return prompt\n"
        "        marker = '\\nOnly tool: `python`.'\n"
        "        if marker in prompt:\n"
        "            return prompt.replace(\n"
        "                marker, '\\n' + evidence + marker, 1\n"
        "            )\n"
        "        return prompt + '\\n' + evidence\n\n"
        "    compile(bootstrap, '<adaptive sandbox bootstrap>', 'exec')"
    )
    if runtime_source.count(marker) != 1:
        raise RuntimeError("cannot locate H85 prompt wrap insertion point")
    runtime_source = runtime_source.replace(marker, wrapper, 1)
    marker = "    agent.ToolAgent._ensure_session = ensure_session\n"
    if runtime_source.count(marker) != 1:
        raise RuntimeError("cannot locate H85 session assignment marker")
    runtime_source = runtime_source.replace(
        marker,
        marker
        + "    agent.ToolAgent._build_user_prompt = user_prompt_with_evidence\n",
        1,
    )
    return runtime_source


def runtime_sha256() -> str:
    return hashlib.sha256(
        extended_runtime_source().encode("utf-8")
    ).hexdigest()


def tools_sha256() -> str:
    return hashlib.sha256(
        extended_tools_source().encode("utf-8")
    ).hexdigest()


def _activation_source() -> str:
    return (
        _h85_activation_source()
        + 'print(\n'
        + '    "ARC3_AUTO_EFFECT_EVIDENCE_STATUS",\n'
        + "    {\n"
        + '        "enabled": True,\n'
        + '        "trigger": "exact_visible_state_repeat",\n'
        + '        "read_only": True,\n'
        + "    },\n"
        + "    flush=True,\n"
        + ")\n"
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H85 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    tools_source = extended_tools_source()
    runtime_source = extended_runtime_source()
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_EFFECT_TABLE_STATUS" in source(cell)
    ]
    if activation_matches != [24]:
        raise RuntimeError(
            f"unexpected H85 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Adaptive Toolkit Effect Table"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H85 title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Adaptive Toolkit Auto Evidence", 1)
        + (
            "\nThis treatment preserves H85 and automatically inserts one "
            "compact evidence line when the exact visible board has repeated "
            "on the same level. The line lists observed action effects and "
            "valid actions not yet tried. No actions are selected or executed.\n"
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
        raise RuntimeError("H86 must not add or remove cells")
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
        "# ARC3 Adaptive Toolkit Auto Evidence\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{H85_KERNEL_ID}`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Added: automatic repeated-state action evidence in the user prompt\n"
        "- Trigger: exact visible board repeat in the same level\n"
        "- Evidence: observed action effects plus untried valid actions\n"
        "- Read-only: no action selection or execution\n"
        "- Preserved: H85 effect_table and all H84 guards/toolkit\n"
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
            "kernel": H85_KERNEL_ID,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "automatic_repeated_state_action_evidence",
            "trigger": "exact_visible_state_repeat_same_level",
            "history_window": 96,
            "read_only": True,
            "max_observed_actions": 5,
            "max_untried_actions": 8,
            "tools_source_sha256": tools_sha256(),
            "runtime_source_sha256": runtime_sha256(),
            "activation_cell": 24,
        },
        "preserved": {
            "effect_table_helper": True,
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
            "Composite package and host prompt-rendering tests only. No remote "
            "dev or hidden-score evidence exists for H86."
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
                "runtime_source_sha256": manifest["single_treatment"][
                    "runtime_source_sha256"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
