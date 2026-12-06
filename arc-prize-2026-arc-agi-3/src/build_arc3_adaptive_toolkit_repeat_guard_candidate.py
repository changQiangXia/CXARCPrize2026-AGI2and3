"""Build H83: H82 plus the per-snippet exact repeat-state loop guard."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_cyclebreaker_candidate import (
    KERNEL_ID as H82_KERNEL_ID,
    NOTEBOOK_NAME as H82_NOTEBOOK_NAME,
    OUTPUT_DIR as H82_OUTPUT_DIR,
    _activation_source as _h82_activation_source,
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
CONTROL_DIR = H82_OUTPUT_DIR
CONTROL_NOTEBOOK = CONTROL_DIR / H82_NOTEBOOK_NAME
CONTROL_NOTEBOOK_SHA256 = (
    "4ce0b632a8e8b19d18910e662cea6d5688e92f0256c0f8469c6bfa64a5064139"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_repeat_guard"
NOTEBOOK_NAME = "arc3_adaptive_toolkit_repeat_guard.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-adaptive-toolkit-repeat-guard"
KERNEL_TITLE = "ARC3 Adaptive Toolkit Repeat Guard"


def _activation_source() -> str:
    return (
        _h82_activation_source()
        + '\n_length_stub_os.environ["ARC3_REPEAT_STATE_GUARD"] = "1"\n'
        + 'print(\n'
        + '    "ARC3_REPEAT_STATE_GUARD_STATUS",\n'
        + "    {\n"
        + '        "enabled": True,\n'
        + '        "scope": "python_snippet",\n'
        + '        "clears_between_snippets": True,\n'
        + "    },\n"
        + "    flush=True,\n"
        + ")\n"
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H82 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_LEVEL1_NOOP_CYCLE_BREAKER_STATUS" in source(cell)
    ]
    if activation_matches != [24]:
        raise RuntimeError(
            f"unexpected H82 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Adaptive Toolkit Cyclebreaker"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H82 title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Adaptive Toolkit Repeat Guard", 1)
        + (
            "\nThis treatment preserves H82 and enables the per-snippet exact "
            "repeat-state guard. If code returns to the same board and tries "
            "the same action again inside one Python snippet, execution stops "
            "before that action; the next snippet starts with a clear set. "
            "This targets A-B-A code loops that evade same-action guards.\n"
        )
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
        raise RuntimeError("H83 must not add or remove cells")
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
        "# ARC3 Adaptive Toolkit Repeat Guard\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{H82_KERNEL_ID}`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Added: `ARC3_REPEAT_STATE_GUARD=1`\n"
        "- Scope: one Python snippet; exact board plus action\n"
        "- Clears at every new snippet; no cross-turn blacklist\n"
        "- Refuses an A-B-A loop before its repeated action executes\n"
        "- Preserved: H82 planning toolkit, level-1 no-op cycle breaker, "
        "scoring prompt, startup hardening, original memory/harness/policy\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Recorded startup-hardened dev logs contain five first-repeat action "
        "groups and 146 actions after their first repeated state/action point; "
        "the adaptive-floor logs contain zero. The count is a within-analysis-"
        "step upper bound, not a score result.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": H82_KERNEL_ID,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "per_snippet_exact_repeat_state_guard",
            "env": "ARC3_REPEAT_STATE_GUARD",
            "value": "1",
            "scope": "python_snippet",
            "clears_between_snippets": True,
            "identity": "exact board plus model-facing action",
            "activation_cell": 24,
            "local_exposure": {
                "startup_actions": 2317,
                "startup_analysis_step_groups": 395,
                "startup_repeated_occurrences": 54,
                "startup_groups_with_first_repeat": 5,
                "startup_actions_after_first_repeat": 146,
                "startup_affected_games": 2,
                "adaptive_actions": 2234,
                "adaptive_groups_with_first_repeat": 0,
            },
        },
        "preserved": {
            "adaptive_planning_toolkit": True,
            "level1_noop_cyclebreaker": True,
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
            "Composite package and recorded-loop exposure only. No remote dev "
            "or hidden-score evidence exists for H83."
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
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
