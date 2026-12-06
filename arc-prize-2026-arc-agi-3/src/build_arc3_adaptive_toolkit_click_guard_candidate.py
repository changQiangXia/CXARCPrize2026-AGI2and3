"""Build H84: H83 plus a per-snippet repeated-click-coordinate guard."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_candidate import _public_sources
from src.build_arc3_adaptive_toolkit_repeat_guard_candidate import (
    KERNEL_ID as H83_KERNEL_ID,
    NOTEBOOK_NAME as H83_NOTEBOOK_NAME,
    OUTPUT_DIR as H83_OUTPUT_DIR,
    _activation_source as _h83_activation_source,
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
CONTROL_DIR = H83_OUTPUT_DIR
CONTROL_NOTEBOOK = CONTROL_DIR / H83_NOTEBOOK_NAME
CONTROL_NOTEBOOK_SHA256 = (
    "77691a8a2744d7374a5ebbcade0aea37c72ca68291d4d5da4db9650182c8dbba"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard"
NOTEBOOK_NAME = "arc3_adaptive_toolkit_click_guard.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-adaptive-toolkit-click-guard"
KERNEL_TITLE = "ARC3 Adaptive Toolkit Click Guard"
CLICK_LIMIT = 10


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(
            f"expected one runtime patch anchor, found {text.count(before)}"
        )
    return text.replace(before, after, 1)


def patched_runtime_source() -> str:
    _, runtime_source = _public_sources()
    guidance = (
        "\nCLICK_GUARD_GUIDANCE = '''\n"
        "Repeated click-coordinate guard: inside one Python snippet, one "
        "MOUSE(row,col) coordinate may execute at most "
        f"{CLICK_LIMIT} times. The next click at that coordinate is refused "
        "before execution and stops the snippet. If more clicks are genuinely "
        "required, continue in a new snippet after inspecting the updated "
        "board. This targets palette and spell-slot click loops; it is not a "
        "cross-turn blacklist.\n'''\n"
    )
    runtime_source = _replace_once(
        runtime_source,
        "_LOCAL = threading.local()\n",
        "_LOCAL = threading.local()\n" + guidance,
    )
    runtime_source = _replace_once(
        runtime_source,
        "        return prompt + ADAPTIVE_GUIDANCE\n",
        "        return prompt + ADAPTIVE_GUIDANCE + CLICK_GUARD_GUIDANCE\n",
    )
    old_setup = (
        "runtime_globals.update(board=_adaptive_board, scene=_adaptive_scene,\n"
        "    route=route, bounded_search=bounded_search, solve_toggle=solve_toggle,\n"
        "    check_model=check_model,\n"
        "    follow_plan=make_verified_executor("
        "lambda: runtime_globals.get(\"current_frame\"), action))"
    )
    new_setup = f'''import re as _click_guard_re
_CLICK_GUARD_RE = _click_guard_re.compile(
    r"MOUSE\\\\(\\\\s*(?:ROW\\\\s*=\\\\s*)?(-?\\\\d+)\\\\s*,\\\\s*"
    r"(?:COL\\\\s*=\\\\s*)?(-?\\\\d+)\\\\s*\\\\)", _click_guard_re.IGNORECASE)
_click_guard_limit = max(2, min(32, int(
    os.environ.get("ARC3_CLICK_COORDINATE_CAP", "{CLICK_LIMIT}") or {CLICK_LIMIT}
)))
_click_guard_counts = {{}}
_click_guard_action = runtime_globals["action"]

class ClickCoordinateLoopError(KnownNoOpActionError):
    pass

runtime_globals["ClickCoordinateLoopError"] = ClickCoordinateLoopError

def _click_guard_signature(value):
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        row, col = value.get("row"), value.get("col")
        if name == "MOUSE" and row is not None and col is not None:
            return f"MOUSE({{int(row)}},{{int(col)}})"
        return None
    text = " ".join(str(value or "").split())
    match = _CLICK_GUARD_RE.fullmatch(text)
    if not match:
        return None
    return f"MOUSE({{int(match.group(1))}},{{int(match.group(2))}})"

def _guarded_click_action(actions):
    sequence = list(actions) if isinstance(actions, (list, tuple)) else [actions]
    projected = dict(_click_guard_counts)
    for item in sequence:
        signature = _click_guard_signature(item)
        if signature is None:
            continue
        projected[signature] = projected.get(signature, 0) + 1
        if projected[signature] > _click_guard_limit:
            raise ClickCoordinateLoopError(
                f"{{signature}} already executed {{_click_guard_limit}} times "
                "inside this Python snippet. The next click was NOT executed. "
                "Inspect the current board and continue in a new snippet only "
                "if the repeated coordinate is still intentional."
            )
    result = _click_guard_action(actions)
    if result.get("executed"):
        _click_guard_counts.update(projected)
        if (
            str(result.get("action_display") or "").upper() == "RESET"
            or result.get("level_completed")
            or result.get("run_complete")
            or result.get("done")
        ):
            _click_guard_counts.clear()
    return result

runtime_globals["action"] = _guarded_click_action
runtime_globals.update(board=_adaptive_board, scene=_adaptive_scene,
    route=route, bounded_search=bounded_search, solve_toggle=solve_toggle,
    check_model=check_model,
    follow_plan=make_verified_executor(
        lambda: runtime_globals.get("current_frame"), _guarded_click_action))'''
    runtime_source = _replace_once(runtime_source, old_setup, new_setup)
    return runtime_source


def patched_runtime_sha256() -> str:
    return hashlib.sha256(
        patched_runtime_source().encode("utf-8")
    ).hexdigest()


def _activation_source() -> str:
    return (
        _h83_activation_source()
        + f'\n_length_stub_os.environ["ARC3_CLICK_COORDINATE_CAP"] = "{CLICK_LIMIT}"\n'
        + 'print(\n'
        + '    "ARC3_CLICK_COORDINATE_GUARD_STATUS",\n'
        + "    {\n"
        + '        "enabled": True,\n'
        + f'        "cap": {CLICK_LIMIT},\n'
        + '        "scope": "python_snippet",\n'
        + '    },\n'
        + "    flush=True,\n"
        + ")\n"
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H83 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    tool_source, _ = _public_sources()
    runtime_source = patched_runtime_source()
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_REPEAT_STATE_GUARD_STATUS" in source(cell)
    ]
    if activation_matches != [24]:
        raise RuntimeError(
            f"unexpected H83 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Adaptive Toolkit Repeat Guard"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H83 title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Adaptive Toolkit Click Guard", 1)
        + (
            "\nThis treatment preserves H83 and adds a per-snippet repeated "
            "MOUSE-coordinate cap. A coordinate may execute six times in one "
            "Python snippet; a seventh occurrence is refused before execution "
            "and the snippet stops. The next snippet starts clear, so "
            "intentional multi-step clicking can continue after observation.\n"
        )
    )
    cells[22]["source"] = lines(
        "%%writefile /kaggle/arc3_adaptive_tools.py\n" + tool_source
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
        raise RuntimeError("H84 must not add or remove cells")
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
        "# ARC3 Adaptive Toolkit Click Guard\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{H83_KERNEL_ID}`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        f"- Added: `ARC3_CLICK_COORDINATE_CAP={CLICK_LIMIT}`\n"
        "- Scope: one Python snippet and one exact MOUSE(row,col)\n"
        "- A seventh same-coordinate execution is refused before it runs\n"
        "- The next snippet starts with no click counts\n"
        "- Verified executor and ordinary action calls both use the guard\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Local event-log upper bounds for cap 10: startup-hardened dev has "
        "1 hit group and 5 actions after the first over-cap position; "
        "adaptive-floor dev has 2 hit groups and 2 actions. This targets "
        "palette/spell-slot loops while allowing a new turn to continue.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": H83_KERNEL_ID,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "per_snippet_repeated_mouse_coordinate_guard",
            "env": "ARC3_CLICK_COORDINATE_CAP",
            "value": str(CLICK_LIMIT),
            "scope": "python_snippet",
            "identity": "exact MOUSE(row,col)",
            "refusal": "before over-cap click executes",
            "clears_between_snippets": True,
            "wraps_verified_executor": True,
            "runtime_patch_sha256": patched_runtime_sha256(),
            "activation_cell": 24,
            "local_exposure": {
                "startup_mouse_actions": 783,
                "startup_groups_hit": 1,
                "startup_affected_games": 1,
                "startup_actions_after_first_exceed": 5,
                "adaptive_mouse_actions": 928,
                "adaptive_groups_hit": 2,
                "adaptive_affected_games": 1,
                "adaptive_actions_after_first_exceed": 2,
            },
        },
        "preserved": {
            "adaptive_planning_toolkit": True,
            "level1_noop_cyclebreaker": True,
            "repeat_state_guard": True,
            "scoring_and_pacing_prompt": True,
            "length_retry_patch": True,
            "dead_reasoning_stub": True,
            "startup_hardening": True,
            "summary_disabled": True,
            "adaptive_context_disabled": True,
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
            "Composite package and recorded click-loop exposure only. No "
            "remote dev or hidden-score evidence exists for H84."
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
                "runtime_patch_sha256": manifest["single_treatment"][
                    "runtime_patch_sha256"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
