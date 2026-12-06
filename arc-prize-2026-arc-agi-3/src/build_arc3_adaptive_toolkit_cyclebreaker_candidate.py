"""Build H82: H81 plus the overridable level-1 exact no-op cycle breaker."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_candidate import (
    KERNEL_ID as H81_KERNEL_ID,
    NOTEBOOK_NAME as H81_NOTEBOOK_NAME,
    OUTPUT_DIR as H81_OUTPUT_DIR,
    _activation_source as _h81_activation_source,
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
CONTROL_DIR = H81_OUTPUT_DIR
CONTROL_NOTEBOOK = CONTROL_DIR / H81_NOTEBOOK_NAME
CONTROL_NOTEBOOK_SHA256 = (
    "8f6dd5a5c8daf70b80cec5bb53851f9d306c341b3b018b2ebb16e0876b97c438"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_cyclebreaker"
NOTEBOOK_NAME = "arc3_adaptive_toolkit_cyclebreaker.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker"
KERNEL_TITLE = "ARC3 Adaptive Toolkit Cyclebreaker"


def _activation_source() -> str:
    return (
        _h81_activation_source()
        + '\n_length_stub_os.environ["ARC3_NOOP_REPEAT_GUARD"] = "1"\n'
        + '_length_stub_os.environ["ARC3_GUARDS_FROM_LEVEL"] = "1"\n'
        + 'print(\n'
        + '    "ARC3_LEVEL1_NOOP_CYCLE_BREAKER_STATUS",\n'
        + "    {\n"
        + '        "enabled": True,\n'
        + '        "guards_from_level": 1,\n'
        + '        "identity_border": 0,\n'
        + '        "overridable": True,\n'
        + "    },\n"
        + "    flush=True,\n"
        + ")\n"
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H81 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_ADAPTIVE_TOOLKIT_STATUS" in source(cell)
    ]
    if activation_matches != [24]:
        raise RuntimeError(
            f"unexpected H81 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Adaptive Toolkit Composite"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H81 title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Adaptive Toolkit Cyclebreaker", 1)
        + (
            "\nThis treatment preserves H81 and enables the exact whole-frame "
            "no-op repeat guard from level 1. A repeated state/action that "
            "previously produced no visible change is refused once; an "
            "immediate re-issue executes, and any level or gameplay change "
            "clears the stale verdict.\n"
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
        raise RuntimeError("H82 must not add or remove cells")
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
        "# ARC3 Adaptive Toolkit Cyclebreaker\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{H81_KERNEL_ID}`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Added: exact whole-frame no-op cycle breaker from level 1\n"
        "- A blocked action is overridable by immediate re-issue\n"
        "- Level changes clear the store; gameplay changes delete the verdict\n"
        "- Preserved: H81 planning toolkit, scoring prompt, startup hardening, "
        "length retry, dead-reasoning stub, original memory/harness/policy\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Level-1 cycle exposure in the 500-history replay: `1,885` repeated "
        "exact no-op state-action pairs; `1,735` are in zero-score runs and "
        "`94/248` zero-score runs contain at least one. This is exposure "
        "evidence, not a score result.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": H81_KERNEL_ID,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "level1_exact_noop_cycle_breaker",
            "env": "ARC3_NOOP_REPEAT_GUARD",
            "value": "1",
            "guards_from_level_env": "ARC3_GUARDS_FROM_LEVEL",
            "guards_from_level": 1,
            "identity_border": 0,
            "override": "immediate re-issue executes once",
            "activation_cell": 24,
            "local_exposure": {
                "history_runs": 500,
                "history_actions": 68682,
                "level1_repeated_noop": 1885,
                "level1_repeated_noop_rate": 0.027445,
                "runs_with_level1_repeated_noop": 107,
                "zero_score_runs": 248,
                "zero_score_level1_repeated_noop": 1735,
                "zero_score_level1_repeated_noop_rate": 0.045724,
                "zero_score_runs_with_level1_repeated_noop": 94,
            },
        },
        "preserved": {
            "adaptive_planning_toolkit": True,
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
            "Composite package and local counterfactual exposure only. No "
            "remote dev or score exists for H82."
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
